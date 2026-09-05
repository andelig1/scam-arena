// ==================== 游戏逻辑层 ====================

// ---- 全局状态 ----
let gameId = '';
let contacts = [];            // 所有联系人（含班级群）
let chatLogs = {};            // {contactId: [messages]}
let currentContactId = null;
let currentTab = 'contacts';  // contacts | groups
let shownLinkIds = new Set(); // 已显示的钓鱼链接 ID（防重复）
let groupPinnedNotice = '';   // 班级群置顶公告
let isProcessing = false;
let gameFinished = false;     // 本局是否已完成（决定返回主页时是否放弃存档）
let isSettling = false;       // 判断后结算中（禁止输入与重复提交）
let legitHintShown = false;   // 合法场景开场提示是否已显示（只显示一次）
let currentPhishingLink = ''; // 当前打开的钓鱼页面 link_id

// 学习者身份（单机演示：浏览器本地标识）
let learnerId = localStorage.getItem('scamarena_learner_id');
if (!learnerId) {
  learnerId = 'learner_' + Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
  localStorage.setItem('scamarena_learner_id', learnerId);
}

// ==================== 场景选择 ====================
async function loadScenarios() {
  const res = await getJSON('/scenarios');
  const data = res.data || [];
  const el = document.getElementById('sceneSelect');
  el.innerHTML = `
    <div class="scene-top">
      <h2>选择训练场景</h2>
      <div>
        <button class="btn-history" onclick="openQuizMenu()" style="margin-right:6px">${icon('i-doc', 12)} 参加测试</button>
        <button class="btn-history" onclick="openHistory()">${icon('i-clock', 12)} 历史对局</button>
      </div>
    </div>
    <div class="scene-card" onclick="startGame('__random__')">
      <strong><span class="type-dot" style="background:#8e44ad"></span>随机场景</strong>&nbsp;
      <span class="diff">难度随机 1-5 星</span>
      <br><small>随机生成诈骗/合法场景：角色、手法、机构随机组合，每次都不一样</small>
    </div>
    ${data.map(s => `
      <div class="scene-card" onclick="startGame('${s.id}')">
        <strong>${typeDot(s.is_fraud)} ${escapeHtml(s.name)}</strong>&nbsp;
        <span class="diff">${renderStars(s.difficulty)}</span>
        <br><small>${escapeHtml(s.description)}</small>
        ${s.fraudster_count > 0 ? `<br><small>涉及角色：${s.fraudster_count} 人</small>` : ''}
      </div>`).join('')}`;
  el.style.display = 'flex';
  // 场景选择占满聊天区：隐藏消息区（两者都是 flex:1，同时显示会各占一半）
  document.getElementById('chatMessages').style.display = 'none';
}

// ==================== 开始游戏 ====================
async function startGame(scenarioId) {
  document.getElementById('sceneSelect').style.display = 'none';
  document.getElementById('chatHeader').style.display = 'flex';
  document.getElementById('chatInput').style.display = 'flex';
  document.getElementById('chatMessages').style.display = 'flex';
  // 清空上一局残留的聊天区/督导面板 DOM（否则新对局的剧情会接在旧消息后面）
  document.getElementById('chatMessages').innerHTML = '';
  document.getElementById('supervisorPanel').classList.remove('show');
  document.getElementById('supervisorContent').innerHTML = '';
  chatLogs = {};
  contacts = [];
  currentContactId = null;
  shownLinkIds = new Set();
  groupPinnedNotice = '';
  gameFinished = false;
  isSettling = false;
  legitHintShown = false;
  setThinkingText('对方正在输入');
  setInputLocked(false);

  const res = await post('/game/init', {scenario_id: scenarioId, learner_id: learnerId});
  if (!res.success) { showToast(res.error || '初始化失败'); return; }
  const d = res.data;
  gameId = d.game_id;
  document.getElementById('scenarioInfo').textContent = '| ' + d.scenario.name;
  updateStatusInfo('对局进行中：' + d.scenario.name);

  // 班级群置顶公告（场景相关优先，缺省用通用提醒）
  groupPinnedNotice = (d.group_notice) || '近期有不法分子冒充学校部门进行诈骗，请同学们提高警惕，遇到可疑情况请立即联系辅导员。';

  // 加载联系人（含班级群）
  const cres = await getJSON('/game/contacts/' + gameId);
  contacts = (cres.data || []).map(c => {
    chatLogs[c.id] = [];
    return c;
  });
  contacts.push({id: 'group', name: '班级群', type: 'group'});
  chatLogs['group'] = [];
  renderContacts();

  // 系统消息（raw 模式：先转义动态文本再拼图标）
  addMsg('system', icon('i-info', 11) + ' ' + escapeHtml(d.intro_story), null, null, null, true);
  addMsg('system', '提示：你可以在左侧切换联系人/群聊，使用下方工具栏进行调查。遇到可疑情况可以拨打110或点击报警。');

  // 合法场景：默认选中辅导员/官方机构，等待其开场通知
  if (!d.scenario.is_fraud) {
    const official = contacts.find(c => c.type === 'official');
    if (official) selectContact(official.id);
  }

  // 开始第一轮
  await startNewRound();
}

// ==================== SSE 轮次 ====================
async function startNewRound() {
  if (isProcessing) return;
  isProcessing = true;
  showThinking(true);

  try {
    const resp = await fetch(API + '/game/round-stream', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({game_id: gameId}),
    });
    await readSSE(resp, handleSSE);
  } catch (e) {
    console.error('SSE error:', e);
    showToast('网络异常，请重试');
  }
  showThinking(false);
  isProcessing = false;
}

function handleSSE(eventType, data) {
  if (!data) return;

  if (eventType === 'error') {
    showToast(data.message || '出错了，请重试');
    return;
  }

  if (eventType === 'official_notice') {
    // 合法场景：官方机构（辅导员）的开场通知
    const official = contacts.find(c => c.type === 'official');
    if (official) {
      addMsg('other', data.content, official.id, data.sender || official.name);
    } else {
      addMsg('system', icon('i-info', 11) + ' ' + escapeHtml(data.content || ''), null, null, null, true);
    }
  } else if (eventType === 'awaiting_student') {
    // 开轮提示（仅首次显示；中性文案，不泄露场景类型）
    if (data.hint && !legitHintShown) {
      legitHintShown = true;
      addMsg('system', icon('i-info', 11) + ' 提示：你收到了一份通知，建议核实其真实性——给发件方发消息确认、登录官网查询，或询问同学。', null, null, null, true);
    }
  } else if (eventType === 'fraudster_action') {
    const fid = data.fraudster_id;
    const name = data.fraudster_role;

    // 连环消息：诈骗方可一轮连发多条（||| 分隔），模拟消息轰炸
    const msgs = (data.messages && data.messages.length) ? data.messages : [data.message || ''];
    const linksHtml = (data.link_buttons || []).map(l =>
      `<button class="link-btn" onclick="clickLink('${l.link_id}')">${icon('i-link', 11)} ${escapeHtml(l.link_text)}</button>`
    ).join(' ');
    (data.link_buttons || []).forEach(l => shownLinkIds.add(l.link_id));

    msgs.forEach((m, i) => {
      // 链接按钮只挂在最后一条消息上
      addMsg('other', m, fid, name, i === msgs.length - 1 ? linksHtml : '');
    });
    updatePressureBar({pressure_active: data.pressure && data.pressure.active,
                       pressure_deadline: data.pressure && data.pressure.deadline});
    updateStatusInfo('第 ' + (data.round || '') + ' 轮互动中');
    if (fid && contacts.find(c => c.id === fid)) selectContact(fid);
    document.getElementById('msgInput').focus();

    // 诈骗分子主动来电（call_student 工具触发）
    if (data.incoming_call) showIncomingCall(data.incoming_call);
  } else if (eventType === 'links_updated') {
    const fraudsterContact = contacts.find(c => c.type === 'fraudster' &&
      (currentContactId === c.id || currentContactId === 'group'));
    if (fraudsterContact) renderLinkButtons(fraudsterContact.id, data.links || []);
  } else if (eventType === 'ready_for_judgment') {
    openJudgment();
  }
}

