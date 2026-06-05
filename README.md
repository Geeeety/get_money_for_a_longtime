# 本地 AI 投资管家

> 本地优先的个人投资与财务中枢，整合资产、市场信息、AI 建议、投资行动、复盘和长期记忆，帮助普通投资者看清资产结构、控制风险、形成长期投资纪律。

---

## 项目状态

当前状态：**MVP Demo + Agent v1 可运行**。

已经完成并验收的能力：

- 资产档案与资产变动记录
- 首页资产全景、收益、风险等级和资产配置
- AI 组合分析、市场文本分析和追问
- AI 建议保存、资产快照、投资行动 trace
- 复盘与长期记忆写入
- Agent v1 编排、工具调用 trace、artifact、checkpoint
- Agent Trace 前端页面
- 数据导出与 API Key 脱敏

当前 Agent v1 是一个**可审计的本地投资工作流 Agent**，不是完全自主交易系统。它不会自动下单、自动调仓或自动执行投资动作。

---

## 产品定位

本项目面向有基金、股票、黄金、债券等基础投资经验的普通个人投资者。

它不直接执行交易，也不代替用户做最终投资决策，而是充当：

- 资产配置助手
- 投资纪律教练
- 市场信息解释器
- 决策复盘助手
- 长期投资画像维护者

核心目标不是短期收益最大化，而是在风险约束下帮助用户减少错误决策、保持投资纪律。

---

## 核心闭环

```text
录入资产
  ↓
生成资产全景
  ↓
AI / Agent 分析风险与配置
  ↓
给出下一步建议与不行动理由
  ↓
用户记录资产变动 / 投资行动
  ↓
后续复盘
  ↓
用户确认长期记忆
  ↓
影响下一次分析
```

---

## 支持的资产类别

| 类别 | 当前状态 |
|---|---:|
| 股票 | 已支持 |
| 基金、ETF、指数基金等 | 已支持 |
| 贵金属 | 已支持 |
| 债券 / 债权类产品 | 已支持 |
| 现金 | 已支持 |
| 期货、杠杆产品、外汇、加密资产等 | 后置 |

---

## 技术架构

| 层次 | 当前实现 |
|---|---|
| 前端 | 本地 Web SPA，`index.html` + `/static/css/app.css` + `/static/js/app.js` |
| 后端 | Python / FastAPI |
| 数据库 | SQLite，本地优先 |
| AI 能力 | OpenAI-compatible 外部模型 API，可在设置页配置 |
| Agent 编排 | LangGraph StateGraph + Tool Registry + Policy + Trace |
| 部署 | 本地 localhost |

```text
浏览器
  ↓
FastAPI 本地服务
  ↓
SQLite 本地数据库
  ↓
AI Gateway / Agent Tool Registry
  ↓
外部 LLM API（可选，未配置时安全降级）
```

---

## 目录结构

```text
GM_LT/
├── index.html                  # 前端 HTML 入口
├── static/
│   ├── css/app.css             # 前端样式
│   └── js/app.js               # 前端交互、页面切换和 API 调用
├── app/
│   ├── application.py          # FastAPI 应用与静态资源挂载
│   ├── models.py               # SQLAlchemy 数据模型
│   ├── schemas.py              # Pydantic 请求/响应模型
│   ├── routers/                # API 路由
│   └── services/               # 业务服务、AI、Agent、快照等
├── scripts/
│   ├── e2e_smoke.py            # MVP 接口级端到端验收
│   └── agent_e2e_smoke.py      # Agent v1 接口级端到端验收
├── tests/
│   └── test_agent_unit.py      # Agent 单元测试
├── data/app.db                 # 默认本地 SQLite 数据库
├── 设计文档/                   # 整理后的产品和技术设计文档
├── README.md
├── MVP验收报告.md
├── Agent验收报告.md
├── UI验收记录.md
├── 安全检查清单.md
└── Demo脚本.md
```

说明：`index.html.before_frontend_refactor.bak` 是前端拆分前的备份文件，不参与项目运行。

---

## 页面结构

