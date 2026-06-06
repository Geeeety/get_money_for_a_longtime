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
