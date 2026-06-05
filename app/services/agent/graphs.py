from sqlalchemy.orm import Session

from app.services.agent.policies import (
    apply_investment_policy,
    apply_market_policy,
    apply_memory_policy,
    apply_review_policy,
)
from app.services.agent.runtime import AgentRecorder
from app.services.agent.state import AgentGraphState
from app.services.agent.tool_registry import build_tool_registry

try:
    from langgraph.graph import END, StateGraph
except ImportError:  # pragma: no cover - fallback for incompatible LangGraph/checkpoint builds
    END = "__end__"
    StateGraph = None


class SequentialGraph:
    def __init__(self, nodes):
        self.nodes = nodes

    def invoke(self, state):
        current = dict(state)
        for node in self.nodes:
            update = node(current) or {}
            current.update(update)
        return current


def build_portfolio_graph(db: Session, recorder: AgentRecorder):
    tools = build_tool_registry(db)

    def plan(state: AgentGraphState):
        plan_text = "读取资产上下文 -> 生成组合分析 -> 合规检查 -> 保存 AIAdvice"
        recorder.step("portfolio_plan", "analysis", "local_read", state.get("input"), plan_text)
        return {"plan": plan_text}

    def context(state: AgentGraphState):
        minimal_context = tools.execute(recorder, "build_minimal_context", {"max_items": 8})
        asset_context = tools.execute(recorder, "read_asset_context", {"task": "portfolio_analysis"})
        return {"minimal_context": minimal_context, "asset_context": asset_context}

    def ai(state: AgentGraphState):
        result = tools.execute(recorder, "generate_asset_analysis", {"asset_context": state.get("asset_context", "")})
        return {"result": result, "raw_output": result.get("raw_output", "")}

    def reflect(state: AgentGraphState):
        result = apply_investment_policy(state.get("result", {}))
        recorder.step("reflection_policy", "policy", "local_read", state.get("result", {}), result)
        return {"result": result}

    def save(state: AgentGraphState):
        record = tools.execute(recorder, "save_asset_advice", {"result": state.get("result", {})})
        artifact = recorder.artifact("ai_advice", "AIAdvice", record.get("id"), record.get("summary") or record.get("analysis"))
        result = {
            **state.get("result", {}),
            **record,
            "artifact_id": artifact.id,
        }
        return {"result": result, "artifact_ids": [artifact.id]}

    if StateGraph is None:
        return SequentialGraph([plan, context, ai, reflect, save])

    graph = StateGraph(AgentGraphState)
    graph.add_node("plan", plan)
    graph.add_node("context", context)
    graph.add_node("ai", ai)
    graph.add_node("reflect", reflect)
    graph.add_node("save", save)
    graph.set_entry_point("plan")
    graph.add_edge("plan", "context")
    graph.add_edge("context", "ai")
    graph.add_edge("ai", "reflect")
    graph.add_edge("reflect", "save")
    graph.add_edge("save", END)
    return graph.compile()


def build_market_graph(db: Session, recorder: AgentRecorder):
    tools = build_tool_registry(db)

    def plan(state: AgentGraphState):
        plan_text = "读取资产上下文 -> 分析市场文本影响 -> 合规检查 -> 保存 MarketAnalysis"
        recorder.step("market_plan", "analysis", "local_read", state.get("input"), plan_text)
        return {"plan": plan_text}

    def context(state: AgentGraphState):
        minimal_context = tools.execute(recorder, "build_minimal_context", {"max_items": 8})
        asset_context = tools.execute(recorder, "read_asset_context", {"task": "market_text_analysis"})
        return {"minimal_context": minimal_context, "asset_context": asset_context}

    def ai(state: AgentGraphState):
        content = (state.get("input") or {}).get("content", "")
        result = tools.execute(
            recorder,
            "generate_market_analysis",
            {"content": content, "asset_context": state.get("asset_context", "")},
        )
        return {"result": result, "raw_output": result.get("raw_output", "")}

    def reflect(state: AgentGraphState):
        result = apply_market_policy(state.get("result", {}))
        recorder.step("reflection_policy", "policy", "local_read", state.get("result", {}), result)
        return {"result": result}

    def save(state: AgentGraphState):
        content = (state.get("input") or {}).get("content", "")
        record = tools.execute(recorder, "save_market_analysis", {"content": content, "result": state.get("result", {})})
        artifact = recorder.artifact("market_analysis", "MarketAnalysis", record.get("id"), record.get("analysis"))
        result = {**state.get("result", {}), **record, "artifact_id": artifact.id}
        return {"result": result, "artifact_ids": [artifact.id]}

    if StateGraph is None:
        return SequentialGraph([plan, context, ai, reflect, save])

    graph = StateGraph(AgentGraphState)
    graph.add_node("plan", plan)
    graph.add_node("context", context)
    graph.add_node("ai", ai)
    graph.add_node("reflect", reflect)
    graph.add_node("save", save)
    graph.set_entry_point("plan")
    graph.add_edge("plan", "context")
    graph.add_edge("context", "ai")
    graph.add_edge("ai", "reflect")
    graph.add_edge("reflect", "save")
    graph.add_edge("save", END)
    return graph.compile()


