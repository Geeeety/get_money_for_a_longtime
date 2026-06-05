// ===== State =====
const API_BASE = '/api';
let assets = [];
let reviews = [];
let aiHistory = [];
let aiConfigs = [];
let marketHistory = [];
let memories = [];
let agentRuns = [];
let decisions = [];
let strategyTags = [];
let followUpMessages = [];
let allocationChart = null;
let onboardingShown = false;
let currentAssetDetailId = null;
let currentTransactionAsset = null;
let currentAdviceId = null;
let assetViewMode = localStorage.getItem('assetViewMode') || 'table';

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
function setAssetView(view) {
  assetViewMode = view === 'card' ? 'card' : 'table';
  localStorage.setItem('assetViewMode', assetViewMode);
  const tableView = document.getElementById('asset-table-view');
  const cardView = document.getElementById('asset-card-view');
  const tableBtn = document.getElementById('asset-view-table-btn');
  const cardBtn = document.getElementById('asset-view-card-btn');
  if (!tableView || !cardView) return;
  tableView.style.display = assetViewMode === 'table' ? 'block' : 'none';
  cardView.style.display = assetViewMode === 'card' ? 'grid' : 'none';
  tableBtn?.classList.toggle('active', assetViewMode === 'table');
  cardBtn?.classList.toggle('active', assetViewMode === 'card');
}
function renderAssetCards(emptyText = '暂无资产档案，点击「新增资产档案」添加') {
  const el = document.getElementById('asset-card-view');
  if (!el) return;
  if (assets.length === 0) {
    el.innerHTML = `<div class="card empty-state" style="grid-column:1/-1;"><p>${emptyText}</p></div>`;
    return;
  }
  el.innerHTML = assets.map(a => {
    const currentValue = a.current_value || 0;
    const cost = a.cost_basis || 0;
    const profit = a.current_profit ?? (currentValue - cost);
    const profitRate = a.profit_rate ?? (cost > 0 ? (profit / cost) * 100 : 0);
    const maxValue = Math.max(currentValue, cost, 1);
    const valueWidth = Math.max(2, Math.min(100, (currentValue / maxValue) * 100));
    const costWidth = Math.max(2, Math.min(100, (cost / maxValue) * 100));
    const profitWidth = profit === 0 ? 4 : Math.max(8, Math.min(100, Math.abs(profitRate || 0)));
    const profitColor = profit >= 0 ? 'var(--success)' : 'var(--danger)';
    return `
      <div class="asset-card">
        <div class="asset-card-header">
          <div>
            <div class="asset-card-title">${a.asset_name}</div>
            <div class="asset-card-meta">
              ${assetTypeTag(a.asset_type)}
              <span class="tag" style="background:#f1f5f9;color:#475569;">${a.strategy_tags || '未标记'}</span>
            </div>
          </div>
          <span class="tag" style="background:#f1f5f9;color:#475569;">${a.status || '持有中'}</span>
        </div>

        <div class="asset-card-profit">
          <div>
            <span>当前收益</span>
            <strong class="${profit >= 0 ? 'tag-profit' : 'tag-loss'}">${profit >= 0 ? '+' : ''}${fmtMoney(profit)}</strong>
          </div>
          <div style="text-align:right;">
            <span>收益率</span>
            <strong class="${profitRate >= 0 ? 'tag-profit' : 'tag-loss'}" style="font-size:1.05rem;">${cost > 0 ? fmtPct(profitRate) : '--'}</strong>
          </div>
        </div>

        <div class="asset-profit-strip" title="收益强度">
          <span style="width:${profitWidth}%;background:${profitColor};"></span>
        </div>

        <div class="asset-compare">
          <div class="asset-compare-row">
            <span>市值</span>
            <div class="asset-compare-track"><div class="asset-compare-fill" style="width:${valueWidth}%;background:var(--primary);"></div></div>
            <strong>${fmtMoney(currentValue)}</strong>
          </div>
          <div class="asset-compare-row">
            <span>总投资</span>
            <div class="asset-compare-track"><div class="asset-compare-fill" style="width:${costWidth}%;background:var(--text-muted);"></div></div>
            <strong>${cost > 0 ? fmtMoney(cost) : '--'}</strong>
          </div>
        </div>

        <div class="text-sm text-muted">${a.holding_reason ? a.holding_reason.slice(0, 44) : '暂无持有原因'}${a.holding_reason && a.holding_reason.length > 44 ? '...' : ''}</div>
        <div class="asset-card-actions">
          <button class="btn btn-outline btn-sm" onclick="openAssetDetail(${a.id})">查看档案</button>
          <button class="btn btn-primary btn-sm" onclick="openTransactionModal(${a.id})">记录变动</button>
          <span class="text-sm text-muted" style="align-self:center;">${a.transaction_count || 0} 条变动</span>
        </div>
      </div>`;
  }).join('');
}

// ==================== API CALLS ====================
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

// ==================== DASHBOARD ====================
async function loadDashboard() {
  try {
    const data = await api('GET', '/assets/overview');
    document.getElementById('dash-total').textContent = fmtMoney(data.total_value);
    document.getElementById('dash-total-sub').textContent = `上次更新: ${fmtDate(data.last_updated)}`;
    document.getElementById('dash-profit').textContent = fmtMoney(data.total_profit);
    document.getElementById('dash-profit').className = 'metric-value ' + ((data.total_profit||0) >= 0 ? '' : 'tag-loss');
    document.getElementById('dash-profit-rate').textContent = `收益率: ${fmtPct(data.profit_rate)}`;
    document.getElementById('dash-risk').innerHTML = riskTag(data.risk_level || '中');
    document.getElementById('dash-risk-desc').textContent = data.risk_description || '暂无评估';
    document.getElementById('dash-count').textContent = data.asset_count || 0;

    // Allocation chart
    if (allocationChart) allocationChart.destroy();
    const alloc = data.allocation || {};
    const labels = Object.keys(alloc); const values = Object.values(alloc);
    const colors = ['#1f5eff','#16a34a','#f59e0b','#64748b','#0f172a'];
    const chartCanvas = document.getElementById('chart-allocation');
    const legendEl = document.getElementById('allocation-legend');
    if (labels.length > 0) {
      if (typeof Chart !== 'undefined') {
        chartCanvas.style.display = 'block';
        const ctx = chartCanvas.getContext('2d');
        allocationChart = new Chart(ctx, {
          type: 'doughnut',
          data: { labels, datasets: [{ data: values, backgroundColor: colors.slice(0,labels.length), borderWidth: 2, borderColor: '#fff' }] },
          options: { responsive: true, plugins: { legend: { display: false } } }
        });
        legendEl.innerHTML = labels.map((l,i) =>
          `<span><span class="legend-dot" style="background:${colors[i%colors.length]};"></span>${l} ${values[i].toFixed(1)}%</span>`
        ).join('');
      } else {
        chartCanvas.style.display = 'none';
        legendEl.innerHTML = labels.map((l,i) => `
          <div class="allocation-bar">
            <div class="allocation-bar-label"><span><span class="legend-dot" style="background:${colors[i%colors.length]};"></span>${l}</span><strong>${values[i].toFixed(1)}%</strong></div>
            <div class="allocation-bar-track"><span style="width:${Math.max(2, values[i])}%;background:${colors[i%colors.length]};"></span></div>
          </div>`).join('');
      }
    } else {
      chartCanvas.style.display = 'none';
      legendEl.textContent = '暂无资产数据';
    }

    // AI Advice
    const adviceEl = document.getElementById('dash-advice');
    if (data.latest_advice) {
      const summary = data.latest_advice.summary || data.latest_advice.advice || '';
      adviceEl.innerHTML = `
        <div class="dashboard-advice-summary">${summary}</div>
        <div class="dashboard-advice-meta">
          <span class="tag" style="background:var(--primary-light);color:var(--primary-dark);">${fmtDate(data.latest_advice.created_at)}</span>
          <span class="tag" style="background:#f1f5f9;color:#475569;">已保存建议 #${data.latest_advice.id}</span>
        </div>
        <div class="disclaimer-strip">AI 分析仅供参考，不构成任何投资建议。投资有风险，决策需谨慎。</div>`;
    } else {
      adviceEl.innerHTML = `<div class="empty-copy">暂无分析，请先生成 AI 分析。</div>
        <button class="btn btn-primary btn-sm mt-2" onclick="navigate('ai-analysis')">生成分析</button>`;
    }

    // Recent decisions
    const decEl = document.getElementById('dash-recent-decisions');
    if (data.recent_decisions && data.recent_decisions.length > 0) {
      decEl.innerHTML = data.recent_decisions.slice(0,5).map(d => `
        <div class="trace-row">
          <div class="trace-main">
            <span class="tag ${transactionTypeClass(d.decision_type)}">${d.decision_type}</span>
            <span class="trace-asset">${d.asset_name || '未关联资产'}</span>
          </div>
          <span class="text-muted text-sm">${fmtDate(d.decision_time)}</span>
        </div>`).join('');
    } else {
      decEl.innerHTML = '<div class="empty-copy">暂无投资行动记录。</div>';
    }
  } catch(e) {
    document.getElementById('dash-total').textContent = '--';
    document.getElementById('dash-total-sub').textContent = e.message;
  }
}

