# Agent 技术架构与工具编排

## 1. 文档目的

本文档用于定义本项目中 Agent 的技术架构、职责边界、工具调用方式、状态管理、合规控制和后续实现路径。

当前项目已经具备：

1. 本地 FastAPI 后端；
2. SQLite 本地数据库；
3. 资产、决策、复盘、记忆等核心数据结构；
4. AI 分析接口和外部 LLM Provider 配置；
5. 市场信息分析和 search tool 获取公开网页信息的设计边界。

但在构建 Agent 能力时，需要明确一个关键原则：

> Agent 本身不应直接调用 LLM API。Agent 应作为本地任务编排层，所有模型调用、联网检索、数据读写和风险控制都必须通过受控服务层完成。

也就是说，Agent 不是一个直接拿 API Key 请求外部模型的脚本，而是一个本地、可审计、可追溯、可限制能力边界的投资辅助编排系统。

---

## 2. 核心结论

Agent 技术实现应采用以下分层：

```text
前端页面 / 用户操作
  ↓
LangGraph StateGraph / Subgraph（任务编排、状态机、checkpoint）
  ↓
Agent Nodes / Tool Nodes / Reflection / Human-in-the-loop
  ↓
Tool Registry（受控工具注册表与权限边界）
  ↓
Domain Services（资产、市场、决策、复盘、记忆等服务）
  ↓
AI Gateway（统一模型与 search tool 适配层）
  ↓
外部 LLM API / Search Tool / 本地规则引擎
```

其中：

1. LangGraph 负责执行图、条件分支、checkpoint 和 human-in-the-loop 恢复；
2. Agent 节点不直接访问外部 LLM API；
3. Agent 节点不直接读写数据库表；
4. Agent 节点只能调用 Tool Registry 中注册的受控工具；
5. 外部模型、search tool、联网检索统一由 AI Gateway 管理；
6. 所有关键输入、输出、工具调用和风险提示必须可追溯。

---

## 3. 为什么 Agent 不能直接调用 LLM API

Agent 如果直接调用 LLM API，会带来以下问题：

1. **API Key 暴露风险**：Agent 任务中可能混入日志、调试输出或用户可见上下文；
2. **权限不可控**：Agent 可能绕过产品定义，直接请求模型生成不合规建议；
3. **数据最小化失败**：Agent 可能把完整资产、复盘、记忆全部发给外部模型；
4. **难以审计**：无法统一记录调用时间、模型、输入摘要、输出摘要和失败原因；
5. **Provider 差异失控**：不同模型是否支持 search tool、结构化输出、推理强度并不一致；
6. **合规边界模糊**：市场网页信息获取、投资建议免责声明、高风险提示无法集中约束；
7. **测试困难**：Agent 行为难以用本地 mock 或规则引擎替代验证。

因此，Agent 只能发起“意图”和“工具调用请求”，不能直接构造外部 LLM API 请求。

---

## 4. Agent 在产品中的职责

## 4.1 Agent 应做什么

Agent 负责把用户目标拆成可执行步骤，并在受控工具范围内完成任务。

典型职责：

1. 理解用户当前任务，例如分析资产、分析市场链接、记录决策、生成复盘；
2. 判断需要哪些上下文，例如用户画像、资产概况、历史建议、决策记录；
3. 调用受控工具读取本地数据；
4. 调用 AI Gateway 获取模型分析或 search tool 检索结果；
5. 检查输出是否包含风险提示、免责声明、不行动理由；
6. 将结果保存为 AI 建议、市场分析、决策关联或复盘记录；
7. 生成下一步可选动作，例如记录决策、加入复盘、写入记忆候选。

---

## 4.2 Agent 不应做什么

Agent 不应：

1. 直接调用外部 LLM API；
2. 直接调用 search API 或网页抓取接口；
3. 直接读写 SQLite 表；
4. 绕过风险与免责声明后处理；
5. 自动执行交易、下单、转账或调仓；
6. 静默写入长期记忆；
7. 在未经用户确认时删除敏感数据；
8. 将完整资产明细、完整复盘、完整长期记忆无差别发送给外部模型；
9. 把网页 URL 视为已经完整读取的正文；
10. 在数据不足时生成强确定性建议。

---

## 5. 技术分层设计

## 5.1 LangGraph 编排层

LangGraph 是 Agent 的核心编排层。项目不从零实现通用 Agent 框架，而是基于 LangGraph 构建投资领域的受控 Agent 图。

职责：

1. 接收用户任务；
2. 识别任务类型；
3. 选择 StateGraph / Subgraph；
4. 执行节点和条件边；
5. 聚合结果；
6. 维护任务状态和 checkpoint；
7. 输出结构化结果；
8. 记录任务 trace。

建议实现为独立服务模块：