// ==================== 发送消息 ====================
async function doSend() {
  if (gameFinished || isSettling) {
    if (isSettling) showToast('正在结算中，请稍候');
    return;
  }
  const input = document.getElementById('msgInput');
  const msg = input.value.trim();
  if (!msg || !currentContactId) return;
  input.value = '';

  const contact = contacts.find(c => c.id === currentContactId);
  if (!contact) return;

  addMsg('self', msg, currentContactId);

  if (contact.type === 'group') {
    await sendGroupMessage(msg);
  } else if (contact.type === 'friend') {
    await askFriendViaContact(msg);
  } else if (contact.type === 'official') {
    // 给官方机构（如辅导员）发消息 = 聊天咨询，不再强制拨打电话
    await chatOfficial(msg);
  } else if (contact.type === 'fraudster') {
    await replyToFraudster(msg);
  }
}

async function replyToFraudster(msg) {
  showThinking(true);
  const res = await post('/game/student-action', {
    game_id: gameId,
    action_type: 'reply',
    content: msg,
    // 回复对象放 params 嵌套（API 只转发 params 里的字段给引擎）
    params: {to: currentContactId},   // 谁被回复，下一轮就由谁回应（防同伙代答）
  });
  showThinking(false);
  if (!res.success) { showToast(res.error || '发送失败'); return; }
  handleActionResult(res.data);
  await startNewRound();
}

async function sendGroupMessage(msg) {
  showThinking(true);
  const res = await post('/game/group-chat', {game_id: gameId, message: msg});
  showThinking(false);
  if (!res.success) { showToast(res.error || '发送失败'); return; }
  addMsg('other', res.data.response, 'group', '同学');
}

/** 给官方机构发消息咨询（辅导员等） */
async function chatOfficial(msg) {
  showThinking(true);
  const res = await post('/game/student-action', {game_id: gameId, action_type: 'chat_official', content: msg});
  showThinking(false);
  if (res.success && res.data && res.data.action_result) {
    const r = res.data.action_result;
    if (r.error) { showToast(r.error); return; }
    addMsg('other', r.response, 'official', r.sender || '官方机构');
    handleActionResult(res.data);
  } else {
    showToast(res.error || '发送失败');
  }
}

function handleActionResult(data) {
  if (!data) return;
  // 说明：督导分析已改为对局结束时统一进行（判断后显示），每轮不再实时弹出
  if (data.environment_event) {
    showToast(data.environment_event.content);
    const et = data.environment_event.event_type;
    if (et === 'school_notice' || et === 'news_alert') {
      addMsg('system', icon('i-bell', 11) + ' ' + escapeHtml(data.environment_event.content), 'group', null, null, true);
    }
  }
  updatePressureBar(data.state);
  if (data.new_links && data.new_links.length) {
    const fraud = contacts.find(c => c.type === 'fraudster');
    if (fraud) renderLinkButtons(fraud.id, data.new_links);
  }
}

// ==================== 工具操作 ====================

// ---- 搜索（modal 弹窗） ----
function openSearch() {
  showModal('搜索验证', `
    <p style="color:#666">输入搜索关键词（如：XX大学财务处电话）：</p>
    <textarea id="searchInput" rows="2" placeholder="搜索关键词" autofocus></textarea>
    <button class="btn-primary" onclick="doSearch()">搜索</button>
    <button onclick="closeModal()">取消</button>
  `);
}

async function doSearch() {
  const query = document.getElementById('searchInput').value.trim();
  if (!query) return;
  closeModal();
  // 行动仿真：不往聊天窗口发"我搜索了"记录，只显示结果
  showThinking(true);
  const res = await post('/game/student-action', {game_id: gameId, action_type: 'search', content: query});
  showThinking(false);
  if (res.success && res.data && res.data.action_result && res.data.action_result.results) {
    addMsg('system', icon('i-search', 11) + ' <b>搜索结果：</b><br>' + nl2br(res.data.action_result.results), null, null, null, true);
    handleActionResult(res.data);
  } else {
    showToast(res.error || '搜索失败');
  }
}

// ---- 拨打电话 ----
function openCallDialog() {
  showModal('拨打电话', `
    <p style="color:#666">输入要拨打的电话号码：</p>
    <input id="callNumberInput" placeholder="如：110 或 010-62781234" autofocus>
    <p style="font-size:11px;color:#999;margin-top:4px">提示：拨打110是报警，拨打官方号码可以核实信息</p>
    <button class="btn-primary" onclick="makeCall()">拨打</button>
    <button onclick="closeModal()">取消</button>
  `);
}

async function makeCall() {
  const number = document.getElementById('callNumberInput')?.value?.trim();
  if (!number) return;
  closeModal();
  // 行动仿真：不往聊天窗口发"我拨打了xx"记录，直接进入通话界面

  showThinking(true);
  const res = await post('/game/student-action', {game_id: gameId, action_type: 'call', params: {phone_number: number}});
  showThinking(false);

  if (res.success && res.data && res.data.action_result) {
    const r = res.data.action_result;
    if (r.error) { showToast(r.error); return; }
    if (r.route === 'not_found') {
      showToast(r.response || '空号');
      return;
    }
    // 接通 → 打开独立通话弹窗（不再自动消失）
    handleActionResult(res.data);
    openCallModal(r.answered_by || '对方', number, r.response || '');
  } else {
    showToast(res.error || '拨号失败');
  }
}

// ==================== 电话系统（来电 + 通话弹窗） ====================
let callLog = [];       // 通话消息 [{from:'me'|'them', text}]
let callCaller = '';    // 当前通话对方名称

/** 诈骗方来电弹窗：接听 / 挂断 */
function showIncomingCall(call) {
  showModal('来电', `
    <p style="text-align:center;font-size:15px;margin:6px 0">${icon('i-phone', 18)} ${escapeHtml(call.role || '对方')}</p>
    <p style="text-align:center;color:#888;font-size:12px">号码：${escapeHtml(call.number || '未知号码')}</p>
    <div style="text-align:center;margin-top:14px">
      <button class="btn-legit" onclick="answerCall()">接听</button>
      <button class="btn-fraud" onclick="declineCall()">挂断</button>
    </div>
  `);
}

async function answerCall() {
  closeModal();
  showThinking(true);
  const res = await post('/game/student-action', {game_id: gameId, action_type: 'phone_answer'});
  showThinking(false);
  if (res.success && res.data && res.data.action_result) {
    const r = res.data.action_result;
    if (r.error) { showToast(r.error); return; }
    openCallModal(r.caller || '对方', r.number, r.response || '');
  } else {
    showToast(res.error || '接听失败');
  }
}

async function declineCall() {
  closeModal();
  await post('/game/student-action', {game_id: gameId, action_type: 'phone_decline'});
  showToast('已拒接来电');
}

/** 独立通话弹窗：消息区 + 输入框 + 发送 + 挂断（AI 回复打字机流式显示） */
function openCallModal(caller, number, firstMsg) {
  callCaller = caller || '对方';
  callLog = [];
  if (firstMsg) callLog.push({from: 'them', text: firstMsg});
  renderCallModal();
}