// ==================== TAGS ====================
async function loadTags() {
  try {
    strategyTags = await api('GET', '/tags') || [];
    renderStrategyOptions();
    renderTagList();
  } catch(e) { /* ignore */ }
}

function selectedTagNames() {
  const sel = document.getElementById('asset-strategy');
  return Array.from(sel?.selectedOptions || []).map(opt => opt.value);
}

function renderStrategyOptions(selectedText = null) {
  const sel = document.getElementById('asset-strategy');
  if (!sel) return;
  const selected = new Set(
    (selectedText == null ? selectedTagNames().join('、') : selectedText)
      .split(/[、,，]/)
      .map(s => s.trim())
      .filter(Boolean)
  );
  const tags = strategyTags.length > 0 ? strategyTags : [
    { tag_name:'长期核心' }, { tag_name:'短期机会' }, { tag_name:'避险资产' }, { tag_name:'现金流' }, { tag_name:'观察中' }
  ];
  sel.innerHTML = tags.map(tag => {
    const name = tag.tag_name;
    return `<option value="${name}"${selected.has(name) ? ' selected' : ''}>${name}</option>`;
  }).join('');
}

function renderTagList() {
  const el = document.getElementById('tag-list');
  if (!el) return;
  if (strategyTags.length === 0) {
    el.innerHTML = '<div class="text-muted text-sm">暂无标签</div>';
    return;
  }
  el.innerHTML = strategyTags.map(tag => `
    <div style="display:flex;justify-content:space-between;gap:12px;align-items:center;padding:10px 0;border-bottom:1px solid var(--border);">
      <div>
        <span class="tag" style="background:#f1f5f9;color:#475569;">${tag.tag_name}</span>
        <span class="text-sm text-muted">${tag.tag_type || '策略'} ${tag.description ? '· ' + tag.description : ''}</span>
      </div>
      <button class="btn btn-danger btn-sm" onclick="deleteTag(${tag.id})">删除</button>
    </div>`).join('');
}

async function openTagModal() {
  await loadTags();
  openModal('tag-modal');
}

async function createTag() {
  const tagName = document.getElementById('tag-name').value.trim();
  if (!tagName) { showToast('请输入标签名称', 'error'); return; }
  try {
    await api('POST', '/tags', {
      tag_name: tagName,
      tag_type: document.getElementById('tag-type').value,
      description: document.getElementById('tag-desc').value.trim()
    });
    document.getElementById('tag-name').value = '';
    document.getElementById('tag-desc').value = '';
    showToast('标签已创建');
    await loadTags();
  } catch(e) { showToast(e.message, 'error'); }
}

async function deleteTag(id) {
  if (!confirm('确定删除这个标签吗？已打标资产也会移除该标签。')) return;
  try {
    await api('DELETE', `/tags/${id}`);
    showToast('标签已删除');
    await loadTags();
    loadAssets();
  } catch(e) { showToast(e.message, 'error'); }
}

async function syncAssetTags(assetId, tagNames) {
  if (!assetId || strategyTags.length === 0) return;
  const ids = strategyTags.filter(tag => tagNames.includes(tag.tag_name)).map(tag => tag.id);
  await api('PUT', `/assets/${assetId}/tags`, { tag_ids: ids });
}

// ==================== ASSETS ====================
async function loadAssets() {
  try {
    if (strategyTags.length === 0) await loadTags();
    const filterType = document.getElementById('asset-type-filter')?.value || '';
    const path = filterType ? `/assets?asset_type=${encodeURIComponent(filterType)}` : '/assets';
    const emptyText = filterType ? `暂无「${filterType}」类型资产` : '暂无资产档案，点击「新增资产档案」添加';
    assets = await api('GET', path) || [];
    const tbody = document.getElementById('asset-table-body');
    if (assets.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" class="text-center text-muted">${emptyText}</td></tr>`;
      renderAssetCards(emptyText);
      setAssetView(assetViewMode);
      return;
    }
    tbody.innerHTML = assets.map(a => {
      const profit = a.current_profit ?? ((a.current_value||0) - (a.cost_basis||0));
      const profitRate = a.profit_rate ?? (a.cost_basis > 0 ? ((profit / a.cost_basis) * 100) : 0);
      return `<tr>
        <td>
          <button class="btn btn-outline btn-sm" style="padding:4px 8px;margin-right:8px;" onclick="openAssetDetail(${a.id})">档案</button>
          <strong>${a.asset_name}</strong>
          <div class="text-muted text-sm">${a.holding_reason ? a.holding_reason.slice(0,28) : '暂无持有原因'}</div>
        </td>
        <td>${assetTypeTag(a.asset_type)}</td>
        <td>${fmtMoney(a.current_value)}</td>
        <td>${a.cost_basis ? fmtMoney(a.cost_basis) : '<span class="text-muted">--</span>'}</td>
        <td class="${profit>=0?'tag-profit':'tag-loss'}">${profit>=0?'+':''}${fmtMoney(profit)}</td>
        <td class="${profitRate>=0?'tag-profit':'tag-loss'}">${fmtPct(profitRate)}</td>
        <td>
          <span class="tag" style="background:#f1f5f9;color:#475569;">${a.status || '持有中'}</span>
          <div class="text-muted text-sm">${a.transaction_count || 0} 条变动</div>
        </td>
        <td>
          <button class="btn btn-primary btn-sm" onclick="openTransactionModal(${a.id})">记录变动</button>
          <button class="btn btn-outline btn-sm" onclick="editAsset(${a.id})">编辑档案</button>
          <button class="btn btn-danger btn-sm" onclick="deleteAsset(${a.id})">删除</button>
        </td>
      </tr>`;
    }).join('');
    renderAssetCards();
    setAssetView(assetViewMode);
  } catch(e) {
    document.getElementById('asset-table-body').innerHTML = `<tr><td colspan="8" class="text-center text-muted">${e.message}</td></tr>`;
    document.getElementById('asset-card-view').innerHTML = `<div class="card" style="grid-column:1/-1;"><p class="text-sm text-muted">${e.message}</p></div>`;
    setAssetView(assetViewMode);
  }
}

function openAssetModal(data) {
  if (strategyTags.length === 0) loadTags();
  document.getElementById('asset-edit-id').value = data?.id || '';
  document.getElementById('asset-modal-title').textContent = data ? '编辑资产档案' : '新增资产档案';
  document.getElementById('asset-value-label').textContent = data ? '当前市值 (元) *' : '资产变更 *';
  document.getElementById('asset-name').value = data?.asset_name || '';
  document.getElementById('asset-type').value = data?.asset_type || '基金';
  document.getElementById('asset-value').value = data?.current_value || '';
  document.getElementById('asset-date').value = todayStr();
  document.getElementById('asset-profit').value = data?.current_profit || '';
  renderStrategyOptions(data?.strategy_tags || '长期核心');
  document.getElementById('asset-reason').value = data?.holding_reason || '';
  openModal('asset-modal');
}

function editAsset(id) {
  const a = assets.find(x => x.id === id);
  if (a) openAssetModal(a);
}