```text
App
├── 首页              # 当前组合状态、总资产、收益、风险、AI 今日建议
├── 资产档案          # 资产档案列表、新增/编辑资产、资产变动记录
├── AI 分析           # 普通 AI 分析、Agent 组合分析、追问 AI
├── 市场信息          # 手动文本市场分析、URL 降级提示
├── 复盘              # 待复盘事项、复盘草稿、历史复盘
├── 长期记忆          # 记忆候选生成、确认写入、记忆列表
├── 投资 Trace        # 投资行动列表与来源追溯
├── Agent Trace       # Agent run、step、artifact、checkpoint 展示
└── 设置              # 用户画像、AI API、风险提醒、数据导出
```

---

## Agent v1 能力

当前已落地 4 个 Agent 工作流：

| Agent | 接口 | 当前状态 |
|---|---|---:|
| PortfolioAnalysisAgent | `POST /api/agent/tasks/portfolio-analysis` | 可用 |
| MarketInterpreterAgent | `POST /api/agent/tasks/market-text-analysis` | 可用 |
| DecisionReviewAgent | `POST /api/agent/tasks/review-decision` | 可用 |
| MemoryCuratorAgent | `POST /api/agent/tasks/memory-candidate` + confirm | 可用 |

Agent v1 支持：

- 创建 `AgentRun`
- 记录 `AgentStep`
- 保存 `AgentArtifact`
- 持久化 `AgentCheckpoint`
- 通过 Tool Registry 调用受控工具
- 通过 AI Gateway 调用模型能力
- 通过 Policy 注入风险提示、免责声明、不行动理由
- 长期记忆写入前要求用户确认

重要边界：

- Agent 不直接调用外部 LLM API，只能通过 AI Gateway。
- Agent 不直接读写数据库表，只能通过受控工具或服务层。
- URL/search 当前是降级能力：未启用 search tool 时不会抓取网页，也不会声称已读取链接内容。
- 未配置 AI API Key 时，AI / Agent 分析会返回安全降级提示或本地模拟分析。

---

## 快速开始

```bash
cd /Users/jaffery/Desktop/GM_LT
conda activate money
pip install -r requirments.txt
python main.py
```

启动后打开终端显示的地址，默认是：

```text
http://127.0.0.1:8000
```

如端口占用，程序会自动切换到可用端口。

也可以手动指定端口或临时数据库：

```bash
PORT=8010 python main.py
LOCAL_AI_DB_FILE=/private/tmp/gm_lt_demo.db python main.py
```

---

## AI API 配置

AI API 在设置页配置。当前支持 OpenAI-compatible Provider，包括 DeepSeek、OpenAI 兼容接口和自定义 base URL。

默认配置项包括：

- Provider
- API Key
- 模型名称
- API 基础地址
- reasoning effort

安全行为：

- 设置接口不会明文回传已保存的 API Key。
- 数据导出默认排除 API Key。
- 无 API Key 或调用失败时，系统会安全降级，不会阻断资产管理、复盘和本地 trace。

---

## 验收与测试

MVP 端到端验收：

```bash
conda run -n money python scripts/e2e_smoke.py
```

Agent v1 端到端验收：

```bash
conda run -n money python scripts/agent_e2e_smoke.py
```

Agent 单元测试：

```bash
conda run -n money pytest tests/test_agent_unit.py
```

这些脚本使用临时 SQLite 数据库，不会修改默认的 `data/app.db`。

最近已验证结果：

```text
tests/test_agent_unit.py .... passed
scripts/e2e_smoke.py passed
scripts/agent_e2e_smoke.py passed
```

---

## 默认数据文件

默认 SQLite 数据库：

```text
/Users/jaffery/Desktop/GM_LT/data/app.db
```

临时验收建议使用：

```bash
LOCAL_AI_DB_FILE=/private/tmp/gm_lt_test.db python main.py
```

这样可以避免污染正式演示数据。

---

## 已知限制

- 当前不是自动交易系统，不连接券商，不执行下单。
- URL 市场分析当前只做安全降级；真实 search tool / 来源引用仍是后续能力。
- API Key 当前保存在本地 SQLite settings 中，已避免接口明文回传和导出泄露，后续应做本地加密存储。
- Agent checkpoint 当前是裁剪后的状态摘要，不是完整 LangGraph SQLite 可恢复执行。
- 当前长期记忆是文本记忆，尚未实现语义检索、向量索引、记忆权重、冲突处理和过期治理。
- 当前 Agent 是可审计工作流 Agent，还不是长期完全自主学习型 Agent。