```text
app/services/agent/
  graphs.py
  nodes.py
  runtime.py
  workflows.py
  state.py
  tool_registry.py
  tools.py
  context.py
  policies.py
  artifacts.py
  gateway.py
  checkpoints.py
```

编排范式采用：

```text
外层确定性 StateGraph
  + 局部 Plan-and-Solve
  + 受控 ReAct 工具读取
  + Reflection / Policy 输出自检
  + Human-in-the-loop 敏感写入确认
```

LangGraph 节点不应依赖具体模型 Provider。它只知道存在受控的 `ai_gateway` 工具，可以请求“生成资产分析”“分析市场信息”“使用 search tool 获取公开来源摘要”等高层能力。

ReAct 不作为全局自主 Agent 使用，只能在局部节点中调用白名单工具。Plan-and-Solve 只能生成受控步骤，不能生成任意 Prompt 执行。Reflection 只能修正或拒绝输出，不能绕过 Policy。

---

## 5.2 Tool Registry

Tool Registry 是 Agent 可用能力的白名单。

Agent 只能调用已注册工具，不能动态执行任意代码。

工具分类：

|工具类型|示例|说明|
|---|---|---|
|读取工具|读取用户画像、读取资产概况、读取历史建议|只读本地数据|
|写入工具|保存 AI 建议、保存市场分析、保存复盘|通过服务层写入|
|分析工具|计算资产概况、计算风险等级、检查数据完整性|本地规则和统计|
|AI 工具|生成组合分析、生成市场分析、生成复盘总结|通过 AI Gateway|
|Search 工具|根据用户 URL 获取公开来源摘要|通过 AI Gateway 的 search tool|
|合规工具|注入免责声明、检查高风险输出、检查禁止词|输出后处理|

工具注册表示例：

```text
tool_name: get_asset_context
type: read
permission: local_read
input_schema: { user_id }
output_schema: { total_value, allocation, assets_summary }
```

---

## 5.3 Domain Services

Domain Services 是当前后端已有服务的延伸。

建议包含：

```text
AssetService
DecisionService
ReviewService
MemoryService
MarketService
RiskService
TraceService
SettingsService
```

Agent 通过工具调用这些服务，而不是直接操作 ORM。

原因：

1. 避免绕过业务校验；
2. 保持资产快照、建议记录、复盘记录的一致性；
3. 便于审计工具调用；
4. 后续可将服务复用于普通 API 和 Agent API。

---

## 5.4 AI Gateway

AI Gateway 是所有外部 AI 能力的唯一出口。

职责：

1. 管理 Provider 配置；
2. 管理 API Key；
3. 管理模型名称、base_url、reasoning_effort；
4. 区分普通模型调用和 search tool 调用；
5. 做最小必要上下文裁剪；
6. 注入系统级合规 Prompt；
7. 记录调用日志；
8. 统一处理超时、失败、降级；
9. 对输出做结构化解析和风险后处理。

AI Gateway 建议提供以下接口：

```text
generate_asset_analysis(context)
generate_market_analysis(context)
generate_review_summary(context)
search_public_market_source(url_or_query)
generate_memory_candidate(context)
```

Agent 只能调用这些高层接口，不能直接传入任意 Prompt 调用模型。

---

## 6. Search Tool 设计

## 6.1 设计原则

网站链接市场分析只能通过 search tool 或合规搜索工具获取公开信息。

Agent 不直接：

1. 请求 URL；
2. 解析 HTML；
3. 绕过访问限制；
4. 批量抓取站点；
5. 保存完整网页正文。

---

## 6.2 Search Tool 工作流

```text
用户输入 URL
  ↓
Agent 判断任务为 market_url_analysis
  ↓
调用 validate_market_url 工具
  ↓
调用 ai_gateway.search_public_market_source
  ↓
获取来源标题、URL、摘要、引用和检索时间
  ↓
调用 generate_market_analysis
  ↓
输出对用户持仓的影响、风险、机会、不行动理由
  ↓
保存 MarketInfo / MarketAnalysis
```

---

## 6.3 Search Tool 输出要求

search tool 返回结果应尽量结构化：

```json
{
  "query_url": "",
  "sources": [
    {
      "title": "",
      "url": "",
      "publisher": "",
      "snippet": "",
      "published_at": "",
      "retrieved_at": ""
    }
  ],
  "source_confidence": "high|medium|low",
  "limitations": ""
}
```

如果无法确认来源，应返回：

```json
{
  "sources": [],
  "source_confidence": "low",
  "limitations": "无法确认该链接内容，请用户粘贴正文。"
}
```

---

## 7. Agent 工作流设计

## 7.1 组合分析工作流

