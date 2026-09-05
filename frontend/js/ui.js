// ==================== UI 层（渲染与弹窗） ====================

/** HTML 转义（防止 LLM 输出里的标签破坏页面） */
function escapeHtml(text) {
  return String(text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

/** 文本换行 → <br> */
function nl2br(text) {
  return escapeHtml(text).replace(/\n/g, '<br>');
}

/** SVG 图标 */
function icon(name, size) {
  const s = size ? `style="width:${size}px;height:${size}px"` : '';
  return `<svg class="icon" ${s}><use href="#${name}"/></svg>`;
}

/** 难度星级（SVG 星） */
function renderStars(difficulty) {
  let html = '';
  for (let i = 1; i <= 5; i++) {
    html += i <= difficulty
      ? `<svg class="icon" style="width:11px;height:11px;fill:#e8b53a;stroke:#c9961f"><use href="#i-star"/></svg>`
      : `<svg class="icon" style="width:11px;height:11px;fill:none;stroke:#ccc"><use href="#i-star-o"/></svg>`;
  }
  return html;
}

/** 场景类型圆点 */
function typeDot(isFraud) {
  return `<span class="type-dot ${isFraud ? 'red' : 'green'}"></span>${isFraud ? '诈骗' : '合法'}`;
}

/** 联系人列表（QQ 好友分组风格） */
function renderContacts() {
  const el = document.getElementById('contactList');
  const groups = currentTab === 'groups'
    ? [{title: '我的群组', types: ['group']}]
    : [
        {title: '我的好友', types: ['official', 'friend']},
        {title: '最近联系人', types: ['fraudster']},
        {title: '我的服务', types: ['supervisor']},
      ];

  const iconMap = {fraudster: 'i-user', official: 'i-building', friend: 'i-user', supervisor: 'i-shield', group: 'i-users'};
  const subMap = {fraudster: '联系人', official: '官方机构', friend: '好友', supervisor: '反诈督导', group: '班级群'};

  let html = '';
  for (const g of groups) {
    const list = contacts.filter(c => g.types.includes(c.type));
    if (!list.length) continue;
    html += `<div class="group-title" onclick="collapseGroup(this)"><span>${escapeHtml(g.title)}</span><span>(${list.length})</span></div>`;
    html += list.map(c => `
      <div class="contact-item${currentContactId === c.id ? ' active' : ''}" onclick="selectContact('${c.id}')">
        <div class="avatar ${c.type}">${icon(iconMap[c.type] || 'i-user', 15)}</div>
        <div class="contact-info">
          <div class="contact-name">${escapeHtml(c.name)}</div>
          <div class="contact-sub">${escapeHtml(c.sub || subMap[c.type] || '')}</div>
        </div>
      </div>`).join('');
  }
  el.innerHTML = html;
}

/** 点击分组标题折叠/展开（QQ 风格） */
function collapseGroup(el) {
  let node = el.nextElementSibling;
  while (node && !node.classList.contains('group-title')) {
    node.style.display = node.style.display === 'none' ? '' : 'none';
    node = node.nextElementSibling;
  }
}

function selectContact(id) {
  currentContactId = id;
  renderContacts();
  const c = contacts.find(x => x.id === id);
  if (!c) return;
  const titleEl = document.getElementById('chatTitle');
  if (c.type === 'group') {
    titleEl.textContent = c.name + '（群聊）';
    document.getElementById('msgInput').placeholder = '在班级群发言...';
  } else {
    titleEl.textContent = c.name;
    document.getElementById('msgInput').placeholder =
      c.type === 'friend' ? '给朋友发消息...' : '输入消息...';
  }
  renderChatForContact(id);
}

function renderChatForContact(id) {
  const msgs = document.getElementById('chatMessages');
  const log = chatLogs[id] || [];
  const c = contacts.find(x => x.id === id);
  let html = '';
  if (c && c.type === 'group' && groupPinnedNotice) {
    html += `<div class="group-pinned">${icon('i-pin', 11)} ${escapeHtml(groupPinnedNotice)}</div>`;
  }
  // 全局黄色系统消息（开场剧情/核实提示等）固定在视图里：切换联系人/收到新消息后
  // 整窗重渲染时不再把它们洗掉
  const sysLog = chatLogs['system'] || [];
  if (sysLog.length) {
    html += sysLog.map(m => renderOneMsg(m)).join('');
  }
  html += log.map(m => renderOneMsg(m)).join('');
  msgs.innerHTML = html;
  msgs.scrollTop = msgs.scrollHeight;
}

function renderOneMsg(m) {
  if (m.type === 'system') return `<div class="msg-row system"><div class="msg-bubble">${m.text}</div></div>`;
  if (m.type === 'self') return `<div class="msg-row self"><div class="msg-sender">你</div><div class="msg-bubble">${m.text}${m.links || ''}</div></div>`;
  if (m.type === 'other') return `<div class="msg-row other"><div class="msg-sender">${escapeHtml(m.sender || '')}</div><div class="msg-bubble">${m.text}${m.links || ''}</div></div>`;
  return '';
}

function addMsg(type, text, contactId, senderName, linksHtml, raw) {
  contactId = contactId || currentContactId || 'system';
  if (!chatLogs[contactId]) chatLogs[contactId] = [];
  // raw=true 表示 text 已是 HTML（调用方需自行转义动态内容）；否则按纯文本转义
  const displayText = raw ? text : nl2br(text);
  chatLogs[contactId].push({type, text: displayText, sender: senderName, links: linksHtml || ''});
  if (contactId === currentContactId || type === 'system') {
    const msgs = document.getElementById('chatMessages');
    msgs.innerHTML += renderOneMsg({type, text: displayText, sender: senderName, links: linksHtml || ''});
    msgs.scrollTop = msgs.scrollHeight;
  }
}

/** 渲染钓鱼链接按钮（追加到指定联系人的聊天记录） */
function renderLinkButtons(contactId, links) {
  if (!links || !links.length) return;
  const newOnes = links.filter(l => !shownLinkIds.has(l.link_id));
  if (!newOnes.length) return;
  newOnes.forEach(l => shownLinkIds.add(l.link_id));
  const html = newOnes.map(l =>
    `<button class="link-btn" onclick="clickLink('${l.link_id}')">${icon('i-link', 11)} ${escapeHtml(l.link_text)}</button>`
  ).join(' ');
  addMsg('other', '（对方发来一个链接）', contactId, '', html);
}

/** 弹窗（老 QQ 对话框样式；标题栏可拖动） */
function showModal(title, content, wide) {
  resetModalPosition();
  document.getElementById('modalTitle').textContent = title;
  document.getElementById('modalBody').innerHTML = content;
  document.getElementById('modalContent').classList.toggle('wide', !!wide);
  document.getElementById('modalOverlay').classList.add('show');
}

/** 重置弹窗位置（拖拽后恢复为默认居中） */
function resetModalPosition() {
  const box = document.getElementById('modalContent');
  box.style.position = '';
  box.style.left = '';
  box.style.top = '';
  box.style.margin = '';
}

/** 弹窗标题栏拖拽（拖动标题栏移动弹窗） */
function makeModalDraggable() {
  // 监听整个标题栏 div（而非仅文字 span），关闭按钮除外
  const titleBar = document.getElementById('modalTitle').parentElement;
  const box = document.getElementById('modalContent');
  let dragging = false;
  let offsetX = 0;
  let offsetY = 0;

  titleBar.addEventListener('mousedown', (e) => {
    if (e.target.closest('.modal-close')) return; // 关闭按钮不触发拖拽
    dragging = true;
    const rect = box.getBoundingClientRect();
    offsetX = e.clientX - rect.left;
    offsetY = e.clientY - rect.top;
    // 从 overlay 居中切换到固定定位
    box.style.position = 'fixed';
    box.style.left = rect.left + 'px';
    box.style.top = rect.top + 'px';
    box.style.margin = '0';
    e.preventDefault();
  });

  document.addEventListener('mousemove', (e) => {
    if (!dragging) return;
    box.style.left = (e.clientX - offsetX) + 'px';
    box.style.top = (e.clientY - offsetY) + 'px';
  });

  document.addEventListener('mouseup', () => { dragging = false; });
}

function closeModal() {
  document.getElementById('modalOverlay').classList.remove('show');
}

function showToast(msg) {
  const t = document.createElement('div');
  t.className = 'env-toast';
  t.innerHTML = icon('i-bell', 13) + ' ' + escapeHtml(msg);
  document.body.appendChild(t);
  setTimeout(() => t.remove(), 4000);
}

/** 督导面板 */
function showSupervisor(text) {
  const panel = document.getElementById('supervisorPanel');
  let html = text
    .replace(/###?\s*(.+)/g, '<h3>$1</h3>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n\n/g, '<br><br>')
    .replace(/\n/g, '<br>');
  document.getElementById('supervisorContent').innerHTML = html;
  panel.classList.add('show');
}

function toggleSupervisor() {
  document.getElementById('supervisorPanel').classList.toggle('show');
}

/** 思考中提示 */
function showThinking(show) {
  document.getElementById('thinkingIndicator').style.display = show ? 'inline' : 'none';
}

/** 设置状态提示文案（如"对方正在输入"/"正在结算中"） */
function setThinkingText(text) {
  const el = document.getElementById('thinkText');
  if (el) el.textContent = text;
}

/** 锁定/解锁聊天输入区（判断结算中与对局结束后禁止输入） */
function setInputLocked(locked) {
  const area = document.querySelector('.chat-input-area');
  if (!area) return;
  const textarea = document.getElementById('msgInput');
  textarea.disabled = locked;
  area.querySelectorAll('.action-btns button').forEach(b => { b.disabled = locked; });
  const sendBtn = area.querySelector('.btn-send');
  if (sendBtn) sendBtn.disabled = locked;
  if (locked && gameFinished) {
    textarea.placeholder = '本局已结束，可通过右上角菜单返回主页';
  }
}

/** 压力条 */
function updatePressureBar(state) {
  const bar = document.getElementById('pressureBar');
  if (state && state.pressure_active) {
    document.getElementById('pressureText').textContent = '时间压力：' + (state.pressure_deadline || '请尽快处理！');
    bar.style.display = 'inline-flex';
  } else {
    bar.style.display = 'none';
  }
}

/** 更新底部状态栏信息 */
function updateStatusInfo(text) {
  document.getElementById('statusInfo').textContent = text;
}

/** 评分标准文案（统一维护） */
const SCORE_STANDARD_TEXT = '评分标准：最终判断 40% · 调查行为 25%（独立核实渠道为关键加分）· 警觉度 20% · 手法细节发现 10% · 调查效率 5%。等级：S≥90 / A≥75 / B≥60 / C≥40 / D<40。向钓鱼页面提交敏感信息将被判"被骗"，评分上限 15 分。';

/** 评分问号标识（纯 CSS hover 显示评分标准） */
function renderScoreHint() {
  return `<span class="score-hint">?<span class="score-tip">${escapeHtml(SCORE_STANDARD_TEXT)}</span></span>`;
}
