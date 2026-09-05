// ==================== API 层（网络请求） ====================
const API = '/api';

/** POST JSON */
async function post(url, data = {}) {
  const r = await fetch(API + url, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(data),
  });
  return r.json();
}

/** GET JSON */
async function getJSON(url) {
  const r = await fetch(API + url);
  return r.json();
}

/**
 * 读取 SSE 流，逐事件回调 onEvent(eventType, data)
 */
async function readSSE(resp, onEvent) {
  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let lastEvent = '';

  while (true) {
    const {done, value} = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, {stream: true});
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';

    for (const line of lines) {
      if (line.startsWith('event: ')) { lastEvent = line.slice(7).trim(); continue; }
      if (!line.startsWith('data: ')) continue;
      try {
        const data = JSON.parse(line.slice(6));
        onEvent(lastEvent, data);
      } catch (e) { /* 忽略无法解析的事件 */ }
    }
  }
}