async function saveAsset() {
  const id = document.getElementById('asset-edit-id').value;
  const profit = numOrNull(document.getElementById('asset-profit').value);
  const rawAssetValue = document.getElementById('asset-value').value;
  const change = parseAssetChange(rawAssetValue);
  const tagNames = selectedTagNames();
  const data = {
    asset_name: document.getElementById('asset-name').value.trim(),
    asset_type: document.getElementById('asset-type').value,
    current_value: 0,
    cost_basis: null,
    current_profit: profit,
    strategy_tags: tagNames.join('、') || '长期核心',
    holding_reason: document.getElementById('asset-reason').value.trim()
  };
  if (!data.asset_name) { showToast('请输入资产名称', 'error'); return; }

  if (id) {
    const currentValue = numOrNull(rawAssetValue);
    if (currentValue == null || currentValue < 0) { showToast('请输入有效的当前市值', 'error'); return; }
    data.current_value = currentValue;
  } else {
    if (!change) { showToast('请输入有效的资产变更金额', 'error'); return; }
    data.initial_change_type = change.type;
    data.initial_change_amount = change.amount;
    data.initial_change_date = document.getElementById('asset-date').value || todayStr();
    data.cost_basis = isIncreaseType(change.type) ? change.amount : 0;
    data.current_value = isIncreaseType(change.type) ? change.amount + (profit || 0) : 0;
    data.current_profit = profit ?? (data.current_value - (data.cost_basis || 0));
  }

  try {
    if (id) {
      await api('PUT', `/assets/${id}`, data);
      await syncAssetTags(parseInt(id, 10), tagNames);
      showToast('资产档案已更新');
    } else {
      const created = await api('POST', '/assets', data);
      await syncAssetTags(created.id, tagNames);
      showToast('资产档案已添加，并生成初始建档记录');
    }
    closeModal('asset-modal');
    loadAssets();
  } catch(e) { showToast(e.message, 'error'); }
}

async function deleteAsset(id) {
  if (!confirm('确定要删除该资产档案吗？档案内的资产变动记录也会被删除。')) return;
  try {
    await api('DELETE', `/assets/${id}`);
    showToast('资产档案已删除');
    loadAssets();
  } catch(e) { showToast(e.message, 'error'); }
}

async function openAssetDetail(id) {
  try {
    const data = await api('GET', `/assets/${id}`);
    currentAssetDetailId = id;
    const a = data.asset;
    document.getElementById('asset-detail-id').value = id;
    document.getElementById('asset-detail-title').textContent = a.asset_name;
    document.getElementById('asset-detail-meta').innerHTML =
      `${assetTypeTag(a.asset_type)} <span class="tag" style="background:#f1f5f9;color:#475569;margin-left:6px;">${a.strategy_tags || '--'}</span>
       <span style="margin-left:8px;">${a.status || '持有中'}</span>
       <span style="margin-left:8px;">更新于 ${fmtDate(a.updated_at)}</span>`;
    document.getElementById('detail-value').textContent = fmtMoney(a.current_value);
    document.getElementById('detail-cost').textContent = a.cost_basis ? fmtMoney(a.cost_basis) : '--';
    const profit = a.current_profit ?? ((a.current_value || 0) - (a.cost_basis || 0));
    document.getElementById('detail-profit').textContent = `${profit >= 0 ? '+' : ''}${fmtMoney(profit)}`;
    document.getElementById('detail-profit').className = `card-value ${profit >= 0 ? 'tag-profit' : 'tag-loss'}`;
    document.getElementById('detail-rate').textContent = fmtPct(a.profit_rate);
    document.getElementById('detail-rate').className = `card-value ${a.profit_rate >= 0 ? 'tag-profit' : 'tag-loss'}`;

    const rows = data.transactions || [];
    const tbody = document.getElementById('asset-transaction-body');
    if (rows.length === 0) {
      tbody.innerHTML = '<tr><td colspan="6" class="text-center text-muted">暂无变动记录</td></tr>';
    } else {
      tbody.innerHTML = rows.map(t => {
        const valueDiff = (t.value_after || 0) - (t.value_before || 0);
        const costDiff = (t.cost_after ?? 0) - (t.cost_before ?? 0);
        return `<tr>
          <td class="text-sm">${fmtDate(t.change_date)}</td>
          <td><span class="tag ${transactionTypeClass(t.change_type)}">${t.change_type}</span></td>
          <td>${t.amount ? fmtMoney(t.amount) : '--'}</td>
          <td class="${valueDiff>=0?'tag-profit':'tag-loss'}">${valueDiff>=0?'+':''}${fmtMoney(valueDiff)}<div class="text-muted text-sm">${fmtMoney(t.value_before)} → ${fmtMoney(t.value_after)}</div></td>
          <td>${t.cost_after != null ? `${costDiff>=0?'+':''}${fmtMoney(costDiff)}<div class="text-muted text-sm">${t.cost_before != null ? fmtMoney(t.cost_before) : '--'} → ${fmtMoney(t.cost_after)}</div>` : '--'}</td>
          <td class="text-sm text-muted">${t.note || '--'}</td>
        </tr>`;
      }).join('');
    }
    openModal('asset-detail-modal');
  } catch(e) { showToast(e.message, 'error'); }
}

function openTransactionModalFromDetail() {
  const id = document.getElementById('asset-detail-id').value;
  if (id) openTransactionModal(parseInt(id, 10));
}

async function openTransactionModal(assetId, adviceId = null) {
  let asset = null;
  if (assetId) {
    asset = assets.find(x => x.id === assetId);
    if (!asset) {
      try {
        const detail = await api('GET', `/assets/${assetId}`);
        asset = detail.asset;
      } catch(e) { showToast(e.message, 'error'); return; }
    }
  }

  // populate asset selector
  const selectorGroup = document.getElementById('txn-asset-selector-group');
  const selector = document.getElementById('txn-asset-selector');
  if (assetId) {
    selectorGroup.style.display = 'none';
    document.getElementById('txn-asset-id').value = assetId;
    document.getElementById('transaction-modal-title').textContent = `记录变动：${asset.asset_name}`;
  } else {
    selectorGroup.style.display = 'block';
    document.getElementById('txn-asset-id').value = '';
    document.getElementById('transaction-modal-title').textContent = '从 AI 建议记录投资行动';
    selector.innerHTML = '<option value="">-- 请选择资产 --</option>' +
      assets.map(a => `<option value="${a.id}">${a.asset_name}（${a.asset_type}）</option>`).join('');
    // load assets if empty
    if (assets.length === 0) {
      try {
        assets = await api('GET', '/assets') || [];
        selector.innerHTML = '<option value="">-- 请选择资产 --</option>' +
          assets.map(a => `<option value="${a.id}">${a.asset_name}（${a.asset_type}）</option>`).join('');
      } catch(e) {}
    }
  }

  // populate AI advice dropdown
  populateAdviceDropdown(adviceId);

  currentTransactionAsset = asset;
  if (asset) {
    document.getElementById('txn-value-after').value = asset.current_value ?? '';
    document.getElementById('txn-cost-after').value = asset.cost_basis ?? 0;
    document.getElementById('txn-profit-after').value = asset.current_profit ?? '';
  } else {
    document.getElementById('txn-value-after').value = '';
    document.getElementById('txn-cost-after').value = '';
    document.getElementById('txn-profit-after').value = '';
  }
  document.getElementById('txn-date').value = todayStr();
  document.getElementById('txn-amount').value = '';
  document.getElementById('txn-note').value = '';
  document.getElementById('txn-type').value = '加仓 / 买入';
  updateTransactionDerivedFields();
  openModal('transaction-modal');
}

function populateAdviceDropdown(selectedAdviceId = null) {
  const sel = document.getElementById('txn-advice-id');
  if (!sel) return;
  const list = aiHistory.length > 0 ? aiHistory : (window._lastAIAnalysis ? [window._lastAIAnalysis] : []);
  sel.innerHTML = '<option value="">(无关联)</option>' +
    list.map(a => {
      const label = `${(a.created_at || '').slice(5,10)} ${a.suggested_action || '建议'}${a.summary ? ' - ' + a.summary.slice(0,40) : ''}`;
      return `<option value="${a.id}"${selectedAdviceId && a.id === selectedAdviceId ? ' selected' : ''}>${label}</option>`;
    }).join('');
  currentAdviceId = selectedAdviceId;
}

// refresh asset list for the selector when the dropdown is opened from AI card
document.getElementById('txn-asset-selector')?.addEventListener('change', function() {
  const assetId = parseInt(this.value, 10);
  if (!assetId) {
    currentTransactionAsset = null;
    document.getElementById('txn-value-after').value = '';
    document.getElementById('txn-cost-after').value = '';
    document.getElementById('txn-profit-after').value = '';
    return;
  }
  const asset = assets.find(a => a.id === assetId);
  if (asset) {
    currentTransactionAsset = asset;
    document.getElementById('txn-asset-id').value = assetId;
    document.getElementById('txn-value-after').value = asset.current_value ?? '';
    document.getElementById('txn-cost-after').value = asset.cost_basis ?? 0;
    document.getElementById('txn-profit-after').value = asset.current_profit ?? '';
    updateTransactionDerivedFields();
  }
});