```text
用户点击生成 AI 分析
  ↓
读取用户画像
  ↓
读取资产概况
  ↓
读取最近建议、决策、复盘和长期记忆摘要
  ↓
生成资产快照
  ↓
AI Gateway 生成组合分析
  ↓
合规检查：风险、免责声明、不行动理由、数据完整性
  ↓
保存 AIAdvice
  ↓
返回结构化建议卡片
```

---

## 7.2 市场文本分析工作流

```text
用户输入市场文本
  ↓
读取资产概况
  ↓
AI Gateway 生成市场信息分析
  ↓
合规检查：来源风险、免责声明、不行动理由
  ↓
保存 MarketInfo / MarketAnalysis
  ↓
返回市场影响卡片
```

---

## 7.3 网站链接市场分析工作流

```text
用户输入网站链接
  ↓
校验 URL 格式
  ↓
通过 search tool 获取公开来源摘要
  ↓
若来源不可确认，则提示用户粘贴正文
  ↓
读取资产概况
  ↓
AI Gateway 基于来源摘要和资产上下文生成影响分析
  ↓
合规检查：来源提示、免责声明、非确定性表达
  ↓
保存来源、摘要、分析结果
  ↓
返回分析卡片和来源信息
```

---

## 7.4 决策记录辅助工作流

```text
用户从建议卡片点击记录决策
  ↓
读取当前建议和相关资产
  ↓
生成决策时资产快照
  ↓
预填资产、建议对象、建议动作
  ↓
用户确认决策类型和金额
  ↓
保存 InvestmentDecision
  ↓
关联 AIAdvice 和 AssetSnapshot
```

Agent 不能替用户自动保存“买入/卖出”决策，必须由用户确认。

---

## 7.5 复盘工作流

```text
用户选择待复盘决策
  ↓
读取原始决策、关联建议、当时资产快照
  ↓
读取当前资产状态
  ↓
计算后续收益和风险变化
  ↓
AI Gateway 生成复盘总结
  ↓
用户评价 AI 建议有效性
  ↓
生成长期记忆候选
  ↓
用户确认是否写入记忆
```

长期记忆不得静默写入。

---

## 8. Agent 状态模型

每次 Agent 任务建议保存为 AgentRun。

## 8.1 AgentRun

建议字段：

```text
run_id
user_id
task_type
status
input_summary
output_summary
created_at
updated_at
error_message
```

## 8.2 AgentStep

建议字段：

```text
step_id
run_id
step_order
tool_name
tool_type
input_summary
output_summary
status
created_at
error_message
```

## 8.3 AgentArtifact

用于记录 Agent 产生的可复用对象。

```text
artifact_id
run_id
artifact_type
related_entity_type
related_entity_id
content_summary
created_at
```

示例：

1. AI 建议；
2. 市场分析；
3. 资产快照；
4. 复盘总结；
5. 长期记忆候选。

---

## 9. 权限与安全策略

## 9.1 工具权限等级

|权限|说明|是否需要用户确认|
|---|---|---|
|local_read|读取本地数据|通常不需要|
|local_write|写入建议、分析、复盘|视场景需要|
|sensitive_write|写入长期记忆、删除数据|必须确认|
|external_ai|调用外部模型|需要用户已配置并同意|
|external_search|通过 search tool 获取公开信息|需要用户输入链接或明确触发|
|destructive|删除数据|必须二次确认|

---

## 9.2 最小必要上下文

Agent 调用 AI Gateway 前，应先由上下文构建器裁剪数据。

原则：

1. 组合分析需要资产概况、类别占比、风险偏好、最近 trace 摘要；
2. 市场分析需要市场摘要、来源、资产概况，不需要完整历史交易流水；
3. 复盘需要原始决策、关联建议、当时快照、当前结果；
4. 长期记忆只发送与任务相关的摘要，不发送全部记忆全文；
5. API Key 永远不进入 Agent Prompt 或工具输入摘要。

---

## 9.3 合规后处理

所有 Agent 输出在返回前必须经过合规检查。

检查项：

1. 是否包含免责声明；
2. 是否说明主要风险；
3. 是否说明不行动理由；
4. 是否存在“稳赚”“必涨”“无风险”等禁止表达；
5. 是否鼓励高杠杆、重仓、短期冲动交易；
6. 数据不足时是否提示可靠性有限；
7. 网站链接分析是否包含来源和检索限制说明；
8. 长期记忆写入是否需要用户确认。

---

## 10. API 设计建议

后续可以新增 Agent API，但不直接暴露任意 Prompt 调用。

建议接口：

```text
POST /api/agent/runs
GET  /api/agent/runs/{run_id}
GET  /api/agent/runs/{run_id}/steps
POST /api/agent/tasks/asset-analysis
POST /api/agent/tasks/market-text-analysis
POST /api/agent/tasks/market-url-analysis
POST /api/agent/tasks/review-decision
```

