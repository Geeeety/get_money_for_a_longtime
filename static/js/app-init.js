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