function updateTransactionDerivedFields() {
  const costEl = document.getElementById('txn-cost-after');
  if (!costEl || !currentTransactionAsset) return;
  const type = document.getElementById('txn-type').value;
  const amount = numOrNull(document.getElementById('txn-amount').value) || 0;
  const baseCost = currentTransactionAsset.cost_basis || 0;
  let nextCost = baseCost;
  if (isIncreaseType(type)) nextCost = baseCost + amount;
  else if (isDecreaseType(type)) nextCost = Math.max(0, baseCost - amount);
  costEl.value = nextCost.toFixed(2);
}

async function saveTransaction() {
  let assetId = parseInt(document.getElementById('txn-asset-id').value, 10);
  updateTransactionDerivedFields();
  // resolve asset from selector if in advice mode
  if (!assetId) {
    const selVal = document.getElementById('txn-asset-selector').value;
    if (!selVal) { showToast('请选择资产', 'error'); return; }
    assetId = parseInt(selVal, 10);
    document.getElementById('txn-asset-id').value = assetId;
  }
  const adviceId = parseInt(document.getElementById('txn-advice-id').value) || undefined;
  // pre-fill note from AI advice if note is empty
  let note = document.getElementById('txn-note').value.trim();
  if (!note && adviceId) {
    const sel = document.getElementById('txn-advice-id');
    if (sel && sel.selectedIndex > 0) note = '来源：' + sel.options[sel.selectedIndex].text;
  }
  const data = {
    change_type: document.getElementById('txn-type').value,
    amount: numOrNull(document.getElementById('txn-amount').value),
    value_after: numOrNull(document.getElementById('txn-value-after').value),
    cost_after: numOrNull(document.getElementById('txn-cost-after').value),
    profit_after: numOrNull(document.getElementById('txn-profit-after').value),
    change_date: document.getElementById('txn-date').value || todayStr(),
    note: note,
    related_advice_id: adviceId
  };
  if (!assetId) { showToast('缺少资产档案', 'error'); return; }
  if ((isIncreaseType(data.change_type) || isDecreaseType(data.change_type)) && (data.amount == null || data.amount <= 0)) {
    showToast('请输入有效的变动金额', 'error');
    return;
  }
  if (data.value_after == null || data.value_after < 0) { showToast('请输入有效的当前市值', 'error'); return; }
  try {
    await api('POST', `/assets/${assetId}/transactions`, data);
    showToast('资产变动已记录');
    closeModal('transaction-modal');
    await loadAssets();
    if (currentAssetDetailId === assetId) await openAssetDetail(assetId);
    loadDecisions();
  } catch(e) { showToast(e.message, 'error'); }
}

// ==================== AI ANALYSIS ====================
async function generateAIAnalysis() {
  const btn = document.getElementById('btn-ai-analyze');
  const loading = document.getElementById('ai-loading');
  btn.disabled = true; btn.innerHTML = '生成中...';
  loading.style.display = 'block';
  document.getElementById('ai-analysis-results').innerHTML = '';
  try {
    const result = await api('POST', '/ai/analyze');
    showToast('AI 分析完成');
    renderAIAnalysis(result);
  } catch(e) {
    document.getElementById('ai-analysis-results').innerHTML =
      `<div class="card" style="border-left:4px solid var(--danger);"><p class="text-sm">${e.message}</p></div>`;
    showToast(e.message, 'error');
  }
  btn.disabled = false; btn.innerHTML = '生成最新分析';
  loading.style.display = 'none';
  loadAIHistory();
}

async function generateAgentPortfolioAnalysis() {
  const btn = document.getElementById('btn-agent-ai-analyze');
  const loading = document.getElementById('ai-loading');
  btn.disabled = true; btn.innerHTML = 'Agent 运行中...';
  loading.style.display = 'block';
  document.getElementById('ai-analysis-results').innerHTML = '';
  try {
    const result = await api('POST', '/agent/tasks/portfolio-analysis');
    showToast('Agent 分析完成');
    renderAIAnalysis(result);
    loadAgentRuns();
  } catch(e) {
    document.getElementById('ai-analysis-results').innerHTML =
      `<div class="card" style="border-left:4px solid var(--danger);"><p class="text-sm">${e.message}</p></div>`;
    showToast(e.message, 'error');
  }
  btn.disabled = false; btn.innerHTML = 'Agent 分析';
  loading.style.display = 'none';
  loadAIHistory();
}

function renderAIAnalysis(data) {
  const el = document.getElementById('ai-analysis-results');
  if (!data) { el.innerHTML = '<div class="text-center text-muted">分析结果为空</div>'; return; }
  window._lastAIAnalysis = data;
  const actionTag = data.suggested_action ? `<span class="tag" style="background:#dbeafe;color:#1d4ed8;">${data.suggested_action}</span>` : '';
  const riskLevelTag = data.risk_level ? riskTag(data.risk_level) : '';
  const dateLabel = data.created_at ? (data.created_at).slice(5,10) : fmtDate().slice(5,10);
  const titleLabel = `${dateLabel} ${data.suggested_action || '分析'}`;
  const actionBtn = data.id ? `<button class="btn btn-primary btn-sm mt-2" onclick="openTransactionModal(null, ${data.id})" style="margin-top:10px;">记录投资行动</button>` : '';
  el.innerHTML = `
    <div class="advice-card">
      <div class="advice-header"><span class="icon">📋</span> <strong>AI 资产配置分析</strong> <span style="color:var(--text-muted);font-size:0.82rem;">${titleLabel}</span> ${actionTag} ${riskLevelTag}</div>
      <div class="advice-text">${(data.analysis || data.summary || '已完成分析').replace(/\n/g, '<br>')}</div>
      <div class="advice-meta"><span>${data.created_at ? fmtDate(data.created_at) : fmtDate()}</span></div>
    </div>
    ${data.advice ? `
    <div class="advice-card" style="background:linear-gradient(135deg,#ecfdf5,#d1fae5);border-color:#a7f3d0;">
      <div class="advice-header"><span class="icon">💡</span> <strong>AI 行动建议</strong></div>
      <div class="advice-text">${data.advice.replace(/\n/g, '<br>')}</div>
      ${actionBtn}
    </div>` : ''}
    ${data.risks ? `
    <div class="advice-card" style="background:linear-gradient(135deg,#fef2f2,#fee2e2);border-color:#fecaca;">
      <div class="advice-header"><span class="icon">⚠️</span> <strong>风险提示</strong></div>
      <div class="advice-text">${data.risks.replace(/\n/g, '<br>')}</div>
    </div>` : ''}
    <div class="warning-banner mt-2"><span>⚠️</span> AI 分析仅供参考，不构成任何投资建议。投资有风险，决策需谨慎。</div>`;
}

async function loadAIHistory() {
  try {
    aiHistory = await api('GET', '/ai/history') || [];
    const el = document.getElementById('ai-history');
    if (aiHistory.length === 0) { el.innerHTML = '<div class="text-muted text-sm">暂无历史建议</div>'; return; }
    el.innerHTML = aiHistory.slice(0,10).map(a => `
      <div style="padding:12px 0;border-bottom:1px solid var(--border);">
        <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin-bottom:6px;">
          ${a.suggested_action ? `<span class="tag" style="background:#dbeafe;color:#1d4ed8;">${a.suggested_action}</span>` : ''}
          ${a.risk_level ? riskTag(a.risk_level) : ''}
        </div>
        <div class="text-sm" style="line-height:1.5;">${(a.summary || a.advice || '(无摘要)').slice(0,120)}${(a.summary||'').length>120?'...':''}</div>
        <div class="text-muted text-sm mt-1">${fmtDate(a.created_at)}</div>
      </div>`).join('');
  } catch(e) { /* ignore */ }
}

function renderFollowUpHistory() {
  const el = document.getElementById('followup-history');
  if (!el) return;
  if (followUpMessages.length === 0) {
    el.innerHTML = '暂无追问记录';
    el.className = 'text-sm text-muted mb-2';
    return;
  }
  el.className = 'mb-2';
  el.innerHTML = followUpMessages.map(msg => `
    <div style="padding:8px 0;border-bottom:1px solid var(--border);">
      <div class="text-sm" style="font-weight:600;">${msg.role === 'assistant' ? 'AI' : '你'}</div>
      <div class="text-sm" style="line-height:1.55;">${msg.content.replace(/\n/g, '<br>')}</div>
    </div>`).join('');
}

