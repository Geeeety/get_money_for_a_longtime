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
