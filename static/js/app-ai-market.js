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