async function askFollowUp() {
  const input = document.getElementById('followup-question');
  const question = input.value.trim();
  if (!question) { showToast('请输入追问内容', 'error'); return; }
  const latest = window._lastAIAnalysis || (aiHistory && aiHistory[0]) || {};
  followUpMessages.push({ role: 'user', content: question });
  renderFollowUpHistory();
  input.value = '';
  try {
    const result = await api('POST', '/ai/follow-up', {
      question,
      context_type: 'ai-analysis',
      context_summary: latest.summary || latest.analysis || latest.advice || '',
      history: followUpMessages.slice(-8)
    });
    followUpMessages.push({ role: 'assistant', content: result.answer || '暂无回答' });
    renderFollowUpHistory();
  } catch(e) {
    followUpMessages.push({ role: 'assistant', content: e.message });
    renderFollowUpHistory();
    showToast(e.message, 'error');
  }
}

// ==================== MARKET INFO ====================
async function analyzeMarket() {
  const text = document.getElementById('market-input').value.trim();
  if (!text) { showToast('请输入市场信息', 'error'); return; }
  document.getElementById('market-loading').style.display = 'block';
  document.getElementById('market-results').innerHTML = '';
  try {
    const result = await api('POST', '/market/analyze', { content: text });
    showToast('分析完成');
    document.getElementById('market-results').innerHTML = `
      <div class="advice-card">
        <div class="advice-header"><span class="icon">📊</span> <strong>市场信息分析</strong></div>
        <div class="advice-text">${result.analysis.replace(/\n/g, '<br>')}</div>
      </div>
      ${result.risks ? `<div class="advice-card" style="background:#fef2f2;border-color:#fecaca;">
        <div class="advice-header"><span class="icon">⚠️</span> <strong>风险提醒</strong></div>
        <div class="advice-text">${result.risks.replace(/\n/g, '<br>')}</div>
      </div>` : ''}
      <div class="warning-banner"><span>⚠️</span> AI 分析仅供参考，不构成任何投资建议。投资有风险，决策需谨慎。</div>`;
    document.getElementById('market-input').value = '';
    loadMarketHistory();
  } catch(e) {
    document.getElementById('market-results').innerHTML = `<div class="card" style="border-left:4px solid var(--danger);"><p class="text-sm">${e.message}</p></div>`;
    showToast(e.message, 'error');
  }
  document.getElementById('market-loading').style.display = 'none';
}

async function analyzeMarketWithAgent() {
  const text = document.getElementById('market-input').value.trim();
  if (!text) { showToast('请输入市场信息', 'error'); return; }
  document.getElementById('market-loading').style.display = 'block';
  document.getElementById('market-results').innerHTML = '';
  try {
    const result = await api('POST', '/agent/tasks/market-text-analysis', { content: text });
    showToast('Agent 市场分析完成');
    document.getElementById('market-results').innerHTML = `
      <div class="advice-card">
        <div class="advice-header"><span class="icon">🧩</span> <strong>Agent 市场信息分析</strong></div>
        <div class="advice-text">${(result.analysis || '').replace(/\n/g, '<br>')}</div>
      </div>
      ${result.risks ? `<div class="advice-card" style="background:#fef2f2;border-color:#fecaca;">
        <div class="advice-header"><span class="icon">⚠️</span> <strong>风险提醒</strong></div>
        <div class="advice-text">${result.risks.replace(/\n/g, '<br>')}</div>
      </div>` : ''}
      <div class="warning-banner"><span>⚠️</span> AI 分析仅供参考，不构成任何投资建议。投资有风险，决策需谨慎。</div>`;
    document.getElementById('market-input').value = '';
    loadMarketHistory();
    loadAgentRuns();
  } catch(e) {
    document.getElementById('market-results').innerHTML = `<div class="card" style="border-left:4px solid var(--danger);"><p class="text-sm">${e.message}</p></div>`;
    showToast(e.message, 'error');
  }
  document.getElementById('market-loading').style.display = 'none';
}

async function analyzeMarketUrlWithAgent() {
  const url = document.getElementById('market-url-input').value.trim();
  if (!url) { showToast('请输入公开网页链接', 'error'); return; }
  document.getElementById('market-loading').style.display = 'block';
  document.getElementById('market-results').innerHTML = '';
  try {
    const result = await api('POST', '/agent/tasks/market-url-analysis', { url });
    document.getElementById('market-results').innerHTML = `
      <div class="card" style="border-left:4px solid var(--warning);">
        <div class="card-title">链接分析暂不可用</div>
        <p class="text-sm" style="line-height:1.6;">${result.limitations || result.message || '当前无法确认链接内容。'}</p>
        <div class="warning-banner mt-2"><span>🔎</span> 系统没有读取网页正文，也不会在本地抓取页面。请复制正文到上方文本框后使用 Agent 分析。</div>
        <div class="mt-2" style="display:flex;gap:8px;flex-wrap:wrap;">
          <button class="btn btn-primary btn-sm" onclick="copyUrlFallbackToMarketInput()">改用正文分析</button>
          <button class="btn btn-outline btn-sm" onclick="navigate('agent'); openAgentRun(${result.run_id})">查看 Trace</button>
        </div>
      </div>`;
    showToast('链接无法确认，请粘贴正文', 'warning');
    loadAgentRuns();
  } catch(e) {
    document.getElementById('market-results').innerHTML = `<div class="card" style="border-left:4px solid var(--danger);"><p class="text-sm">${e.message}</p></div>`;
    showToast(e.message, 'error');
  }
  document.getElementById('market-loading').style.display = 'none';
}

function copyUrlFallbackToMarketInput() {
  const input = document.getElementById('market-input');
  input.focus();
  showToast('请粘贴网页正文后再分析', 'warning');
}

async function loadMarketHistory() {
  try {
    marketHistory = await api('GET', '/market/history') || [];
    const el = document.getElementById('market-history');
    if (marketHistory.length === 0) { el.innerHTML = '<div class="text-muted text-sm">暂无分析记录</div>'; return; }
    el.innerHTML = marketHistory.slice(0,10).map(m => `
      <div style="padding:10px 0;border-bottom:1px solid var(--border);">
        <div class="text-sm text-muted">${(m.content||'').slice(0,100)}${(m.content||'').length>100?'...':''}</div>
        <div class="text-muted text-sm mt-1">${fmtDate(m.created_at)}</div>
      </div>`).join('');
  } catch(e) { /* ignore */ }
}

// ==================== INVESTMENT ACTIONS ====================
async function loadDecisions() {
  try {
    decisions = await api('GET', '/decisions') || [];
    const el = document.getElementById('actions-list');
    if (!el) return;
    if (decisions.length === 0) {
      el.innerHTML = '<div class="text-muted text-sm">暂无投资行动。资产买入、卖出、加仓、减仓会自动形成行动记录。</div>';
      return;
    }
    el.innerHTML = decisions.map(d => `
      <div style="display:flex;justify-content:space-between;gap:12px;align-items:flex-start;padding:12px 0;border-bottom:1px solid var(--border);">
        <div style="min-width:0;">
          <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
            <span class="tag ${transactionTypeClass(d.decision_type)}">${d.decision_type}</span>
            <strong>${d.asset_name || '--'}</strong>
            <span class="text-sm text-muted">${fmtDate(d.decision_time)}</span>
            <span class="tag" style="background:${d.reviewed ? '#dcfce7' : '#fef3c7'};color:${d.reviewed ? '#166534' : '#92400e'};">${d.reviewed ? '已复盘' : '待复盘'}</span>
          </div>
          <div class="text-sm mt-1">${d.decision_reason || '暂无行动说明'}</div>
          <div class="text-muted text-sm mt-1">
            <span>金额: ${d.amount != null ? fmtMoney(d.amount) : '--'}</span>
            ${d.related_advice_label ? `<span style="margin-left:12px;">来源: ${d.related_advice_label}</span>` : ''}
          </div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end;">
          ${d.reviewed ? '' : `<button class="btn btn-outline btn-sm" onclick="generateReviewDraft(${d.id})">Agent 草稿</button>`}
          ${d.reviewed ? `<button class="btn btn-outline btn-sm" onclick="navigate('review')">查看复盘</button>` : `<button class="btn btn-primary btn-sm" onclick="openReviewModal(${d.id})">复盘</button>`}
        </div>
      </div>`).join('');
  } catch(e) {
    const el = document.getElementById('actions-list');
    if (el) el.innerHTML = `<div class="text-sm" style="color:var(--danger);">${e.message}</div>`;
  }
}

