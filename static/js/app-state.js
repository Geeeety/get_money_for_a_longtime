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