---

## 重要文档

| 文档 | 内容 |
|---|---|
| [项目规划.md](./项目规划.md) | 项目阶段、MVP 与 Agent 排期 |
| [MVP验收报告.md](./MVP验收报告.md) | MVP 核心闭环验收结果 |
| [Agent验收报告.md](./Agent验收报告.md) | Agent v1 验收结果 |
| [UI验收记录.md](./UI验收记录.md) | 浏览器 UI 验收记录 |
| [安全检查清单.md](./安全检查清单.md) | 本地数据、API Key、外部调用安全检查 |
| [Demo脚本.md](./Demo脚本.md) | Demo 演示流程 |

---

## 设计文档

整理后的设计文档位于 [`设计文档/`](./设计文档/)：

| 文档 | 内容 |
|---|---|
| [00_个人财务管家.md](./设计文档/00_个人财务管家.md) | 设计文档索引 |
| [01_产品总说明与定义文档.md](./设计文档/01_产品总说明与定义文档.md) | 产品定位、核心问题、价值主张 |
| [02_用户画像与使用场景.md](./设计文档/02_用户画像与使用场景.md) | 用户分层、典型场景 |
| [03_MVP范围与优先级.md](./设计文档/03_MVP范围与优先级.md) | P0 / P1 / P2 功能范围 |
| [04_核心用户流程.md](./设计文档/04_核心用户流程.md) | 核心使用流程 |
| [05_资产与投资数据模型.md](./设计文档/05_资产与投资数据模型.md) | 核心实体模型 |
| [06_AIAgent能力定义.md](./设计文档/06_AIAgent能力定义.md) | Agent 角色、输入输出、能力边界 |
| [07_Agent技术架构与工具编排.md](./设计文档/07_Agent技术架构与工具编排.md) | Agent 分层、工具、AI Gateway、search 边界 |
| [08_投资Trace与复盘系统.md](./设计文档/08_投资Trace与复盘系统.md) | Trace、复盘和建议质量评估 |
| [09_风险控制与合规边界.md](./设计文档/09_风险控制与合规边界.md) | 风控原则、免责声明体系 |
| [10_市场信息分析.md](./设计文档/10_市场信息分析.md) | 市场信息来源、影响映射和 URL 边界 |
| [11_界面与交互.md](./设计文档/11_界面与交互.md) | 页面结构和交互设计 |
| [12_本地部署与数据安全.md](./设计文档/12_本地部署与数据安全.md) | 本地部署、数据存储、API 管理 |
| [13_成功标准与验收.md](./设计文档/13_成功标准与验收.md) | 验收清单和失败标准 |
| [14_设计更新记录.md](./设计文档/14_设计更新记录.md) | 最新设计变更摘要 |
| [15_Agent 实现排期与技术方案.md](./设计文档/15_Agent%20实现排期与技术方案.md) | Agent v1 实现计划和技术方案 |
| [16_长期自主学习型 Agent 设计方案.md](./设计文档/16_长期自主学习型%20Agent%20设计方案.md) | Agent v2 / v3 差距、路线和长期方案 |

---

## 核心原则

### 风险约束优先

> 在风险约束下实现长期资产增长。

AI 建议的默认目标不是短期收益最大化，而是帮助普通投资者控制风险、减少错误决策、保持投资纪律。

### 数据本地优先

用户资产数据、投资 trace、AI 建议记录、投资行动、复盘和长期记忆默认保存在本地。外部 AI API 只接收完成分析所必需的最小上下文。

### AI 不替您决策

AI 和 Agent 提供分析、建议、提醒和复盘辅助，但所有投资决策由用户自行做出。

### 所有建议必须有风险提示

所有投资分析输出均应包含：

> AI 分析仅供参考，不构成任何投资建议。投资有风险，决策需谨慎。

---

## 许可

个人本地使用。

---

*看得清资产，控得住风险，守得住纪律。*