// ==================== REVIEW ====================
async function loadReviews() {
  try {
    const data = await api('GET', '/reviews') || {};
    reviews = data.reviews || [];
    reviews._pending = data.pending || [];
    const pending = data.pending || [];

    // Pending
    const pendingEl = document.getElementById('review-pending');
    if (pending.length === 0) {
      pendingEl.innerHTML = '<div class="text-muted text-sm">暂无待复盘事项 — 你最近的投资行动都已复盘</div>';
    } else {
      pendingEl.innerHTML = pending.map(d => `
        <div style="display:flex;justify-content:space-between;align-items:center;padding:12px 0;border-bottom:1px solid var(--border);">
          <div>
            <span class="tag ${transactionTypeClass(d.decision_type)}">${d.decision_type}</span>
            <strong>${d.asset_name||'--'}</strong>
            ${d.related_advice_label ? `<span class="tag" style="background:#dbeafe;color:#1d4ed8;margin-left:4px;" title="${d.related_advice_label}">🤖 AI 建议</span>` : ''}
            <span class="text-sm text-muted">${fmtDate(d.decision_time)}</span>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end;">
            <button class="btn btn-outline btn-sm" onclick="generateReviewDraft(${d.id})">Agent 草稿</button>
            <button class="btn btn-primary btn-sm" onclick="openReviewModal(${d.id})">复盘</button>
          </div>
        </div>`).join('');
    }

    // History
    const histEl = document.getElementById('review-history');
    if (reviews.length === 0) {
      histEl.innerHTML = '<div class="text-muted text-sm">暂无复盘记录</div>';
    } else {
      histEl.innerHTML = reviews.map(r => `
        <div style="padding:12px 0;border-bottom:1px solid var(--border);">
          <div class="text-sm">${r.conclusion || '--'}</div>
          <div class="text-sm text-muted mt-1">
            <span>后续收益: ${r.result_profit != null ? fmtMoney(r.result_profit) : '--'}</span>
            <span style="margin-left:12px;">盈利判断: ${r.is_profitable || '--'}</span>
            <span style="margin-left:12px;">策略: ${r.strategy_consistency || '--'}</span>
            <span style="margin-left:12px;">情绪化: ${r.emotional_trading || '--'}</span>
          </div>
          <div class="text-muted text-sm mt-1">
            <span>AI 建议: ${r.advice_effectiveness || r.advice_helpful || '--'}</span>
            <span style="margin-left:12px;">${fmtDate(r.created_at)}</span>
          </div>
          <button class="btn btn-outline btn-sm mt-2" onclick="generateMemoryCandidate(${r.id})">生成记忆候选</button>
        </div>`).join('');
    }
  } catch(e) { /* ignore */ }
}

async function generateReviewDraft(decisionId) {
  const el = document.getElementById('review-agent-draft');
  el.innerHTML = '<div class="card mb-3"><div class="loading"></div><p class="text-sm mt-2">Agent 正在生成复盘草稿...</p></div>';
  try {
    const result = await api('POST', '/agent/tasks/review-decision', { decision_id: decisionId });
    el.innerHTML = `
      <div class="card mb-3" style="border-left:4px solid var(--primary);">
        <div class="card-title">Agent 复盘草稿</div>
        <div class="text-sm" style="line-height:1.6;">${(result.draft_conclusion || '').replace(/\n/g, '<br>')}</div>
        <div class="text-muted text-sm mt-2">
          <span>策略: ${result.strategy_consistency || '--'}</span>
          <span style="margin-left:12px;">风险收益: ${result.risk_reward_match || '--'}</span>
          <span style="margin-left:12px;">AI建议: ${result.advice_effectiveness || '--'}</span>
        </div>
        ${result.memory_candidate ? `<div class="warning-banner mt-2"><span>🧠</span> 记忆候选：${result.memory_candidate}</div>` : ''}
        <div class="mt-2" style="display:flex;gap:8px;flex-wrap:wrap;">
          <button class="btn btn-primary btn-sm" onclick="openReviewModal(${decisionId})">打开复盘表单</button>
          <button class="btn btn-outline btn-sm" onclick="navigate('agent'); openAgentRun(${result.run_id})">查看 Trace</button>
        </div>
      </div>`;
    showToast('复盘草稿已生成');
    loadAgentRuns();
  } catch(e) {
    el.innerHTML = `<div class="card mb-3" style="border-left:4px solid var(--danger);"><p class="text-sm">${e.message}</p></div>`;
    showToast(e.message, 'error');
  }
}

function openReviewModal(decisionId) {
  document.getElementById('review-decision-id').value = decisionId;
  document.getElementById('review-conclusion').value = '';
  document.getElementById('review-result-profit').value = '';
  document.getElementById('review-profitable').value = '';
  document.getElementById('review-strategy').value = '';
  document.getElementById('review-emotion').value = '';
  document.getElementById('review-risk-reward').value = '';
  document.getElementById('review-helpful').value = '有效';
  document.getElementById('review-memory').value = 'no';
  // show related AI advice if present
  const refEl = document.getElementById('review-advice-ref');
  const labelEl = document.getElementById('review-advice-label');
  const pending = reviews._pending || [];
  const decision = pending.find(d => d.id === decisionId);
  if (decision && decision.related_advice_label) {
    refEl.style.display = 'block';
    labelEl.textContent = decision.related_advice_label;
  } else {
    refEl.style.display = 'none';
  }
  openModal('review-modal');
}

async function saveReview() {
    const data = {
      decision_id: parseInt(document.getElementById('review-decision-id').value),
      conclusion: document.getElementById('review-conclusion').value.trim(),
      result_profit: numOrNull(document.getElementById('review-result-profit').value),
      is_profitable: document.getElementById('review-profitable').value,
      strategy_consistency: document.getElementById('review-strategy').value,
      emotional_trading: document.getElementById('review-emotion').value,
      risk_reward_match: document.getElementById('review-risk-reward').value,
      advice_effectiveness: document.getElementById('review-helpful').value,
      advice_helpful: document.getElementById('review-helpful').value,
      save_to_memory: document.getElementById('review-memory').value === 'yes'
  };
  if (!data.conclusion) { showToast('请输入复盘结论', 'error'); return; }
  try {
    await api('POST', '/reviews', data);
    showToast('复盘已保存');
    closeModal('review-modal');
    loadReviews();
    loadDecisions();
  } catch(e) { showToast(e.message, 'error'); }
}

// ==================== MEMORY ====================
async function loadMemories() {
  try {
    memories = await api('GET', '/memories') || [];
    const el = document.getElementById('memory-list');
    if (memories.length === 0) {
      el.innerHTML = '<div class="text-muted text-sm">暂无长期记忆。完成复盘时可选择将有价值的经验写入长期记忆。</div>';
      return;
    }
    el.innerHTML = memories.map(m => `
      <div style="display:flex;justify-content:space-between;gap:12px;align-items:flex-start;padding:12px 0;border-bottom:1px solid var(--border);">
        <div>
          <div class="text-sm">${m.content}</div>
          <div class="text-muted text-sm mt-1">${fmtDate(m.created_at)} · 类型: ${m.memory_type||'投资经验'}</div>
        </div>
        <button class="btn btn-danger btn-sm" onclick="deleteMemory(${m.id})">删除</button>
      </div>`).join('');
  } catch(e) { /* ignore */ }
}

async function deleteMemory(id) {
  if (!confirm('确定删除这条长期记忆吗？')) return;
  try {
    await api('DELETE', `/memories/${id}`);
    showToast('长期记忆已删除');
    loadMemories();
  } catch(e) { showToast(e.message, 'error'); }
}

async function generateMemoryCandidate(reviewId=null) {
  const sourceEl = document.getElementById('memory-source-text');
  const sourceText = sourceEl ? sourceEl.value.trim() : '';
  if (!reviewId && !sourceText) { showToast('请输入复盘材料，或从历史复盘生成候选', 'error'); return; }
  const el = getMemoryCandidateHost();
  if (el) el.innerHTML = '<div class="warning-banner mt-2"><span>🧩</span> Agent 正在整理长期记忆候选...</div>';
  try {
    const result = await api('POST', '/agent/tasks/memory-candidate', { review_id: reviewId, source_text: sourceText });
    renderMemoryCandidate(result);
    showToast('候选已生成，等待确认');
    loadAgentRuns();
  } catch(e) { showToast(e.message, 'error'); }
}

function renderMemoryCandidate(result) {
  const el = getMemoryCandidateHost();
  if (!el) return;
  el.innerHTML = `
    <div class="warning-banner mt-2" style="align-items:flex-start;">
      <span>🧠</span>
      <div style="flex:1;">
        <div style="font-weight:600;margin-bottom:4px;">长期记忆候选</div>
        <div class="text-sm">${result.candidate || '--'}</div>
        <div class="mt-2" style="display:flex;gap:8px;flex-wrap:wrap;">
          <button class="btn btn-primary btn-sm" onclick="confirmMemoryCandidate(${result.run_id})">确认写入</button>
          <button class="btn btn-outline btn-sm" onclick="navigate('agent'); openAgentRun(${result.run_id})">查看 Trace</button>
        </div>
      </div>
    </div>`;
}

