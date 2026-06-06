// ===== Navigation =====
function navigate(page) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
  document.getElementById(`page-${page}`).classList.add('active');
  document.querySelector(`.nav-item[data-page="${page}"]`).classList.add('active');
  const titles = { dashboard:'首页', assets:'资产档案', 'ai-analysis':'AI 分析',
    market:'市场信息', actions:'投资 Trace', review:'复盘', memory:'长期记忆', agent:'Agent Trace', settings:'设置' };
  document.getElementById('page-title').textContent = titles[page] || page;
  // Refresh data on navigation
  if (page === 'dashboard') loadDashboard();
  else if (page === 'assets') { loadTags(); loadAssets(); }
  else if (page === 'ai-analysis') loadAIHistory();
  else if (page === 'actions') loadDecisions();
  else if (page === 'review') loadReviews();
  else if (page === 'memory') loadMemories();
  else if (page === 'agent') loadAgentRuns();
  else if (page === 'market') loadMarketHistory();
}
document.querySelectorAll('.nav-item').forEach(el => {
  el.addEventListener('click', () => navigate(el.dataset.page));
});

// ===== Toast =====
function showToast(msg, type='success') {
  const c = document.getElementById('toast-container');
  const t = document.createElement('div'); t.className = `toast ${type}`;
  const labels = { success:'完成', error:'错误', warning:'注意' };
  t.innerHTML = `<strong>${labels[type]||'提示'}</strong><span>${msg}</span>`;
  c.appendChild(t);
  setTimeout(() => { t.style.opacity='0'; t.style.transition='opacity 0.3s'; setTimeout(()=>t.remove(),300); }, 3000);
}

// ===== Modal helpers =====
function openModal(id) { document.getElementById(id).classList.add('open'); }
function closeModal(id) { document.getElementById(id).classList.remove('open'); }
document.querySelectorAll('.modal-overlay').forEach(el => {
  el.addEventListener('click', (e) => { if(e.target === el) el.classList.remove('open'); });
});

// ===== Date =====
function fmtDate(d) {
  const dt = d ? new Date(d) : new Date();
  return dt.toLocaleDateString('zh-CN', { year:'numeric', month:'long', day:'numeric', weekday:'short' });
}
function todayStr() { return new Date().toISOString().slice(0,10); }
document.getElementById('header-date').textContent = fmtDate();

// ===== Format helpers =====
function fmtMoney(v) { return `¥${(v||0).toLocaleString('zh-CN', {minimumFractionDigits:2, maximumFractionDigits:2})}`; }
function fmtPct(v) { const n = parseFloat(v)||0; return `${n>=0?'+':''}${n.toFixed(2)}%`; }
function numOrNull(value) { const n = parseFloat(value); return Number.isFinite(n) ? n : null; }
function parseAssetChange(raw) {
  const text = String(raw || '').trim().replace(/,/g, '');
  if (!text) return null;
  const n = Number(text);
  if (!Number.isFinite(n) || n === 0) return null;
  return {
    signedAmount: n,
    amount: Math.abs(n),
    type: n < 0 ? '减仓 / 卖出' : '加仓 / 买入'
  };
}
function assetTypeTag(type) {
  const map = { '股票':'tag-stock', '基金':'tag-fund', '贵金属':'tag-metal', '债券':'tag-bond', '债券/债权':'tag-bond', '现金':'tag-cash' };
  return `<span class="tag ${map[type]||'tag-cash'}">${type}</span>`;
}
function riskTag(level) {
  const map = { '低':'tag-risk-low', '中低':'tag-risk-low', '中':'tag-risk-mid', '中高':'tag-risk-mid', '高':'tag-risk-high' };
  return `<span class="tag ${map[level]||'tag-risk-mid'}">${level}</span>`;
}
function isIncreaseType(type) { return ['买入', '加仓', '加仓 / 买入'].includes(type); }
function isDecreaseType(type) { return ['卖出', '减仓', '减仓 / 卖出'].includes(type); }
function transactionTypeClass(type) {
  if (isIncreaseType(type)) return 'tag-profit';
  if (isDecreaseType(type)) return 'tag-loss';
  return '';
}

async function api(method, path, body) {
  const opts = { method, headers: { 'Content-Type':'application/json' } };
  if (body) opts.body = JSON.stringify(body);
  try {
    const res = await fetch(`${API_BASE}${path}`, opts);
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || data.message || '请求失败');
    return data;
  } catch(e) {
    if (e.message.includes('Failed to fetch') || e.message.includes('NetworkError')) {
      throw new Error('无法连接到后端服务，请确认后端已启动 (python main.py)');
    }
    throw e;
  }
}