其中 `market-url-analysis` 的输入为：

```json
{
  "url": "https://example.com/news",
  "user_note": "我想知道这件事对我的黄金和基金有没有影响"
}
```

输出应包含：

```json
{
  "run_id": 1,
  "sources": [],
  "analysis": "",
  "risks": "",
  "inaction_reason": "",
  "disclaimer": "",
  "limitations": ""
}
```

---

## 11. 数据表建议

## 11.1 agent_runs

```text
id
task_type
status
input_summary
output_summary
error_message
created_at
updated_at
```

## 11.2 agent_steps

```text
id
run_id
step_order
tool_name
tool_type
input_summary
output_summary
status
error_message
created_at
```

## 11.3 agent_artifacts

```text
id
run_id
artifact_type
related_entity_type
related_entity_id
content_summary
created_at
```

## 11.4 api_call_logs

设计文档中已有该表建议，Agent 引入后应优先落地。

建议字段：

```text
id
provider
model_name
call_type
input_summary
output_summary
related_run_id
related_step_id
related_advice_id
status
error_message
created_at
```

---

## 12. 降级策略

## 12.1 LLM API 不可用

当外部 LLM API 不可用时：

1. Agent 可以继续读取资产、决策、复盘；
2. 可以使用本地规则生成资产概况和风险提示；
3. 不生成新的 AI 分析；
4. 不执行 search tool 检索；
5. 提示用户检查模型配置或稍后重试。

---

## 12.2 Search Tool 不可用

当 search tool 不可用时：

1. 网站链接分析不可用；
2. 用户仍可粘贴正文进行市场信息分析；
3. 系统应提示“无法通过联网检索确认链接内容”；
4. 不得假装已经读取网页内容。

---

## 12.3 数据不足

当资产数据不足时：

1. Agent 只能输出粗略分析；
2. 必须提示缺失字段；
3. 不得生成高强度建议；
4. 应引导用户补充当前市值、成本、收益、持有原因或风险偏好。

---

## 13. 测试与验收

## 13.1 单元测试

应覆盖：

1. 任务类型识别；
2. 工具权限校验；
3. 上下文裁剪；
4. 合规后处理；
5. search tool 无结果降级；
6. 长期记忆写入确认；
7. 禁止 Agent 直接调用 LLM API。

---

## 13.2 集成测试

应覆盖：

1. 组合分析完整流程；
2. 市场文本分析完整流程；
3. 网站链接分析完整流程；
4. 决策记录关联建议；
5. 复盘生成记忆候选；
6. AI API 不可用时的降级行为；
7. search tool 不可用时的降级行为。

---

## 13.3 验收标准

Agent 技术架构可用，应满足：

1. Agent 不直接调用 LLM API；
2. 所有外部模型调用都经过 AI Gateway；
3. 所有 search tool 调用都可追溯来源；
4. Agent 工具调用有白名单和权限控制；
5. Agent 输出包含风险提示、免责声明和不行动理由；
6. Agent 生成的建议、决策、复盘可以形成 trace；
7. 长期记忆写入前必须用户确认；
8. LLM API 或 search tool 不可用时有明确降级路径；
9. API Key 不进入 Agent Prompt、日志或前端输出；
10. 网站链接分析不得声称读取了未经来源确认的完整网页内容。

---

## 14. 推荐实现阶段

## 14.1 第一阶段：Agent 基础编排

1. 建立 Tool Registry；
2. 建立 AgentRun / AgentStep 记录；
3. 将资产分析改造为 Agent 工作流；
4. 将 AI 调用统一收敛到 AI Gateway；
5. 增加合规后处理。

---

## 14.2 第二阶段：市场信息 Agent

1. 支持市场文本分析工作流；
2. 支持网站链接 search tool 工作流；
3. 保存来源摘要和引用；
4. 将市场分析进入 AI 建议上下文；
5. 支持从市场分析记录决策。

---

## 14.3 第三阶段：复盘与记忆 Agent

1. 支持决策复盘工作流；
2. 支持 AI 复盘总结；
3. 支持长期记忆候选；
4. 支持用户确认写入；
5. 支持后续建议引用长期记忆。

---

## 15. 总结

本项目中的 Agent 不应被设计成“直接调用 LLM API 的聊天机器人”，而应是一个本地优先、工具受控、可审计、可复盘的任务编排层。

核心设计原则是：

```text
用户任务
  ↓
Agent 编排
  ↓
受控工具
  ↓
服务层
  ↓
AI Gateway
  ↓
外部模型 / search tool
```

这样可以同时满足：

1. 本地数据安全；
2. 投资建议合规；
3. 市场链接信息获取可追溯；
4. Agent 行为可测试；
5. 后续扩展多 Provider、多工具和长期记忆机制。