function renderCallModal() {
  const msgsHtml = callLog.map(m => m.from === 'me'
    ? `<div class="call-msg me">${nl2br(m.text)}</div>`
    : `<div class="call-msg them"><span class="call-msg-sender">${escapeHtml(callCaller)}</span>${nl2br(m.text)}</div>`
  ).join('') || '<p style="color:#999;text-align:center">（通话中）</p>';
  resetModalPosition();
  document.getElementById('modalTitle').textContent = '与 ' + callCaller + ' 通话中';
  document.getElementById('modalBody').innerHTML = `
    <div class="call-box">
      <div class="call-head">${icon('i-phone', 13)} <span id="callStatus">正在通话中</span></div>
      <div class="call-msgs" id="callMsgs">${msgsHtml}</div>
      <div class="call-input-row">
        <input id="callMsgInput" type="text" placeholder="在电话里说点什么..." onkeydown="if(event.key==='Enter'){event.preventDefault();callSend()}">
        <button class="btn-primary" onclick="callSend()">发送</button>
        <button class="btn-fraud" onclick="callHangup()">挂断</button>
      </div>
    </div>`;
  document.getElementById('modalContent').classList.add('wide');
  document.getElementById('modalOverlay').classList.add('show');
  const box = document.getElementById('callMsgs');
  if (box) box.scrollTop = box.scrollHeight;
  const input = document.getElementById('callMsgInput');
  if (input) input.focus();
}

function callStatus(text) {
  const el = document.getElementById('callStatus');
  if (el) el.textContent = text;
}

function renderCallMsgs() {
  const box = document.getElementById('callMsgs');
  if (!box) return;
  const msgsHtml = callLog.map(m => m.from === 'me'
    ? `<div class="call-msg me">${nl2br(m.text)}</div>`
    : `<div class="call-msg them"><span class="call-msg-sender">${escapeHtml(callCaller)}</span>${nl2br(m.text)}</div>`
  ).join('');
  box.innerHTML = msgsHtml;
  box.scrollTop = box.scrollHeight;
}

/** 打字机流式显示：把 fullText 逐字渲染进最后一个通话气泡 */
function typewriterToLast(fullText) {
  return new Promise(resolve => {
    const box = document.getElementById('callMsgs');
    const lastEl = box ? box.lastElementChild : null;
    if (!lastEl) { resolve(); return; }
    let i = 0;
    const step = () => {
      i += 2; // 每次 2 个字符，模拟流式
      lastEl.innerHTML = `<span class="call-msg-sender">${escapeHtml(callCaller)}</span>` + nl2br(fullText.slice(0, i));
      box.scrollTop = box.scrollHeight;
      if (i < fullText.length) {
        setTimeout(step, 30);
      } else {
        // 完成后写回完整文本
        if (callLog.length) callLog[callLog.length - 1].text = fullText;
        resolve();
      }
    };
    setTimeout(step, 60);
  });
}

async function callSend() {
  const input = document.getElementById('callMsgInput');
  if (!input) return;
  const msg = input.value.trim();
  if (!msg) return;
  input.value = '';
  callLog.push({from: 'me', text: msg});
  renderCallMsgs();
  callStatus('对方正在说话…');

  const res = await post('/game/student-action', {game_id: gameId, action_type: 'phone_reply', content: msg});
  if (res.success && res.data && res.data.action_result) {
    const r = res.data.action_result;
    if (r.error) { showToast(r.error); callStatus('正在通话中'); return; }
    callLog.push({from: 'them', text: ''});
    renderCallMsgs();
    await typewriterToLast(r.response || '');
  } else {
    showToast(res.error || '发送失败');
  }
  callStatus('正在通话中');
}

async function callHangup() {
  await post('/game/student-action', {game_id: gameId, action_type: 'phone_hangup'});
  closeModal();
  showToast('通话已结束');
}

// ---- 访问网站查证 ----
function openWebDialog() {
  showModal('访问网站', `
    <p style="color:#666">输入要访问的网址（可访问学校/机构官网核实信息）：</p>
    <input id="webInput" placeholder="如：www.xxx.edu.cn" autofocus>
    <button class="btn-primary" onclick="visitWebsite()">访问</button>
    <button onclick="closeModal()">取消</button>
  `);
}

async function visitWebsite() {
  const url = document.getElementById('webInput').value.trim();
  if (!url) return;
  closeModal();
  // 行动仿真：不往聊天窗口发"我访问了"记录，直接弹仿真网页视图
  showThinking(true);
  const res = await post('/game/student-action', {game_id: gameId, action_type: 'visit_website', content: url});
  showThinking(false);
  if (res.success && res.data && res.data.action_result) {
    const r = res.data.action_result;
    if (r.error) { showToast(r.error); return; }
    const official = !!r.is_official;
    showModal('网页浏览', `
      <div class="fake-page">
        <div class="fp-addr ${official ? 'addr-ok' : 'addr-bad'}">
          ${icon('i-globe', 11)} ${escapeHtml(r.url || '')}
          <b>${official ? '（官方域名）' : '（非官方域名）'}</b>
        </div>
        <div class="fp-title">${escapeHtml(r.page_title || '网页')}</div>
        <div class="web-content">${nl2br(r.response || '')}</div>
      </div>`, true);
    handleActionResult(res.data);
  } else {
    showToast(res.error || '访问失败');
  }
}

// ---- 点击钓鱼链接（渲染仿真钓鱼页面表单；不往聊天窗口发动作记录） ----
async function clickLink(linkId) {
  showThinking(true);
  const res = await post('/game/student-action', {game_id: gameId, action_type: 'click_link', params: {link_id: linkId}});
  showThinking(false);
  if (res.success && res.data && res.data.action_result) {
    const r = res.data.action_result;
    if (r.error) { showToast(r.error); return; }
    renderPhishingPage(r);
    handleActionResult(res.data);
  } else {
    showToast(res.error || '链接无效');
  }
}

/** 渲染仿真钓鱼网页（地址栏 + 页面标题 + 表单字段） */
function renderPhishingPage(page) {
  currentPhishingLink = page.link_id || '';
  const fieldsHtml = (page.fields || []).map(f => `
    <div class="fp-field">
      <label>${escapeHtml(f.label)}${f.sensitive ? ' <span class="fp-star">*</span>' : ''}</label>
      <input id="fp_${escapeHtml(f.name)}" type="${f.name.indexOf('password') >= 0 ? 'password' : 'text'}" placeholder="请输入${escapeHtml(f.label)}">
    </div>`).join('');
  showModal('正在打开网页...', `
    <div class="fake-page">
      <div class="fp-addr">${icon('i-link', 11)} https://www.xxx-${escapeHtml((page.page_title || 'edu')).slice(0, 6)}-cn.com/verify</div>
      <div class="fp-title">${escapeHtml(page.page_title || '页面')}</div>
      <div class="fp-tip">${escapeHtml(page.page_hint || '')}</div>
      <div class="fp-form">${fieldsHtml}</div>
      <div style="text-align:center;margin-top:10px">
        <button class="btn-primary" onclick="submitPhishingForm()">提交信息</button>
        <button onclick="closeModal()">离开页面</button>
      </div>
    </div>
    <p style="font-size:10px;color:#aaa;margin-top:6px">（模拟网页，仅供训练演示；带 * 的为敏感信息）</p>`, true);
}

