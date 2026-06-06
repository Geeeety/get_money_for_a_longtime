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