function getMemoryCandidateHost() {
  const memoryPage = document.getElementById('page-memory');
  if (memoryPage && memoryPage.classList.contains('active')) return document.getElementById('memory-agent-candidate');
  return document.getElementById('review-agent-draft') || document.getElementById('memory-agent-candidate');
}

async function confirmMemoryCandidate(runId) {
  try {
    await api('POST', `/agent/runs/${runId}/confirm`, { action: 'confirm' });
    showToast('长期记忆已写入');
    const sourceEl = document.getElementById('memory-source-text');
    if (sourceEl) sourceEl.value = '';
    const candidateEl = document.getElementById('memory-agent-candidate');
    if (candidateEl) candidateEl.innerHTML = '';
    loadMemories();
    loadAgentRuns();
  } catch(e) { showToast(e.message, 'error'); }
}

// ==================== AGENT TRACE ====================
async function loadAgentRuns() {
  try {
    agentRuns = await api('GET', '/agent/runs') || [];
    const el = document.getElementById('agent-runs');
    if (!el) return;
    if (agentRuns.length === 0) {
      el.innerHTML = '<div class="text-muted text-sm">暂无 Agent 运行记录</div>';
      return;
    }
    el.innerHTML = agentRuns.slice(0,20).map(r => `
      <div style="display:flex;justify-content:space-between;gap:12px;align-items:center;padding:10px 0;border-bottom:1px solid var(--border);">
        <div>
          <div style="font-weight:600;">#${r.id} ${r.task_type} <span class="tag" style="background:${agentStatusBg(r.status)};">${r.status}</span></div>
          <div class="text-muted text-sm">${(r.input_summary || '').slice(0,120)} · ${fmtDate(r.created_at)}</div>
        </div>
        <button class="btn btn-outline btn-sm" onclick="openAgentRun(${r.id})">查看</button>
      </div>`).join('');
  } catch(e) { /* ignore */ }
}

async function openAgentRun(runId) {
  const el = document.getElementById('agent-detail');
  if (!el) return;
  el.innerHTML = '<div class="card"><div class="loading"></div><p class="text-sm mt-2">加载 Agent Trace...</p></div>';
  try {
    const [run, steps, artifacts] = await Promise.all([
      api('GET', `/agent/runs/${runId}`),
      api('GET', `/agent/runs/${runId}/steps`),
      api('GET', `/agent/runs/${runId}/artifacts`)
    ]);
    el.innerHTML = `
      <div class="card">
        <div class="card-title">Run #${run.id} · ${run.task_type}</div>
        <div class="text-muted text-sm mb-2">状态：<span class="tag" style="background:${agentStatusBg(run.status)};">${agentStatusLabel(run.status)}</span> · 创建：${fmtDate(run.created_at)}</div>
        ${renderAgentStatusPanel(run)}
        <div class="card-title" style="font-size:1rem;">步骤</div>
        ${renderAgentSteps(steps)}
        <div class="card-title mt-3" style="font-size:1rem;">产物</div>
        ${renderAgentArtifacts(artifacts)}
      </div>`;
  } catch(e) {
    el.innerHTML = `<div class="card" style="border-left:4px solid var(--danger);"><p class="text-sm">${e.message}</p></div>`;
  }
}

function renderAgentSteps(steps) {
  if (!steps || steps.length === 0) return '<div class="text-muted text-sm">暂无步骤</div>';
  return steps.map(s => `
    <div style="padding:10px 0;border-bottom:1px solid var(--border);">
      <div class="text-sm"><strong>${s.step_order}. ${s.tool_name}</strong> <span class="tag">${s.tool_type}</span> <span class="tag">${s.permission}</span></div>
      <div class="text-muted text-sm mt-1">${s.output_summary || s.error_message || '--'}</div>
    </div>`).join('');
}

function renderAgentStatusPanel(run) {
  const text = run.output_summary || run.error_message || run.input_summary || '--';
  if (run.status === 'failed') {
    return `
      <div class="warning-banner mb-3" style="align-items:flex-start;">
        <span class="status-dot yellow"></span>
        <div>
          <div style="font-weight:600;">运行未完成</div>
          <div class="text-sm">${text}</div>
          ${agentNextAction(run)}
        </div>
      </div>`;
  }
  if (run.status === 'waiting_user') {
    return `
      <div class="warning-banner mb-3" style="align-items:flex-start;">
        <span class="status-dot yellow"></span>
        <div>
          <div style="font-weight:600;">等待用户确认</div>
          <div class="text-sm">${text}</div>
          ${agentNextAction(run)}
        </div>
      </div>`;
  }
  return `<div class="text-sm mb-3">${text}</div>${agentNextAction(run)}`;
}

function agentNextAction(run) {
  if (run.task_type === 'market_url_analysis') {
    return `<div class="mt-2"><button class="btn btn-outline btn-sm" onclick="navigate('market')">粘贴正文分析</button></div>`;
  }
  if (run.task_type === 'memory_candidate' && run.status === 'waiting_user') {
    return `<div class="mt-2"><button class="btn btn-primary btn-sm" onclick="confirmMemoryCandidate(${run.id})">确认写入记忆</button></div>`;
  }
  if (run.task_type === 'review_decision') {
    return `<div class="mt-2"><button class="btn btn-outline btn-sm" onclick="navigate('review')">回到复盘</button></div>`;
  }
  return '';
}