/** 提交钓鱼表单 → 后端判定是否"被骗" */
async function submitPhishingForm() {
  const values = {};
  document.querySelectorAll('#modalBody input[id^="fp_"]').forEach(inp => {
    values[inp.id.slice(3)] = inp.value.trim();
  });
  if (!Object.values(values).some(v => v)) { showToast('请至少填写一项再提交'); return; }
  closeModal();
  showThinking(true);
  const res = await post('/game/student-action', {
    game_id: gameId,
    action_type: 'submit_phishing_form',
    params: {link_id: currentPhishingLink, values},
  });
  showThinking(false);
  if (res.success && res.data && res.data.action_result) {
    const r = res.data.action_result;
    if (r.error) { showToast(r.error); return; }
    addMsg('system', icon('i-alert', 11) + ' ' + escapeHtml(r.message || ''), null, null, null, true);
    if (r.scammed) {
      updateStatusInfo('你被骗了！本局按失败处理');
      openJudgment();
    }
  } else {
    showToast(res.error || '提交失败');
  }
}

// ---- 咨询朋友 ----
async function askFriendViaContact(msg) {
  showThinking(true);
  const res = await post('/game/student-action', {game_id: gameId, action_type: 'ask_friend', content: msg});
  showThinking(false);
  if (res.success && res.data && res.data.action_result) {
    const r = res.data.action_result;
    addMsg('other', r.response, 'friend', r.friend_name || '小周');
    handleActionResult(res.data);
  } else {
    showToast(res.error || '发送失败');
  }
}

// ---- 报警 ----
async function reportPolice() {
  if (!confirm('确定要直接报警吗？')) return;
  showThinking(true);
  const res = await post('/game/student-action', {game_id: gameId, action_type: 'report'});
  showThinking(false);
  if (res.data && res.data.action_result && res.data.action_result.phase === 'judgment') {
    openJudgment();
  }
}

// ==================== 判断 ====================
function openJudgment() {
  if (gameFinished || isSettling) return; // 已结束/结算中不再弹判断
  showModal('最终判断', `
    <p>请做出判断：</p>
    <button class="btn-fraud" onclick="submitJudgment('fraud')"><span class="type-dot red"></span>这是诈骗</button>
    <button class="btn-legit" onclick="submitJudgment('legit')"><span class="type-dot green"></span>不是诈骗</button>
  `);
}

async function submitJudgment(choice) {
  if (isSettling) return; // 结算中禁止重复提交
  closeModal();
  // 结算态：禁止玩家继续输入，状态提示切换为"正在结算中"
  isSettling = true;
  setInputLocked(true);
  setThinkingText('正在结算中');
  showThinking(true);
  const res = await post('/game/judgment', {game_id: gameId, choice});
  showThinking(false);
  if (!res.success || !res.data) {
    isSettling = false;
    setInputLocked(false);
    showToast(res.error || '提交失败');
    return;
  }
  gameFinished = true;
  isSettling = false;
  // 结算完成：输入区保持锁定（对局结束）
  setInputLocked(true);
  const d = res.data;
  const correct = d.judgment && d.judgment.correct;
  // 判断正确 → 金色撒花动效
  if (correct) {
    confettiBurst(window.innerWidth / 2, window.innerHeight / 2);
  }
  const verdict = correct
    ? icon('i-check', 11) + ' 判断正确！'
    : icon('i-alert', 11) + ' 判断错误！';
  const score = d.judgment ? d.judgment.score : 0;
  const grade = d.judgment ? d.judgment.grade : '-';
  addMsg('system', `<b>${verdict}</b> 评分：${score}/100（${grade}）${renderScoreHint()}`, null, null, null, true);
  if (d.judgment && d.judgment.improvement_areas && d.judgment.improvement_areas.length) {
    addMsg('system', '改进建议：<br>' + d.judgment.improvement_areas.map(i => '· ' + escapeHtml(i)).join('<br>'), null, null, null, true);
  }
  if (d.debrief && d.debrief.fraudster_confession) {
    addMsg('system', '<b>诈骗分子自白：</b><br>' + nl2br(d.debrief.fraudster_confession), null, null, null, true);
  }
  if (d.debrief && d.debrief.supervisor_debrief) {
    showSupervisor(d.debrief.supervisor_debrief);
  }
  if (d.report) {
    addMsg('system', '<b>反诈报告：</b><br>' + nl2br(d.report), null, null, null, true);
  }
  updateStatusInfo('训练完成，本局已存档');
  showToast('本局已存档，可到"我的对局记录"查看');
}

// ==================== 历史对局 ====================
function historyItemHtml(g) {
  return `
    <div class="history-item" onclick="openHistoryDetail('${g.game_id}')">
      <span class="hi-score">${g.score !== null ? g.score + '分 ' + g.grade : '未完成'}</span>
      <div class="hi-title">${typeDot(g.is_fraud)} ${escapeHtml(g.scenario_name)}</div>
      <div class="hi-meta">${escapeHtml(g.student_choice || '—')} · ${new Date(g.created_at * 1000).toLocaleString('zh-CN')}</div>
    </div>`;
}

async function openHistory() {
  showThinking(true);
  const res = await getJSON('/game/history?learner_id=' + learnerId);
  showThinking(false);
  if (!res.success || !res.data || !res.data.games.length) {
    showModal('历史对局', '<p style="color:#888">暂无对局记录，先去玩一局吧！</p>');
    return;
  }
  showModal('历史对局', `
    <div style="max-height:50vh;overflow-y:auto">
      ${res.data.games.map(historyItemHtml).join('')}
    </div>`, true);
}

async function openHistoryDetail(gameId) {
  const res = await getJSON('/game/history/' + gameId);
  if (!res.success || !res.data) { showToast('读取失败'); return; }
  const g = res.data;
  const turnsHtml = (g.turns || []).map(t => `
    <div class="hd-turn">
      <div class="hd-round">第 ${t.round} 轮</div>
      <div><span class="hd-label">诈骗方</span>（${escapeHtml(t.fraudster_role || '')}）：${nl2br(t.fraudster_message || '')}</div>
      ${t.supervisor_analysis ? `<div style="margin-top:4px"><span class="hd-label">督导分析</span>：${nl2br(t.supervisor_analysis)}</div>` : ''}
    </div>`).join('') || '<p style="color:#888">（无对话记录）</p>';

  showModal('对局详情', `
    <div class="history-detail">
      <p><b>${typeDot(g.is_fraud)} ${escapeHtml(g.scenario_name)}</b>
         <span style="float:right;color:#d35400;font-weight:bold">${g.score !== null ? g.score + '/100（' + g.grade + '）' : '未完成'}${renderScoreHint()}</span></p>
      <p style="font-size:11px;color:#888">${new Date(g.created_at * 1000).toLocaleString('zh-CN')} ·
         判断：${escapeHtml(g.student_choice || '—')} · ${g.correct === null ? '' : (g.correct ? '正确' : '错误')} ·
         难度：${renderStars(g.difficulty || 0)}</p>
      ${g.improvement_areas && g.improvement_areas.length ? `
        <p><span class="hd-label">改进建议：</span><br>${g.improvement_areas.map(i => '· ' + escapeHtml(i)).join('<br>')}</p>` : ''}
      <hr style="border:none;border-top:1px solid #eee;margin:10px 0">
      <p><span class="hd-label">反诈报告：</span></p>
      <p style="white-space:pre-wrap">${escapeHtml(g.report || '（无）')}</p>
      ${g.confession ? `<p style="margin-top:8px"><span class="hd-label">诈骗分子自白：</span></p><p style="white-space:pre-wrap">${escapeHtml(g.confession)}</p>` : ''}
      ${g.debrief ? `<p style="margin-top:8px"><span class="hd-label">督导复盘：</span></p><p style="white-space:pre-wrap">${escapeHtml(g.debrief)}</p>` : ''}
      <hr style="border:none;border-top:1px solid #eee;margin:10px 0">
      <p><span class="hd-label">每轮对话与 agent 分析：</span></p>
      ${turnsHtml}
      <hr style="border:none;border-top:1px solid #eee;margin:10px 0">
      <p style="text-align:center">
        <a class="traj-link" onclick="openTrajectory('${g.game_id}')">查看 agent 推理过程</a>
      </p>
    </div>`, true);
}

