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