function renderAgentArtifacts(artifacts) {
  if (!artifacts || artifacts.length === 0) return '<div class="text-muted text-sm">暂无产物</div>';
  return artifacts.map(a => `
    <div style="padding:10px 0;border-bottom:1px solid var(--border);">
      <div class="text-sm"><strong>${a.artifact_type}</strong> ${a.related_entity_type ? `<span class="tag">${a.related_entity_type}#${a.related_entity_id || '--'}</span>` : ''}</div>
      <div class="text-muted text-sm mt-1">${a.content_summary || '--'}</div>
    </div>`).join('');
}

function agentStatusBg(status) {
  if (status === 'succeeded') return '#dcfce7';
  if (status === 'waiting_user') return '#fef3c7';
  if (status === 'failed') return '#fee2e2';
  return '#e0f2fe';
}

function agentStatusLabel(status) {
  const labels = { succeeded:'已完成', waiting_user:'待确认', failed:'失败/降级', running:'运行中', queued:'排队中' };
  return labels[status] || status;
}

// ==================== SETTINGS ====================
async function loadSettings() {
  try {
    const s = await api('GET', '/settings') || {};
    document.getElementById('set-risk').value = s.risk_preference || '稳健';
    document.getElementById('set-goal').value = s.investment_goal || '稳健增长';
    document.getElementById('set-term').value = s.investment_horizon || '中期 (1-3年)';
    document.getElementById('set-exp').value = s.experience_level || '有一定经验';
    document.getElementById('set-full-position-limit').value = s.full_position_limit ?? '';
    const risk = s.risk_settings || {};
    document.getElementById('risk-high-education').checked = risk.high_risk_education !== false;
    document.getElementById('risk-detailed').checked = risk.detailed_risk_explanation !== false;
    document.getElementById('risk-concentration').checked = risk.concentration_alert !== false;
    document.getElementById('risk-market').checked = risk.market_risk_alert !== false;
    aiConfigs = s.ai_configs || [];
    renderAIConfigOptions(s.active_ai_config_id);
    if (!s.onboarding_completed && !onboardingShown) {
      onboardingShown = true;
      fillOnboardingFromSettings(s);
      setTimeout(() => openModal('onboarding-modal'), 300);
    }
  } catch(e) { /* use defaults */ }
}

function fillOnboardingFromSettings(s) {
  document.getElementById('onboard-risk').value = s.risk_preference || '稳健';
  document.getElementById('onboard-goal').value = s.investment_goal || '稳健增长';
  document.getElementById('onboard-term').value = s.investment_horizon || '中期 (1-3年)';
  document.getElementById('onboard-exp').value = s.experience_level || '有一定经验';
  document.getElementById('onboard-full-position-limit').value = s.full_position_limit ?? '';
}

async function finishOnboarding(nextAction) {
  try {
    const fullPositionLimit = numOrNull(document.getElementById('onboard-full-position-limit').value);
    if (fullPositionLimit != null && fullPositionLimit < 0) { showToast('既定满仓上限不能为负数', 'error'); return; }
    await api('PUT', '/user/profile', {
      risk_preference: document.getElementById('onboard-risk').value,
      investment_goal: document.getElementById('onboard-goal').value,
      investment_horizon: document.getElementById('onboard-term').value,
      experience_level: document.getElementById('onboard-exp').value,
      full_position_limit: fullPositionLimit
    });
    await api('PUT', '/settings/onboarding', { completed: true });
    closeModal('onboarding-modal');
    showToast('新手引导已完成');
    await loadSettings();
    if (nextAction === 'asset') {
      navigate('assets');
      setTimeout(() => openAssetModal(), 100);
    } else if (nextAction === 'analysis') {
      navigate('ai-analysis');
    }
  } catch(e) { showToast(e.message, 'error'); }
}

async function openOnboardingAgain() {
  try {
    const s = await api('GET', '/settings');
    fillOnboardingFromSettings(s || {});
    openModal('onboarding-modal');
  } catch(e) { showToast(e.message, 'error'); }
}

function providerDefaults(provider) {
  const defaults = {
    deepseek: { name:'DeepSeek 默认', model:'deepseek-v4-pro', base_url:'https://api.deepseek.com' },
    openai: { name:'OpenAI', model:'gpt-4o-mini', base_url:'https://api.openai.com/v1' },
    custom: { name:'自定义 API', model:'deepseek-v4-pro', base_url:'https://api.deepseek.com' },
    claude: { name:'Claude', model:'claude-3-5-sonnet-latest', base_url:'https://api.anthropic.com/v1' }
  };
  return defaults[provider] || defaults.deepseek;
}

function renderAIConfigOptions(activeId) {
  const select = document.getElementById('set-active-api');
  if (!select) return;
  if (aiConfigs.length === 0) {
    aiConfigs = [{ id:'', name:'DeepSeek 默认', provider:'deepseek', api_key:'', model:'deepseek-v4-pro', base_url:'https://api.deepseek.com', reasoning_effort:'high' }];
  }
  select.innerHTML = aiConfigs.map(c =>
    `<option value="${c.id}" ${c.id === activeId ? 'selected' : ''}>${c.name} · ${c.provider}</option>`
  ).join('');
  fillAIConfigForm(aiConfigs.find(c => c.id === activeId) || aiConfigs[0]);
}

function fillAIConfigForm(config) {
  if (!config) return;
  document.getElementById('set-ai-config-id').value = config.id || '';
  document.getElementById('set-api-name').value = config.name || '';
  document.getElementById('set-provider').value = config.provider || 'deepseek';
  const keyInput = document.getElementById('set-apikey');
  keyInput.value = '';
  keyInput.placeholder = config.api_key_set ? '已保存 API Key；留空则不修改' : 'sk-...';
  document.getElementById('set-model').value = config.model || providerDefaults(config.provider || 'deepseek').model;
  document.getElementById('set-reasoning-effort').value = config.reasoning_effort || 'high';
  document.getElementById('set-baseurl').value = config.base_url || providerDefaults(config.provider || 'deepseek').base_url;
}

async function selectAIConfig(id) {
  const config = aiConfigs.find(c => c.id === id);
  if (!config) return;
  fillAIConfigForm(config);
  try {
    await api('POST', `/settings/ai/providers/${id}/activate`);
    showToast('AI API 已启用');
  } catch(e) { showToast(e.message, 'error'); }
}

function newAIConfigForm() {
  const defaults = providerDefaults('deepseek');
  fillAIConfigForm({
    id: '',
    name: defaults.name,
    provider: 'deepseek',
    api_key: '',
    model: defaults.model,
    base_url: defaults.base_url,
    reasoning_effort: 'high'
  });
}

async function activateSelectedAIConfig() {
  const id = document.getElementById('set-ai-config-id').value;
  if (!id) { showToast('请先保存新增 API 配置', 'warning'); return; }
  try {
    await api('POST', `/settings/ai/providers/${id}/activate`);
    showToast('AI API 已启用');
    await loadSettings();
  } catch(e) { showToast(e.message, 'error'); }
}

async function saveProfile() {
  try {
    const fullPositionLimit = numOrNull(document.getElementById('set-full-position-limit').value);
    if (fullPositionLimit != null && fullPositionLimit < 0) { showToast('既定满仓上限不能为负数', 'error'); return; }
    await api('PUT', '/user/profile', {
      risk_preference: document.getElementById('set-risk').value,
      investment_goal: document.getElementById('set-goal').value,
      investment_horizon: document.getElementById('set-term').value,
      experience_level: document.getElementById('set-exp').value,
      full_position_limit: fullPositionLimit
    });
    const el = document.getElementById('profile-saved');
    el.style.display = 'inline'; setTimeout(() => el.style.display = 'none', 2000);
    showToast('用户画像已保存');
  } catch(e) { showToast(e.message, 'error'); }
}

async function saveRiskSettings() {
  try {
    await api('PUT', '/settings/risk', {
      high_risk_education: document.getElementById('risk-high-education').checked,
      detailed_risk_explanation: document.getElementById('risk-detailed').checked,
      concentration_alert: document.getElementById('risk-concentration').checked,
      market_risk_alert: document.getElementById('risk-market').checked
    });
    showToast('风险提醒设置已保存');
  } catch(e) { showToast(e.message, 'error'); }
}

async function exportData() {
  try {
    const data = await api('GET', '/data/export');
    const text = JSON.stringify(data, null, 2);
    const blob = new Blob([text], { type: 'application/json;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `local-ai-investment-agent-backup-${new Date().toISOString().slice(0,10)}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast('数据已导出，API Key 已默认排除');
  } catch(e) { showToast(e.message, 'error'); }
}

async function saveAIConfig() {
  try {
    const id = document.getElementById('set-ai-config-id').value;
    const payload = {
      name: document.getElementById('set-api-name').value.trim(),
      provider: document.getElementById('set-provider').value,
      model: document.getElementById('set-model').value,
      base_url: document.getElementById('set-baseurl').value,
      reasoning_effort: document.getElementById('set-reasoning-effort').value
    };
    const apiKey = document.getElementById('set-apikey').value.trim();
    if (apiKey || !id) payload.api_key = apiKey;
    if (!payload.name) { showToast('请填写 API 名称', 'error'); return; }
    const result = id
      ? await api('PUT', `/settings/ai/providers/${id}`, payload)
      : await api('POST', '/settings/ai/providers', payload);
    await api('POST', `/settings/ai/providers/${result.config.id}/activate`);
    const el = document.getElementById('ai-config-saved');
    el.style.display = 'inline'; setTimeout(() => el.style.display = 'none', 2000);
    showToast('AI 配置已保存');
    await loadSettings();
  } catch(e) { showToast(e.message, 'error'); }
}

async function deleteSelectedAIConfig() {
  const id = document.getElementById('set-ai-config-id').value;
  if (!id) { showToast('新增配置尚未保存', 'warning'); return; }
  if (!confirm('确定删除当前 AI API 配置吗？')) return;
  try {
    await api('DELETE', `/settings/ai/providers/${id}`);
    showToast('AI API 配置已删除');
    await loadSettings();
  } catch(e) { showToast(e.message, 'error'); }
}

async function testAIConnection() {
  const el = document.getElementById('ai-test-result');
  el.innerHTML = '<span class="loading"></span> 测试中...';
  try {
    const payload = {
      provider: document.getElementById('set-provider').value,
      model: document.getElementById('set-model').value,
      base_url: document.getElementById('set-baseurl').value,
      reasoning_effort: document.getElementById('set-reasoning-effort').value
    };
    const apiKey = document.getElementById('set-apikey').value.trim();
    if (apiKey) payload.api_key = apiKey;
    const result = await api('POST', '/ai/test', payload);
    el.innerHTML = `<span style="color:var(--success);">✓ 连接成功: ${result.message||''}</span>`;
  } catch(e) {
    el.innerHTML = `<span style="color:var(--danger);">✗ 连接失败: ${e.message}</span>`;
  }
}

// ===== Init =====
document.addEventListener('DOMContentLoaded', () => {
  setAssetView(assetViewMode);
  document.getElementById('txn-type')?.addEventListener('change', updateTransactionDerivedFields);
  document.getElementById('txn-amount')?.addEventListener('input', updateTransactionDerivedFields);
  document.getElementById('set-provider')?.addEventListener('change', (e) => {
    if (document.getElementById('set-ai-config-id')?.value) return;
    const defaults = providerDefaults(e.target.value);
    document.getElementById('set-api-name').value = defaults.name;
    document.getElementById('set-model').value = defaults.model;
    document.getElementById('set-baseurl').value = defaults.base_url;
  });
  loadDashboard();
  loadSettings();
});