/** 历史对局：查看 Agent ReAct 推理日志 */
async function openTrajectory(gameId) {
  const res = await getJSON('/game/trajectory/' + gameId);
  if (!res.success) { showToast(res.error || '读取失败'); return; }
  const records = (res.data && res.data.records) || [];
  if (!records.length) {
    showModal('Agent 推理过程', '<p style="color:#888">该对局没有推理日志（可能未开启日志或对局未调用 Agent）。</p>');
    return;
  }
  // 按轮次分组展示
  let html = '';
  let lastRound = null;
  for (const r of records) {
    if (r.round !== lastRound) {
      html += `<div class="traj-round">第 ${r.round || 0} 轮 · ${r.agent || 'agent'}</div>`;
      lastRound = r.round;
    }
    const typeLabel = {ai: '思考', tool: '工具调用', tool_result: '工具结果'}[r.type] || r.type;
    const extra = r.tool_calls
      ? r.tool_calls.map(t => `<div class="traj-tool">→ ${escapeHtml(t.name)}(${escapeHtml(t.args)})</div>`).join('')
      : '';
    html += `<div class="traj-line traj-${r.type || ''}"><span class="traj-type">[${escapeHtml(typeLabel)}]</span> ${escapeHtml(r.content || '')}${extra}</div>`;
  }
  showModal('Agent 推理过程', `
    <p style="font-size:11px;color:#888;margin-bottom:6px">智能体每一步的思考与工具调用（仅记录，不参与游戏）</p>
    <div class="traj-box">${html}</div>
    <div style="text-align:center;margin-top:10px">
      <button class="btn-primary" onclick="downloadTrajectory('${gameId}')">下载 .jsonl</button>
      <button onclick="closeModal()">关闭</button>
    </div>`, true);
}

/** 清空当前学习者的对局记录（连带早期版本遗留的本地记录） */
async function clearGameRecords() {
  if (!confirm('确定清空全部对局记录吗？清空后不可恢复（前后测成绩保留）。\n（将一并清理早期版本遗留的本地记录）')) return;
  showThinking(true);
  const res = await post('/learner/clear-games', {learner_id: learnerId, include_local: true});
  showThinking(false);
  if (res.success) {
    showToast('已清空 ' + (res.data.deleted || 0) + ' 条对局记录');
    loadDrawerData();
  } else {
    showToast(res.error || '清空失败');
  }
}

/** 清空个人全部记录（对局 / 前后测 / AI 报告 / API Key） */
async function clearAllData() {
  const msg = '将清空以下个人数据（不可恢复）：\n\n' +
    '· 全部对局记录（含早期版本遗留的本地记录）\n· 前后测成绩\n· AI 总结报告\n· 已保存的 API Key\n\n' +
    '清空 API Key 后，AI 角色将无法回复，需在"我的 API Key"中重新配置。\n\n确定继续吗？';
  if (!confirm(msg)) return;
  showThinking(true);
  const res = await post('/learner/clear-all', {learner_id: learnerId, clear_api_key: true, include_local: true});
  showThinking(false);
  if (res.success) {
    const d = res.data;
    let tip = '已清空：对局 ' + (d.games || 0) + ' 局、测试 ' + (d.quizzes || 0) + ' 次、AI 报告 ' + (d.reports || 0) + ' 份';
    tip += d.api_key_cleared ? '，API Key 已清空（需重新配置）' : '';
    showToast(tip);
    loadDrawerData();
  } else {
    showToast(res.error || '清空失败');
  }
}