def build_review_graph(db: Session, recorder: AgentRecorder):
    tools = build_tool_registry(db)

    def plan(state: AgentGraphState):
        plan_text = "读取决策证据 -> 生成复盘草稿 -> 合规检查 -> 保存 review_draft artifact"
        recorder.step("review_plan", "analysis", "local_read", state.get("input"), plan_text)
        return {"plan": plan_text}

    def context(state: AgentGraphState):
        decision_id = (state.get("input") or {}).get("decision_id")
        minimal_context = tools.execute(recorder, "build_minimal_context", {"max_items": 8})
        review_context = tools.execute(recorder, "build_review_context", {"decision_id": decision_id})
        return {"minimal_context": minimal_context, "review_context": review_context}

    def ai(state: AgentGraphState):
        result = tools.execute(recorder, "generate_review_draft", {"review_context": state.get("review_context", {})})
        return {"result": result, "raw_output": result.get("raw_output", "")}

    def reflect(state: AgentGraphState):
        result = apply_review_policy(state.get("result", {}))
        recorder.step("reflection_policy", "policy", "local_read", state.get("result", {}), result)
        return {"result": result}

    def save(state: AgentGraphState):
        result = state.get("result", {})
        artifact = recorder.artifact("review_draft", "InvestmentDecision", result.get("decision_id"), result.get("draft_conclusion", ""))
        result = {**result, "artifact_id": artifact.id}
        recorder.step("save_review_draft_artifact", "write", "local_write", result, f"AgentArtifact#{artifact.id}")
        return {"result": result, "artifact_ids": [artifact.id]}

    if StateGraph is None:
        return SequentialGraph([plan, context, ai, reflect, save])

    graph = StateGraph(AgentGraphState)
    graph.add_node("plan", plan)
    graph.add_node("context", context)
    graph.add_node("ai", ai)
    graph.add_node("reflect", reflect)
    graph.add_node("save", save)
    graph.set_entry_point("plan")
    graph.add_edge("plan", "context")
    graph.add_edge("context", "ai")
    graph.add_edge("ai", "reflect")
    graph.add_edge("reflect", "save")
    graph.add_edge("save", END)
    return graph.compile()


def build_memory_graph(db: Session, recorder: AgentRecorder):
    tools = build_tool_registry(db)

    def plan(state: AgentGraphState):
        plan_text = "读取复盘/决策材料 -> 抽取长期记忆候选 -> 合规检查 -> 等待用户确认"
        recorder.step("memory_plan", "analysis", "local_read", state.get("input"), plan_text)
        return {"plan": plan_text}

    def context(state: AgentGraphState):
        payload = state.get("input") or {}
        minimal_context = tools.execute(recorder, "build_minimal_context", {"max_items": 8})
        memory_context = tools.execute(recorder, "build_memory_candidate_context", payload)
        return {"minimal_context": minimal_context, "memory_context": memory_context}

    def ai(state: AgentGraphState):
        result = tools.execute(recorder, "generate_memory_candidate", {"memory_context": state.get("memory_context", {})})
        return {"result": result, "raw_output": result.get("raw_output", "")}

    def reflect(state: AgentGraphState):
        result = apply_memory_policy(state.get("result", {}))
        recorder.step("reflection_policy", "policy", "local_read", state.get("result", {}), result)
        return {"result": result}

    def wait(state: AgentGraphState):
        result = state.get("result", {})
        related_type = "Review" if result.get("review_id") else "InvestmentDecision" if result.get("decision_id") else ""
        related_id = result.get("review_id") or result.get("decision_id")
        artifact = recorder.artifact("memory_candidate", related_type, related_id, result.get("candidate", ""))
        result = {**result, "artifact_id": artifact.id}
        recorder.step("wait_user_confirmation", "checkpoint", "human_confirm", result, f"AgentArtifact#{artifact.id}")
        return {"result": result, "artifact_ids": [artifact.id]}

    if StateGraph is None:
        return SequentialGraph([plan, context, ai, reflect, wait])

    graph = StateGraph(AgentGraphState)
    graph.add_node("plan", plan)
    graph.add_node("context", context)
    graph.add_node("ai", ai)
    graph.add_node("reflect", reflect)
    graph.add_node("wait", wait)
    graph.set_entry_point("plan")
    graph.add_edge("plan", "context")
    graph.add_edge("context", "ai")
    graph.add_edge("ai", "reflect")
    graph.add_edge("reflect", "wait")
    graph.add_edge("wait", END)
    return graph.compile()