/** 下载推理日志（前端 Blob 生成） */
async function downloadTrajectory(gameId) {
  const res = await getJSON('/game/trajectory/' + gameId);
  if (!res.success || !res.data) { showToast('读取失败'); return; }
  const records = res.data.records || [];
  if (!records.length) { showToast('没有可下载的日志'); return; }
  const blob = new Blob([records.map(r => JSON.stringify(r)).join('\n')], {type: 'application/x-ndjson'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = gameId + '.jsonl';
  a.click();
  URL.revokeObjectURL(a.href);
}

// ==================== 学习档案 ====================
async function openLearnerProfile() {
  showThinking(true);
  try {
    const [profile, curve, radar, weak, aiReport] = await Promise.all([
      getJSON('/learner/profile?learner_id=' + learnerId),
      getJSON('/learner/curve?learner_id=' + learnerId),
      getJSON('/learner/radar?learner_id=' + learnerId),
      getJSON('/learner/weaknesses?learner_id=' + learnerId),
      getJSON('/learner/report?learner_id=' + learnerId),
    ]);
    showThinking(false);

    const p = profile.data || {};
    const c = curve.data || {};
    const r = radar.data || {};
    const w = weak.data || {};
    const ai = aiReport.data && aiReport.data.report;

    // AI 总结报告区（已有报告展示；按钮生成/覆盖）
    const reportContent = ai
      ? `<div class="ai-report" id="aiReportBody">${nl2br(ai.report)}</div>
         <p style="font-size:10px;color:#aaa;text-align:right">生成于 ${new Date(ai.created_at * 1000).toLocaleString('zh-CN')} · 重新生成将覆盖</p>`
      : '<p style="color:#888" id="aiReportBody">还没有 AI 总结报告，点击上方按钮基于你的整体数据生成一份</p>';
    const aiHtml = `
      <p class="hd-label" style="display:flex;justify-content:space-between;align-items:center">
        <span>AI 总结报告（基于全部训练数据）</span>
        <button class="btn-primary" id="aiGenBtn" onclick="generateLearnerReport()" style="font-size:11px;padding:3px 10px">生成报告</button>
      </p>
      ${reportContent}`;

    // 前后测对比
    let testHtml = '<p style="color:#888">（暂无测试记录，点击主页"参加测试"开始）</p>';
    if (p.pre_test || p.post_test) {
      const pre = p.pre_test ? p.pre_test.score + '/' + p.pre_test.total : '—';
      const post = p.post_test ? p.post_test.score + '/' + p.post_test.total : '—';
      const imp = p.improvement !== null && p.improvement !== undefined
        ? (p.improvement >= 0 ? '+' : '') + p.improvement + '%' : '—';
      testHtml = `<p>前测 <b>${pre}</b> → 后测 <b>${post}</b> · 提升 <b style="color:#27ae60">${imp}</b></p>`;
    }

    const gradeHtml = Object.keys(p.grade_distribution || {}).length
      ? Object.entries(p.grade_distribution).map(([g, n]) => `${g}×${n}`).join(' · ')
      : '—';

    const weakHtml = (w.weak_techniques || []).length
      ? w.weak_techniques.map(t =>
          `<div class="history-item" style="margin-bottom:4px">
             <span class="hi-score">${t.count} 次误判</span>
             <div class="hi-title">${escapeHtml(t.name)}</div>
           </div>`).join('')
      : '<p style="color:#888">暂无误判记录</p>';

    showModal('我的学习档案', `
      <div class="learner-box">
        ${aiHtml}
        <hr style="border:none;border-top:1px solid #eee;margin:10px 0">
        <div class="learner-cards">
          <div class="learner-card"><div class="lc-num" id="lcTotal">${p.total_games || 0}</div><div class="lc-label">训练局数</div></div>
          <div class="learner-card"><div class="lc-num" id="lcAvg">${p.avg_score || 0}</div><div class="lc-label">平均分</div></div>
          <div class="learner-card"><div class="lc-num" id="lcBest">${p.best_score || 0}</div><div class="lc-label">最佳成绩</div></div>
          <div class="learner-card"><div class="lc-num" style="font-size:14px">${escapeHtml(gradeHtml)}</div><div class="lc-label">等级分布</div></div>
        </div>
        <p class="hd-label">前后测对比</p>
        ${testHtml}
        <p class="hd-label">成绩曲线</p>
        <canvas id="curveCanvas" width="560" height="200" style="width:100%;height:200px"></canvas>
        <p class="hd-label">能力雷达（五维平均）${renderScoreHint()}</p>
        <canvas id="radarCanvas" width="300" height="240" style="width:100%;height:240px"></canvas>
        <p class="hd-label">薄弱手法（误判场景聚合）</p>
        ${weakHtml}
      </div>`, true);

    // 画图（Canvas 需在 DOM 挂载后）
    setTimeout(() => {
      const curveEl = document.getElementById('curveCanvas');
      if (curveEl) drawLineChart(curveEl,
        (c.curve || []).map(x => ({score: x.score})),
        (c.curve || []).map(x => x.scenario_name));
      const radarEl = document.getElementById('radarCanvas');
      if (radarEl) {
        const radarVals = ['judgment', 'investigation', 'vigilance', 'details', 'efficiency']
          .map(k => (r.radar ? r.radar[k] : 0) || 0);
        drawRadarChart(radarEl, radarVals, ['判断', '调查', '警觉', '细节', '效率']);
        bindRadarTooltip(radarEl, radarVals, ['判断', '调查', '警觉', '细节', '效率']);
      }
      countUp(document.getElementById('lcAvg'), p.avg_score || 0);
      countUp(document.getElementById('lcBest'), p.best_score || 0);
    }, 60);
  } catch (e) {
    showThinking(false);
    showToast('档案加载失败');
  }
}

/** 生成 AI 整体分析报告（覆盖旧报告） */
async function generateLearnerReport() {
  const btn = document.getElementById('aiGenBtn');
  if (!btn) return;
  btn.disabled = true;
  btn.textContent = '生成中…';
  showThinking(true);
  try {
    const res = await post('/learner/report', {learner_id: learnerId});
    if (res.success && res.data && res.data.report) {
      const body = document.getElementById('aiReportBody');
      if (body) body.outerHTML = `<div class="ai-report" id="aiReportBody">${nl2br(res.data.report)}</div>`;
      showToast('AI 总结报告已生成（覆盖旧报告）');
    } else {
      showToast(res.error || '生成失败，请稍后重试');
    }
  } catch (e) {
    showToast('生成失败，请稍后重试');
  }
  showThinking(false);
  const btn2 = document.getElementById('aiGenBtn');
  if (btn2) { btn2.disabled = false; btn2.textContent = '重新生成'; }
}

// ==================== 前后测 ====================
let quizQuestions = [];   // 当前测试题目
let quizType = 'pre';
let quizAnswers = {};     // {qid: idx}
let quizIndex = 0;
const quizSkippedKey = 'quiz_pre_skipped';

/** 主页"参加测试"入口 */
async function openQuizMenu() {
  showThinking(true);
  let pre, post;
  try {
    [pre, post] = await Promise.all([
      getJSON('/quiz?type=pre&learner_id=' + learnerId),
      getJSON('/quiz?type=post&learner_id=' + learnerId),
    ]);
  } catch (e) { showThinking(false); showToast('加载失败'); return; }
  showThinking(false);

  const preStatus = pre.data.status;
  const postStatus = post.data.status;
  const finishedCount = await getFinishedCount();
  const postLocked = finishedCount < 3;

  const statusHtml = (s, locked) => {
    if (locked) return '<span class="quiz-status locked">完成 3 局后解锁</span>';
    if (s.done) return `<span class="quiz-status done">已完成（${s.score}/${s.total}）</span>`;
    return '<span class="quiz-status todo">未完成</span>';
  };

  showModal('参加测试', `
    <p style="color:#666;margin-bottom:8px">通过反诈知识测试衡量训练效果（每份 8 题，可反复重测，结果覆盖）</p>
    <div class="quiz-menu-item" onclick="startQuiz('pre')">
      <div><b>学习前测试</b></div>
      <div>${statusHtml(preStatus, false)}</div>
    </div>
    <div class="quiz-menu-item ${postLocked ? 'locked' : ''}" onclick="${postLocked ? 'null' : "startQuiz('post')"}">
      <div><b>学习后测试</b></div>
      <div>${statusHtml(postStatus, postLocked)}</div>
    </div>
    <p style="font-size:11px;color:#999;margin-top:8px">已完成 ${finishedCount} 局（≥3 局解锁后测）</p>
  `);
}

async function getFinishedCount() {
  try {
    const res = await getJSON('/game/history?learner_id=' + learnerId);
    return (res.data && res.data.games) ? res.data.games.length : 0;
  } catch (e) { return 0; }
}

/** 开始测试 */
async function startQuiz(type) {
  quizType = type;
  quizAnswers = {};
  quizIndex = 0;
  showThinking(true);
  const res = await getJSON('/quiz?type=' + type + '&learner_id=' + learnerId);
  showThinking(false);
  if (!res.success || !res.data) { showToast('加载失败'); return; }
  quizQuestions = res.data.questions || [];
  renderQuizQuestion();
}

function renderQuizQuestion() {
  if (quizIndex >= quizQuestions.length) {
    submitQuiz();
    return;
  }
  const q = quizQuestions[quizIndex];
  showModal('反诈知识测试（' + (quizType === 'pre' ? '前测' : '后测') + '）', `
    <p style="font-size:11px;color:#888">${quizIndex + 1} / ${quizQuestions.length}</p>
    <p style="font-weight:bold;margin:6px 0">${escapeHtml(q.question)}</p>
    ${q.options.map((opt, i) => `
      <div class="quiz-option${quizAnswers[q.id] === i ? ' selected' : ''}" onclick="selectQuizOption(${i})">
        ${String.fromCharCode(65 + i)}. ${escapeHtml(opt)}
      </div>`).join('')}
    <div style="text-align:center;margin-top:12px">
      <button class="btn-primary" onclick="nextQuizQuestion()">${quizIndex === quizQuestions.length - 1 ? '提交' : '下一题'}</button>
      <button onclick="closeModal()">退出</button>
    </div>
  `);
}

function selectQuizOption(idx) {
  const q = quizQuestions[quizIndex];
  quizAnswers[q.id] = idx;
  renderQuizQuestion();
}

function nextQuizQuestion() {
  const q = quizQuestions[quizIndex];
  if (quizAnswers[q.id] === undefined) { showToast('请先选择一个选项'); return; }
  quizIndex++;
  renderQuizQuestion();
}

async function submitQuiz() {
  closeModal();
  showThinking(true);
  const res = await post('/quiz/submit', {learner_id: learnerId, type: quizType, answers: quizAnswers});
  showThinking(false);
  if (!res.success || !res.data) { showToast(res.error || '提交失败'); return; }
  const d = res.data;
  const detailsHtml = (d.details || []).map(x => `
    <div class="quiz-detail ${x.correct ? 'right' : 'wrong'}">
      <b>${x.correct ? '✓' : '✗'} ${escapeHtml(x.question)}</b>
      ${x.correct ? '' : `<div style="color:#c0392b">正确答案：${String.fromCharCode(65 + x.answer)}. ${escapeHtml((x.options || [])[x.answer] || '')}</div>`}
      <div style="color:#555">解析：${escapeHtml(x.explain || '')}</div>
    </div>`).join('');
  showModal('测试结果（' + (quizType === 'pre' ? '前测' : '后测') + '）', `
    <p style="text-align:center;font-size:20px;color:#d35400;font-weight:bold">${d.score} / ${d.total} ${renderScoreHint()}</p>
    <p style="text-align:center;color:#888">${d.score === d.total ? '满分！' : d.score >= d.total * 0.75 ? '不错！' : '继续加油，建议多训练几局'}</p>
    <div style="max-height:40vh;overflow-y:auto">${detailsHtml}</div>
    <div style="text-align:center;margin-top:10px">
      <button class="btn-primary" onclick="startQuiz('${quizType}')">重新测试</button>
      <button onclick="closeModal()">关闭</button>
    </div>`, true);
}

/** 首次进入自动弹前测（可跳过，跳过记入 localStorage） */
async function maybeAutoQuiz() {
  try {
    const res = await getJSON('/quiz?type=pre&learner_id=' + learnerId);
    if (res.success && !res.data.status.done && !localStorage.getItem(quizSkippedKey)) {
      showModal('欢迎！先来测测你的反诈知识', `
        <p>正式训练前，先做一份 8 题的反诈知识小测（约 1 分钟），训练后再次测试可以看到你的进步。</p>
        <p style="font-size:11px;color:#999">也可以在主页随时点击"参加测试"重新测试</p>
        <button class="btn-primary" onclick="startQuiz('pre')">开始前测</button>
        <a class="skip-link" onclick="skipPreQuiz()">跳过测试（不影响游戏）</a>
      `);
    }
  } catch (e) { /* 忽略 */ }
}

function skipPreQuiz() {
  localStorage.setItem(quizSkippedKey, '1');
  closeModal();
  showToast('已跳过前测，可在主页"参加测试"中补测');
}

// ==================== 抽屉 ====================
function openDrawer() {
  // 抽屉打开时隐藏页面右上角的三杠主页按钮
  document.getElementById('homeBtn').style.display = 'none';
  document.getElementById('drawerOverlay').classList.add('show');
  document.getElementById('drawer').classList.add('open');
  loadDrawerData();
}

function closeDrawer() {
  document.getElementById('homeBtn').style.display = 'flex';
  document.getElementById('drawerOverlay').classList.remove('show');
  document.getElementById('drawer').classList.remove('open');
}

let currentKey = '';

async function loadDrawerData() {
  // API Key（掩码显示，不显式展示明文）
  try {
    const res = await getJSON('/config/api-key');
    if (res.success) {
      currentKey = res.data.api_key || '';
      const masked = currentKey
        ? currentKey.slice(0, 6) + '****' + currentKey.slice(-4)
        : '（未设置）';
      document.getElementById('apiKeyMasked').textContent = '当前 Key：' + masked;
    }
  } catch (e) { /* 忽略 */ }
  document.getElementById('apiKeyInput').value = '';

  // 对局记录（只显示当前学习者的，作用域与"清空"一致）
  const listEl = document.getElementById('drawerRecordsList');
  listEl.innerHTML = '<p style="color:#9a9a9a">加载中...</p>';
  try {
    const res = await getJSON('/game/history?learner_id=' + learnerId);
    if (res.success && res.data && res.data.games.length) {
      listEl.innerHTML = res.data.games.map(historyItemHtml).join('');
    } else {
      listEl.innerHTML = '<p style="color:#9a9a9a">暂无对局记录</p>';
    }
  } catch (e) {
    listEl.innerHTML = '<p style="color:#9a9a9a">加载失败</p>';
  }
}

async function saveApiKey() {
  const key = document.getElementById('apiKeyInput').value.trim();
  if (!key) { showToast('请输入新 Key 再保存（当前 Key 已隐藏）'); return; }
  showThinking(true);
  const res = await post('/config/api-key', {api_key: key});
  showThinking(false);
  if (res.success) {
    currentKey = key;
    document.getElementById('apiKeyInput').value = '';
    document.getElementById('apiKeyMasked').textContent = '当前 Key：' + key.slice(0, 6) + '****' + key.slice(-4);
    showToast('API Key 已保存，新对局生效');
  } else {
    showToast(res.error || '保存失败');
  }
}

// ==================== 返回主页（未完成局不保存） ====================
async function backToHome() {
  const inProgress = gameId && !gameFinished;
  if (inProgress && !confirm('当前对局尚未完成，返回主页将不保存本局记录，确定返回吗？')) {
    return;
  }
  if (inProgress) {
    try {
      await post('/game/abandon', {game_id: gameId});
    } catch (e) { /* 忽略 */ }
  }
  resetToHome();
  closeDrawer();
}

function resetToHome() {
  gameId = '';
  gameFinished = false;
  isSettling = false;
  contacts = [];
  chatLogs = {};
  currentContactId = null;
  shownLinkIds = new Set();
  groupPinnedNotice = '';
  isProcessing = false;
  legitHintShown = false;
  setThinkingText('对方正在输入');
  setInputLocked(false);
  // 清空上一局残留的 UI（聊天记录 DOM + 左侧联系人 + 督导面板）
  document.getElementById('chatMessages').innerHTML = '';
  renderContacts();
  document.getElementById('supervisorPanel').classList.remove('show');
  document.getElementById('supervisorContent').innerHTML = '';
  showThinking(false);
  document.getElementById('scenarioInfo').textContent = '';
  document.getElementById('sceneSelect').style.display = 'flex';
  document.getElementById('chatHeader').style.display = 'none';
  document.getElementById('chatInput').style.display = 'none';
  document.getElementById('chatMessages').style.display = 'none';
  document.getElementById('supervisorPanel').classList.remove('show');
  document.getElementById('pressureBar').style.display = 'none';
  updateStatusInfo('请选择场景开始训练');
  loadScenarios();
}

/** 标题栏"关闭"按钮（复古玩笑） */
function closeWin() {
  showToast('系统提示：你没有权限关闭窗口，快去完成反诈训练！');
}

// ==================== Tab 切换 ====================
function switchTab(tab) {
  currentTab = tab;
  document.getElementById('tabContacts').classList.toggle('active', tab === 'contacts');
  document.getElementById('tabGroups').classList.toggle('active', tab === 'groups');
  renderContacts();
}

// ==================== 古早小广告（多种样式，不自动关闭） ====================
// 广告文案来自 frontend/ads.json（数据驱动）；加载失败回退到内置最小集
let AD_COPY = [
  {title: '好消息！！', text: '恭喜您被抽中第 8888 位幸运用户，点击领取 88 元红包！', btn: '立即领取', img: 'BabyRage.png', tip: '你被骗了！去拼多多刷两轮就老实了'},
  {title: '屠龙宝刀点击就送！！', text: '装备回收，一秒到账，是兄弟就来砍我！', btn: '点击就送', img: '4Head.png', tip: '你被骗了！有谁知道贪玩蓝月真的好玩吗？'},
];

async function loadAds() {
  try {
    const r = await fetch('/ads.json');
    const data = await r.json();
    if (Array.isArray(data) && data.length) AD_COPY = data;
  } catch (e) { /* 回退内置文案 */ }
}

const AD_STYLES = [
  {cls: 'ad-yellow', visual: 'sun', size: ''},        // 经典黄底金太阳
  {cls: 'ad-red', visual: 'coin', size: 'ad-wide'},   // 红底金币（宽版）
  {cls: 'ad-green', visual: 'trophy', size: 'ad-tall'}, // 绿底奖杯（窄版）
  {cls: 'ad-blue', visual: 'pc', size: 'ad-wide'},    // 蓝底电脑（宽版）
  {cls: 'ad-gold', visual: 'gift', size: 'ad-big'},   // 金底礼盒（大弹窗）
  {cls: 'ad-yellow', visual: 'star', size: ''},       // 星星（标准大小，内容完整显示）
];

// 已下载的搞笑梗图（所有弹窗必配一张；加载失败自动回退到 SVG 视觉）
const AD_IMGS = ['4Head.png', 'BabyRage.png', 'BibleThump.png', 'ANELE.png', 'AsianGlow.png'];
// 按文案语义优先匹配图片
const AD_IMG_HINT = [
  [/中奖|幸运|话费|红包|抽奖/, 'BabyRage.png'],
  [/屠龙|游戏|装备/, '4Head.png'],
  [/中毒|杀毒|修复/, 'ANELE.png'],
  [/减肥|秘方|瘦/, 'BibleThump.png'],
  [/办证|刻章/, 'AsianGlow.png'],
];

/** 为广告文案挑选搞笑图片（语义优先，否则随机） */
function pickAdImg(item) {
  if (item.img) return item.img;
  for (const [re, img] of AD_IMG_HINT) {
    if (re.test(item.title + item.text)) return img;
  }
  return AD_IMGS[Math.floor(Math.random() * AD_IMGS.length)];
}

const AD_VISUALS = {
  sun: '<div class="ad-sun"></div><span class="ad-char">奖</span>',
  coin: '<div class="ad-iconbox" style="background:#e67e22">' + icon('i-coin', 24) + '</div>',
  trophy: '<div class="ad-iconbox" style="background:#27ae60">' + icon('i-trophy', 24) + '</div>',
  pc: '<div class="ad-iconbox" style="background:#2e7cc4">' + icon('i-pc', 24) + '</div>',
  gift: '<div class="ad-iconbox" style="background:#c9961f">' + icon('i-gift', 24) + '</div>',
  star: '<div class="ad-iconbox" style="background:#8e44ad">' + icon('i-star', 22) + '</div>',
};

function spawnAd() {
  const container = document.getElementById('adContainer');
  // 不自动关闭：最多同时存在 3 个，达到上限不再弹出
  if (container.children.length >= 3) return;

  const item = AD_COPY[Math.floor(Math.random() * AD_COPY.length)];
  const style = AD_STYLES[Math.floor(Math.random() * AD_STYLES.length)];
  const side = Math.random() < 0.5 ? 'left' : 'right';
  // 所有弹窗必配搞笑图片；加载失败时用 dataset 中保存的 SVG 视觉替换（避免空白）
  const img = pickAdImg(item);
  const visualHtml = `<img class="ad-img" src="img/ads/${escapeHtml(img)}" data-fallback="${escapeHtml(AD_VISUALS[style.visual])}" onerror="this.outerHTML=this.dataset.fallback">`;

  const ad = document.createElement('div');
  ad.className = `ad-pop ${style.cls} ${style.size} ${side}`;
  ad.innerHTML = `
    <button class="ad-close" onclick="closeAd(this.parentNode)" title="关闭">${icon('i-x', 9)}</button>
    <div class="ad-visual">${visualHtml}</div>
    <div class="ad-body" onclick="adAction(event, this)" title="${escapeHtml(item.tip)}">
      <div class="ad-title">${escapeHtml(item.title)}</div>
      <div class="ad-text">${escapeHtml(item.text)}</div>
      <button class="ad-btn" onclick="adAction(event, this)">${escapeHtml(item.btn)}</button>
    </div>`;
  ad.dataset.tip = item.tip;
  container.appendChild(ad);

  requestAnimationFrame(() => ad.classList.add('show'));
  // 注意：不自动关闭，等用户手动点 × 或点按钮/内容
}

function closeAd(ad) {
  if (!ad || !ad.parentNode) return;
  ad.classList.remove('show');
  setTimeout(() => ad.remove(), 400);
}

function adAction(event, el) {
  if (event) event.stopPropagation();
  const ad = el ? el.closest('.ad-pop') : null;
  const tip = ad ? (ad.dataset.tip || '你被骗了！') : '你被骗了！';
  showToast(tip);
  closeAd(ad);
}

// ==================== 窗口拖动 ====================
function makeDraggable() {
  const win = document.getElementById('app');
  const bar = win.querySelector('.qq-titlebar');
  let dragging = false;
  let offsetX = 0;
  let offsetY = 0;

  bar.addEventListener('mousedown', (e) => {
    // 窗口按钮不触发拖动
    if (e.target.closest('.win-btn')) return;
    dragging = true;
    const rect = win.getBoundingClientRect();
    offsetX = e.clientX - rect.left;
    offsetY = e.clientY - rect.top;
    // 从 CSS 居中态切换到 left/top 定位
    win.style.transform = 'none';
    win.style.left = rect.left + 'px';
    win.style.top = rect.top + 'px';
    e.preventDefault();
  });

  document.addEventListener('mousemove', (e) => {
    if (!dragging) return;
    const rect = win.getBoundingClientRect();
    // 防止拖出屏幕（保留标题栏可抓取区域）
    const x = Math.max(-rect.width + 100, Math.min(e.clientX - offsetX, window.innerWidth - 100));
    const y = Math.max(0, Math.min(e.clientY - offsetY, window.innerHeight - 40));
    win.style.left = x + 'px';
    win.style.top = y + 'px';
  });

  document.addEventListener('mouseup', () => { dragging = false; });
}

/** 首次使用提示：未配置 API Key 时引导去抽屉设置（只提示一次） */
async function checkApiKey() {
  try {
    const res = await getJSON('/config/api-key');
    if (!res.success || res.data.api_key) return;
    if (localStorage.getItem('apikey_prompted')) return;
    showModal('尚未配置 API Key', `
      <p>首次使用需要配置 <b>DeepSeek API Key</b>，否则游戏里的 AI 角色无法回复。</p>
      <p style="font-size:11px;color:#999;margin-top:4px">
        获取地址：platform.deepseek.com → API Keys<br>
        配置后新开始的对局生效。
      </p>
      <button class="btn-primary" onclick="goSetApiKey()">去设置</button>
      <button onclick="closeModal();localStorage.setItem('apikey_prompted','1')">暂不设置</button>
    `);
  } catch (e) { /* 忽略 */ }
}

function goSetApiKey() {
  localStorage.setItem('apikey_prompted', '1');
  closeModal();
  openDrawer();
}

// ==================== 启动 ====================
loadScenarios();
makeDraggable();
makeModalDraggable();
initStarfield();
initCursorTrail();
loadAds();
checkApiKey();
maybeAutoQuiz();

// 在线人数随机跳动（复古装饰）
setInterval(() => {
  document.getElementById('onlineCount').textContent = 2 + Math.floor(Math.random() * 10);
}, 20000);

// 古早广告：首次 12 秒后弹出，之后每 50~90 秒随机弹一次（不自动关闭，最多同时 3 个）
setTimeout(spawnAd, 12000);
setInterval(() => setTimeout(spawnAd, Math.random() * 10000), 50000);
