"""
本地 AI 投资管家 — 最小可用框架 (MVP)
========================================
单文件后端：FastAPI + SQLite + 静态前端

启动方式：
    pip install -r requirements.txt
    python test.py

然后打开 http://localhost:8000
"""

import os, json, datetime, time, logging, socket
from contextlib import asynccontextmanager
from pathlib import Path

# ── FastAPI ──────────────────────────────────────────────
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# ── Database ─────────────────────────────────────────────
import sqlalchemy as sa
from sqlalchemy.orm import Session, sessionmaker, declarative_base

# ── HTTP client for external AI API ──────────────────────
import httpx

# ── Logging ──────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("test")

# ══════════════════════════════════════════════════════════
#  Database Setup
# ══════════════════════════════════════════════════════════

DB_PATH = Path(__file__).parent / "data"
DB_PATH.mkdir(parents=True, exist_ok=True)
db_url = f"sqlite:///{DB_PATH / 'app.db'}"
RUN_HOST = "127.0.0.1"
RUN_PORT = int(os.environ.get("PORT", "8000"))

engine = sa.create_engine(db_url, echo=False, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


# ── ORM Models ───────────────────────────────────────────

class UserProfile(Base):
    __tablename__ = "user_profile"
    id = sa.Column(sa.Integer, primary_key=True)
    risk_profile = sa.Column(sa.String, default="稳健")
    investment_goal = sa.Column(sa.String, default="稳健增长")
    investment_term = sa.Column(sa.String, default="中期 (1-3年)")
    experience = sa.Column(sa.String, default="有一定经验")


class Asset(Base):
    __tablename__ = "assets"
    id = sa.Column(sa.Integer, primary_key=True)
    name = sa.Column(sa.String, nullable=False)
    asset_type = sa.Column(sa.String, nullable=False)  # 股票/基金/贵金属/债券/现金
    current_value = sa.Column(sa.Float, default=0)
    cost = sa.Column(sa.Float, nullable=True)
    profit = sa.Column(sa.Float, nullable=True)
    strategy = sa.Column(sa.String, default="长期核心")
    reason = sa.Column(sa.String, default="")
    created_at = sa.Column(sa.String, default=lambda: datetime.date.today().isoformat())
    updated_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class AssetTransaction(Base):
    """资产档案下的变动记录。资产是主档案，变动是该档案的历史明细。"""
    __tablename__ = "asset_transactions"
    id = sa.Column(sa.Integer, primary_key=True)
    asset_id = sa.Column(sa.Integer, nullable=False)
    change_type = sa.Column(sa.String, nullable=False)  # 初始建档/买入/卖出/加仓/减仓/估值更新/收益更新/分红
    amount = sa.Column(sa.Float, nullable=True)
    value_before = sa.Column(sa.Float, default=0)
    value_after = sa.Column(sa.Float, default=0)
    cost_before = sa.Column(sa.Float, nullable=True)
    cost_after = sa.Column(sa.Float, nullable=True)
    profit_before = sa.Column(sa.Float, nullable=True)
    profit_after = sa.Column(sa.Float, nullable=True)
    note = sa.Column(sa.Text, default="")
    change_date = sa.Column(sa.String, default=lambda: datetime.date.today().isoformat())
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class AssetSnapshot(Base):
    """资产快照 — AI 分析或用户决策时的资产状态，支撑投资 trace 与复盘"""
    __tablename__ = "asset_snapshots"
    id = sa.Column(sa.Integer, primary_key=True)
    asset_id = sa.Column(sa.Integer, nullable=False)
    asset_name = sa.Column(sa.String, default="")
    asset_type = sa.Column(sa.String, default="")
    current_value = sa.Column(sa.Float, default=0)
    cost = sa.Column(sa.Float, nullable=True)
    profit = sa.Column(sa.Float, nullable=True)
    strategy = sa.Column(sa.String, default="")
    source = sa.Column(sa.String, default="manual")  # manual / ai_analysis / decision / review
    snapshot_time = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class AIAdvice(Base):
    __tablename__ = "ai_advices"
    id = sa.Column(sa.Integer, primary_key=True)
    summary = sa.Column(sa.Text, default="")
    analysis = sa.Column(sa.Text, default="")
    advice = sa.Column(sa.Text, default="")
    risks = sa.Column(sa.Text, default="")
    inaction_reason = sa.Column(sa.Text, default="")
    data_completeness = sa.Column(sa.String, default="中等")  # 完整 / 中等 / 不足
    disclaimer = sa.Column(sa.Text, default="AI 分析仅供参考，不构成任何投资建议。投资有风险，决策需谨慎。")
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class MarketAnalysis(Base):
    __tablename__ = "market_analyses"
    id = sa.Column(sa.Integer, primary_key=True)
    content = sa.Column(sa.Text, default="")
    analysis = sa.Column(sa.Text, default="")
    risks = sa.Column(sa.Text, default="")
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class InvestmentDecision(Base):
    __tablename__ = "investment_decisions"
    id = sa.Column(sa.Integer, primary_key=True)
    decision_type = sa.Column(sa.String, nullable=False)  # 买入/卖出/加仓/减仓/持有/不行动
    asset_id = sa.Column(sa.Integer, nullable=True)
    asset_name = sa.Column(sa.String, default="")
    amount = sa.Column(sa.Float, nullable=True)
    decision_date = sa.Column(sa.String, default=lambda: datetime.date.today().isoformat())
    reason = sa.Column(sa.Text, default="")
    related_advice_id = sa.Column(sa.Integer, nullable=True)
    reviewed = sa.Column(sa.Integer, default=0)  # 0=待复盘, 1=已复盘
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class Review(Base):
    __tablename__ = "reviews"
    id = sa.Column(sa.Integer, primary_key=True)
    decision_id = sa.Column(sa.Integer, nullable=False)
    conclusion = sa.Column(sa.Text, default="")
    advice_helpful = sa.Column(sa.String, default="有效")  # 有效/部分有效/无效/未参考
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class MemoryItem(Base):
    __tablename__ = "memory_items"
    id = sa.Column(sa.Integer, primary_key=True)
    memory_type = sa.Column(sa.String, default="投资经验")
    content = sa.Column(sa.Text, default="")
    source_review_id = sa.Column(sa.Integer, nullable=True)
    user_confirmed = sa.Column(sa.Integer, default=1)
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class Settings(Base):
    __tablename__ = "settings"
    id = sa.Column(sa.Integer, primary_key=True)
    key = sa.Column(sa.String, unique=True, nullable=False)
    value = sa.Column(sa.Text, default="")


Base.metadata.create_all(engine)


# ── Helpers ──────────────────────────────────────────────

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_setting(db, key, default=""):
    s = db.query(Settings).filter(Settings.key == key).first()
    return s.value if s else default


def set_setting(db, key, value):
    s = db.query(Settings).filter(Settings.key == key).first()
    if s:
        s.value = value
    else:
        db.add(Settings(key=key, value=value))
    db.commit()


def get_or_create_profile(db):
    profile = db.query(UserProfile).first()
    if not profile:
        profile = UserProfile()
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def fmt_time(ts):
    """Parse ISO string to readable format."""
    if not ts:
        return ""
    try:
        dt = datetime.datetime.fromisoformat(ts)
        return dt.strftime("%Y-%m-%d %H:%M")
    except:
        return ts[:10]


def find_available_port(start_port: int = 8000, host: str = "127.0.0.1", attempts: int = 30):
    for port in range(start_port, start_port + attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind((host, port))
            except OSError:
                continue
            return port
    raise RuntimeError(f"未找到可用端口，请关闭占用 {host}:{start_port} 附近端口的进程，或设置 PORT 环境变量。")


def asset_profit(asset: Asset):
    if asset.profit is not None:
        return asset.profit
    if asset.cost is not None:
        return (asset.current_value or 0) - (asset.cost or 0)
    return None


def serialize_asset(db: Session, asset: Asset, include_counts: bool = True):
    profit = asset_profit(asset)
    profit_rate = (profit / asset.cost * 100) if profit is not None and asset.cost else 0
    data = {
        "id": asset.id,
        "name": asset.name,
        "asset_type": asset.asset_type,
        "current_value": asset.current_value,
        "cost": asset.cost,
        "profit": profit,
        "profit_rate": round(profit_rate, 2),
        "strategy": asset.strategy,
        "reason": asset.reason,
        "status": "已清仓" if (asset.current_value or 0) <= 0 else "持有中",
        "created_at": asset.created_at,
        "updated_at": asset.updated_at,
    }
    if include_counts:
        data["transaction_count"] = (
            db.query(AssetTransaction).filter(AssetTransaction.asset_id == asset.id).count()
        )
    return data


def serialize_transaction(t: AssetTransaction):
    return {
        "id": t.id,
        "asset_id": t.asset_id,
        "change_type": t.change_type,
        "amount": t.amount,
        "value_before": t.value_before,
        "value_after": t.value_after,
        "cost_before": t.cost_before,
        "cost_after": t.cost_after,
        "profit_before": t.profit_before,
        "profit_after": t.profit_after,
        "note": t.note,
        "change_date": t.change_date,
        "created_at": t.created_at,
    }


def infer_after_values(asset: Asset, data: "AssetTransactionCreate"):
    value_before = asset.current_value or 0
    cost_before = asset.cost
    profit_before = asset_profit(asset)
    amount = data.amount or 0

    value_after = data.value_after
    cost_after = data.cost_after

    if value_after is None:
        if data.change_type in ("买入", "加仓"):
            value_after = value_before + amount
        elif data.change_type in ("卖出", "减仓"):
            value_after = max(0, value_before - amount)
        else:
            value_after = value_before

    if cost_after is None:
        base_cost = cost_before or 0
        if data.change_type in ("买入", "加仓"):
            cost_after = base_cost + amount
        elif data.change_type in ("卖出", "减仓"):
            cost_after = max(0, base_cost - amount)
        else:
            cost_after = cost_before

    if data.profit_after is not None:
        profit_after = data.profit_after
    elif cost_after is not None:
        profit_after = value_after - cost_after
    else:
        profit_after = None

    return value_before, value_after, cost_before, cost_after, profit_before, profit_after


# ══════════════════════════════════════════════════════════
#  FastAPI App
# ══════════════════════════════════════════════════════════

@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info(f"数据库位置: {DB_PATH / 'app.db'}")
    log.info(f"启动完成，访问 http://localhost:{RUN_PORT}")
    yield
    log.info("服务停止")


app = FastAPI(title="本地 AI 投资管家", version="0.1.0", lifespan=lifespan)

# ── Serve static frontend ────────────────────────────────

FRONTEND_PATH = Path(__file__).parent / "index.html"

@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    if FRONTEND_PATH.exists():
        return HTMLResponse(FRONTEND_PATH.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>缺少 index.html</h1><p>请将 index.html 放在与 test.py 相同的目录中。</p>")


# ══════════════════════════════════════════════════════════
#  API Endpoints
# ══════════════════════════════════════════════════════════

# ── Models ───────────────────────────────────────────────

class AssetCreate(BaseModel):
    name: str
    asset_type: str = "基金"
    current_value: float = 0
    cost: float | None = None
    profit: float | None = None
    strategy: str = "长期核心"
    reason: str = ""
    initial_change_type: str | None = None
    initial_change_amount: float | None = None
    initial_change_date: str | None = None

class AssetUpdate(BaseModel):
    name: str | None = None
    asset_type: str | None = None
    current_value: float | None = None
    cost: float | None = None
    profit: float | None = None
    strategy: str | None = None
    reason: str | None = None

class AssetTransactionCreate(BaseModel):
    change_type: str = "估值更新"
    amount: float | None = None
    value_after: float | None = None
    cost_after: float | None = None
    profit_after: float | None = None
    change_date: str | None = None
    note: str = ""

class DecisionCreate(BaseModel):
    decision_type: str
    asset_id: int | None = None
    amount: float | None = None
    decision_date: str | None = None
    reason: str = ""

class ReviewCreate(BaseModel):
    decision_id: int
    conclusion: str
    advice_helpful: str = "有效"
    save_to_memory: bool = False

class MarketInput(BaseModel):
    content: str

class ProfileUpdate(BaseModel):
    risk_profile: str | None = None
    investment_goal: str | None = None
    investment_term: str | None = None
    experience: str | None = None

class AIConfigUpdate(BaseModel):
    ai_provider: str | None = None
    api_key: str | None = None
    model: str | None = None
    base_url: str | None = None

class AITestInput(BaseModel):
    api_key: str | None = None
    model: str | None = None
    base_url: str | None = None


# ── GET /api/dashboard ────────────────────────────────────

@app.get("/api/dashboard")
def get_dashboard():
    db = next(get_db())
    
    assets = db.query(Asset).all()
    total_value = sum(a.current_value or 0 for a in assets)
    total_cost = sum(a.cost or 0 for a in assets if a.cost)
    total_profit = sum(a.profit or 0 for a in assets if a.profit)
    
    # If profit not directly entered, compute from value - cost
    if not total_profit and total_cost > 0:
        total_profit = total_value - total_cost
    
    profit_rate = (total_profit / total_cost * 100) if total_cost > 0 else 0
    
    # Allocation by type
    allocation = {}
    for a in assets:
        t = a.asset_type
        allocation[t] = allocation.get(t, 0) + (a.current_value or 0)
    
    if total_value > 0:
        allocation = {k: round(v / total_value * 100, 1) for k, v in allocation.items()}
    
    # Risk level (simple heuristic)
    if len(assets) == 0:
        risk_level = "低"
        risk_desc = "暂无资产"
    else:
        stock_ratio = allocation.get("股票", 0) + allocation.get("基金", 0)
        if stock_ratio > 70:
            risk_level = "高"
            risk_desc = "权益类资产占比偏高"
        elif stock_ratio > 50:
            risk_level = "中高"
            risk_desc = "权益类资产占比较高"
        elif stock_ratio > 30:
            risk_level = "中"
            risk_desc = "资产配置较为均衡"
        else:
            risk_level = "低"
            risk_desc = "资产配置偏保守"
    
    # Latest AI advice
    latest_advice = db.query(AIAdvice).order_by(AIAdvice.id.desc()).first()
    advice_data = None
    if latest_advice:
        advice_data = {
            "id": latest_advice.id,
            "summary": latest_advice.summary or latest_advice.advice,
            "advice": latest_advice.advice,
            "created_at": latest_advice.created_at,
        }
    
    # Recent decisions
    recent = db.query(InvestmentDecision).order_by(InvestmentDecision.id.desc()).limit(5).all()
    recent_decisions = [
        {
            "id": d.id,
            "decision_type": d.decision_type,
            "asset_name": d.asset_name or "",
            "decision_date": d.decision_date,
        }
        for d in recent
    ]
    
    profile = get_or_create_profile(db)
    
    return {
        "total_value": round(total_value, 2),
        "total_profit": round(total_profit, 2),
        "profit_rate": round(profit_rate, 2),
        "risk_level": risk_level,
        "risk_description": risk_desc,
        "asset_count": len(assets),
        "allocation": allocation,
        "latest_advice": advice_data,
        "recent_decisions": recent_decisions,
        "last_updated": datetime.datetime.now().isoformat(),
        "profile": {
            "risk_profile": profile.risk_profile,
            "investment_goal": profile.investment_goal,
        }
    }


# ── Assets CRUD ──────────────────────────────────────────

@app.get("/api/assets")
def list_assets():
    db = next(get_db())
    assets = db.query(Asset).order_by(Asset.id.desc()).all()
    return [serialize_asset(db, a) for a in assets]


@app.get("/api/assets/{asset_id}")
def get_asset_detail(asset_id: int):
    db = next(get_db())
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(404, "资产不存在")
    transactions = (
        db.query(AssetTransaction)
        .filter(AssetTransaction.asset_id == asset_id)
        .order_by(AssetTransaction.change_date.desc(), AssetTransaction.id.desc())
        .all()
    )
    return {
        "asset": serialize_asset(db, asset),
        "transactions": [serialize_transaction(t) for t in transactions],
    }


@app.post("/api/assets")
def create_asset(data: AssetCreate):
    db = next(get_db())
    payload = data.model_dump(exclude={"initial_change_type", "initial_change_amount", "initial_change_date"})
    if payload.get("profit") is None and payload.get("cost") is not None:
        payload["profit"] = (payload.get("current_value") or 0) - (payload.get("cost") or 0)
    a = Asset(**payload)
    db.add(a)
    db.commit()
    db.refresh(a)

    initial = AssetTransaction(
        asset_id=a.id,
        change_type=data.initial_change_type or "初始建档",
        amount=data.initial_change_amount if data.initial_change_amount is not None else (a.current_value or 0),
        value_before=0,
        value_after=a.current_value or 0,
        cost_before=None,
        cost_after=a.cost,
        profit_before=None,
        profit_after=asset_profit(a),
        note="创建资产档案时生成的初始持仓记录",
        change_date=data.initial_change_date or datetime.date.today().isoformat(),
    )
    db.add(initial)
    db.commit()

    log.info(f"新增资产: {a.name} ({a.asset_type}) = ¥{a.current_value}")
    return {"id": a.id, "message": "资产档案已创建"}


@app.put("/api/assets/{asset_id}")
def update_asset(asset_id: int, data: AssetUpdate):
    db = next(get_db())
    a = db.query(Asset).filter(Asset.id == asset_id).first()
    if not a:
        raise HTTPException(404, "资产不存在")
    updates = {k: v for k, v in data.model_dump().items() if v is not None}
    for k, v in updates.items():
        setattr(a, k, v)
    if "profit" not in updates and a.cost is not None:
        a.profit = (a.current_value or 0) - (a.cost or 0)
    a.updated_at = datetime.datetime.now().isoformat()
    db.commit()
    return {"message": "资产档案已更新"}


@app.delete("/api/assets/{asset_id}")
def delete_asset(asset_id: int):
    db = next(get_db())
    a = db.query(Asset).filter(Asset.id == asset_id).first()
    if not a:
        raise HTTPException(404, "资产不存在")
    db.query(AssetTransaction).filter(AssetTransaction.asset_id == asset_id).delete()
    db.delete(a)
    db.commit()
    return {"message": "资产档案已删除"}


@app.get("/api/assets/{asset_id}/transactions")
def list_asset_transactions(asset_id: int):
    db = next(get_db())
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(404, "资产不存在")
    rows = (
        db.query(AssetTransaction)
        .filter(AssetTransaction.asset_id == asset_id)
        .order_by(AssetTransaction.change_date.desc(), AssetTransaction.id.desc())
        .all()
    )
    return [serialize_transaction(r) for r in rows]


@app.post("/api/assets/{asset_id}/transactions")
def create_asset_transaction(asset_id: int, data: AssetTransactionCreate):
    db = next(get_db())
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(404, "资产不存在")

    value_before, value_after, cost_before, cost_after, profit_before, profit_after = infer_after_values(asset, data)
    row = AssetTransaction(
        asset_id=asset.id,
        change_type=data.change_type,
        amount=data.amount,
        value_before=value_before,
        value_after=value_after,
        cost_before=cost_before,
        cost_after=cost_after,
        profit_before=profit_before,
        profit_after=profit_after,
        note=data.note,
        change_date=data.change_date or datetime.date.today().isoformat(),
    )
    db.add(row)

    asset.current_value = value_after
    asset.cost = cost_after
    asset.profit = profit_after
    asset.updated_at = datetime.datetime.now().isoformat()
    db.commit()
    db.refresh(row)
    db.refresh(asset)

    log.info(f"资产变动: {asset.name} {row.change_type} value {value_before} -> {value_after}")
    return {
        "message": "资产变动已记录",
        "transaction": serialize_transaction(row),
        "asset": serialize_asset(db, asset),
    }


# ── AI Analysis ──────────────────────────────────────────

def _call_llm(system_prompt: str, user_prompt: str, db) -> str:
    """Call external AI API, or return mock if not configured."""
    api_key = get_setting(db, "api_key", "")
    model = get_setting(db, "model", "deepseek-chat")
    base_url = get_setting(db, "base_url", "https://api.deepseek.com/v1")
    provider = get_setting(db, "ai_provider", "deepseek")
    
    if not api_key:
        raise HTTPException(400, "请先在「设置」中配置 AI API Key")
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.7,
        "max_tokens": 2000,
    }
    
    try:
        resp = httpx.post(
            f"{base_url.rstrip('/')}/chat/completions",
            headers=headers,
            json=payload,
            timeout=60.0,
        )
        resp.raise_for_status()
        result = resp.json()
        return result["choices"][0]["message"]["content"]
    except httpx.TimeoutException:
        raise HTTPException(504, "AI API 请求超时，请检查网络或 API 地址")
    except httpx.HTTPStatusError as e:
        raise HTTPException(502, f"AI API 返回错误: {e.response.status_code} - {e.response.text[:200]}")
    except Exception as e:
        raise HTTPException(500, f"调用 AI API 失败: {str(e)[:200]}")


_ASSET_CONTEXT_CACHE = {}
_LAST_ASSET_HASH = ""

def _get_asset_context(db) -> str:
    """Build a concise asset context string for AI prompts.
    Sends aggregated info rather than raw records (privacy-preserving)."""
    global _LAST_ASSET_HASH
    assets = db.query(Asset).all()
    profile = get_or_create_profile(db)
    
    if not assets:
        return "用户暂无已录入的资产数据。"
    
    total = sum(a.current_value or 0 for a in assets)
    by_type = {}
    details = []
    for a in assets:
        by_type.setdefault(a.asset_type, {"count": 0, "value": 0, "cost": 0})
        by_type[a.asset_type]["count"] += 1
        by_type[a.asset_type]["value"] += a.current_value or 0
        by_type[a.asset_type]["cost"] += a.cost or 0
        profit = a.profit or ((a.current_value or 0) - (a.cost or 0)) if a.cost else 0
        details.append(
            f"- {a.name}（{a.asset_type}）市值 ¥{a.current_value:.0f}，"
            f"成本 ¥{a.cost:.0f}，收益 ¥{profit:+.0f}，策略: {a.strategy}"
        )
    
    type_summary = "、".join(
        f"{t} {v['value']/total*100:.0f}%（{v['count']}笔）"
        for t, v in sorted(by_type.items(), key=lambda x: -x[1]["value"])
    )
    
    ctx = (
        f"## 用户画像\n"
        f"- 风险偏好: {profile.risk_profile}\n"
        f"- 投资目标: {profile.investment_goal}\n"
        f"- 投资期限: {profile.investment_term}\n"
        f"- 经验水平: {profile.experience}\n\n"
        f"## 资产概况\n"
        f"- 总资产: ¥{total:.0f}\n"
        f"- 配置: {type_summary}\n\n"
        f"## 持仓明细\n" + "\n".join(details)
    )
    return ctx


@app.post("/api/ai/analyze")
def generate_ai_analysis():
    db = next(get_db())
    asset_context = _get_asset_context(db)
    
    system_prompt = (
        "你是一位专业的个人投资分析助手。你的任务是基于用户的资产信息进行客观分析。\n\n"
        "原则：\n"
        "1. 不承诺收益，不推荐具体个股\n"
        "2. 优先提示风险，再给出建议\n"
        "3. 若数据不足，明确告知用户\n"
        "4. 用通俗的中文，避免复杂术语\n"
        "5. 必须给出「不行动」的合理性说明\n\n"
        "请输出以下结构（用中文）：\n"
        "===分析===\n（资产配置分析，指出合理和不足的地方）\n"
        "===建议===\n（具体的行动建议，包括调整方向）\n"
        "===风险===\n（当前主要风险点）\n"
        "===不行动理由===\n（如果用户选择不动也是合理的理由）"
    )
    
    user_prompt = f"请分析我当前的投资组合：\n\n{asset_context}"
    
    try:
        response = _call_llm(system_prompt, user_prompt, db)
    except HTTPException:
        # Fallback mock for demo without API key
        response = (
            "===分析===\n当前持仓未配置 AI API。请在「设置」中填入 API Key 以获得真实分析。\n\n"
            "以下为模拟分析：\n"
            "根据你当前资产信息，组合整体处于可接受范围。"
            "建议关注各类资产的配比是否与你的风险偏好一致。\n\n"
            "===建议===\n1. 确保组合不过度集中在单一资产类别\n"
            "2. 定期审视持仓是否符合长期目标\n"
            "3. 如有短期波动，保持持有纪律\n\n"
            "===风险===\n暂无足够数据生成风险分析。\n\n"
            "===不行动理由===\n如果当前组合符合你的风险偏好和投资目标，不行动是完全合理的。"
        )
    
    # Parse sections
    analysis_text = advice_text = risks_text = ""
    current_section = None
    for line in response.split("\n"):
        if "===分析===" in line:
            current_section = "analysis"
            continue
        elif "===建议===" in line:
            current_section = "advice"
            continue
        elif "===风险===" in line:
            current_section = "risks"
            continue
        elif "===不行动理由===" in line:
            current_section = "no_action"
            continue
        
        if current_section == "analysis":
            analysis_text += line + "\n"
        elif current_section == "advice":
            advice_text += line + "\n"
        elif current_section == "risks":
            risks_text += line + "\n"
    
    no_action_text = ""
    for line in response.split("\n"):
        if "===不行动理由===" in line:
            current_section = "no_action"
            continue
        if current_section == "no_action":
            no_action_text += line + "\n"

    # Data completeness assessment
    assets = db.query(Asset).all()
    has_value = any(a.current_value for a in assets)
    has_cost = any(a.cost for a in assets)
    if has_value and has_cost:
        completeness = "完整" if len(assets) >= 1 else "中等"
    elif has_value:
        completeness = "中等"
    else:
        completeness = "不足"

    summary = analysis_text.strip()[:150] + "…" if len(analysis_text.strip()) > 150 else analysis_text.strip()
    full_advice = advice_text.strip()
    full_risks = risks_text.strip()

    record = AIAdvice(
        summary=summary,
        analysis=analysis_text.strip(),
        advice=full_advice,
        risks=full_risks,
        inaction_reason=no_action_text.strip(),
        data_completeness=completeness,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    
    log.info("AI 分析完成")
    return {
        "id": record.id,
        "summary": summary,
        "analysis": analysis_text.strip(),
        "advice": full_advice,
        "risks": full_risks,
        "inaction_reason": no_action_text.strip(),
        "data_completeness": completeness,
        "disclaimer": record.disclaimer,
        "created_at": record.created_at,
    }


@app.get("/api/ai/history")
def list_ai_history():
    db = next(get_db())
    records = db.query(AIAdvice).order_by(AIAdvice.id.desc()).limit(20).all()
    return [
        {
            "id": r.id,
            "summary": r.summary or r.advice[:100] if r.advice else "",
            "advice": r.advice,
            "inaction_reason": r.inaction_reason,
            "data_completeness": r.data_completeness,
            "disclaimer": r.disclaimer,
            "created_at": r.created_at,
        }
        for r in records
    ]


# ── Market Analysis ─────────────────────────────────────

@app.post("/api/market/analyze")
def analyze_market(data: MarketInput):
    db = next(get_db())
    asset_context = _get_asset_context(db)
    
    system_prompt = (
        "你是一个投资市场信息分析助手。你的任务是将市场信息与用户的持仓关联起来。\n\n"
        "原则：\n"
        "1. 优先分析该信息对用户现有持仓的影响\n"
        "2. 风险提醒优先于机会发现\n"
        "3. 如果信息与用户持仓无明显关系，请如实说明\n"
        "4. 不推荐具体股票或基金\n"
        "5. 给出行动或不行动的建议\n\n"
        "请用以下结构输出（中文）：\n"
        "===影响分析===\n（这件事可能影响哪些资产，为什么）\n"
        "===关联持仓===\n（与用户具体持仓的关联）\n"
        "===风险提醒===\n（需要关注的风险）\n"
        "===行动建议===\n（是否需要行动，以及不行动是否合理）\n"
        "===免责声明===\nAI 分析仅供参考，不构成投资建议。"
    )
    
    user_prompt = f"## 用户当前持仓\n{asset_context}\n\n## 市场信息\n{data.content}\n\n请分析以上市场信息对我投资组合的影响。"
    
    try:
        response = _call_llm(system_prompt, user_prompt, db)
    except HTTPException:
        response = (
            "===影响分析===\n需配置 AI API 以获得真实分析。\n\n"
            "===关联持仓===\n--\n\n"
            "===风险提醒===\n--\n\n"
            "===行动建议===\n建议先在「设置」中配置 AI API Key。\n\n"
            "===免责声明===\nAI 分析仅供参考，不构成投资建议。"
        )
    
    analysis_text = risks_text = ""
    current = None
    for line in response.split("\n"):
        if "===影响分析===" in line:
            current = "analysis"
            continue
        elif "===风险提醒===" in line:
            current = "risks"
            continue
        elif "===行动建议===" in line or "===关联持仓===" in line:
            if current != "analysis":
                continue
        elif "===免责声明===" in line:
            current = None
        
        if current == "analysis":
            analysis_text += line + "\n"
        elif current == "risks":
            risks_text += line + "\n"
    
    record = MarketAnalysis(
        content=data.content,
        analysis=analysis_text.strip() or response[:500],
        risks=risks_text.strip(),
    )
    db.add(record)
    db.commit()
    
    return {
        "analysis": record.analysis,
        "risks": record.risks,
        "created_at": record.created_at,
    }


@app.get("/api/market/history")
def list_market_history():
    db = next(get_db())
    records = db.query(MarketAnalysis).order_by(MarketAnalysis.id.desc()).limit(20).all()
    return [
        {
            "id": r.id,
            "content": r.content,
            "created_at": r.created_at,
        }
        for r in records
    ]


# ── Decisions ───────────────────────────────────────────

@app.get("/api/decisions")
def list_decisions():
    db = next(get_db())
    decisions = db.query(InvestmentDecision).order_by(InvestmentDecision.id.desc()).all()
    return [
        {
            "id": d.id,
            "decision_type": d.decision_type,
            "asset_id": d.asset_id,
            "asset_name": d.asset_name,
            "amount": d.amount,
            "decision_date": d.decision_date,
            "reason": d.reason,
            "related_advice_id": d.related_advice_id,
            "reviewed": bool(d.reviewed),
            "created_at": d.created_at,
        }
        for d in decisions
    ]


@app.post("/api/decisions")
def create_decision(data: DecisionCreate):
    db = next(get_db())
    
    asset_name = ""
    if data.asset_id:
        asset = db.query(Asset).filter(Asset.id == data.asset_id).first()
        if asset:
            asset_name = asset.name
    
    d = InvestmentDecision(
        decision_type=data.decision_type,
        asset_id=data.asset_id,
        asset_name=asset_name,
        amount=data.amount,
        decision_date=data.decision_date or datetime.date.today().isoformat(),
        reason=data.reason,
    )
    db.add(d)
    db.commit()
    db.refresh(d)
    log.info(f"决策记录: {d.decision_type} {asset_name}")
    return {"id": d.id, "message": "决策已记录"}


# ── Reviews ─────────────────────────────────────────────

@app.get("/api/reviews")
def list_reviews():
    db = next(get_db())
    reviews = db.query(Review).order_by(Review.id.desc()).all()
    pending = (
        db.query(InvestmentDecision)
        .filter(InvestmentDecision.reviewed == 0)
        .order_by(InvestmentDecision.id.desc())
        .all()
    )
    return {
        "reviews": [
            {
                "id": r.id,
                "decision_id": r.decision_id,
                "conclusion": r.conclusion,
                "advice_helpful": r.advice_helpful,
                "created_at": r.created_at,
            }
            for r in reviews
        ],
        "pending": [
            {
                "id": d.id,
                "decision_type": d.decision_type,
                "asset_name": d.asset_name,
                "decision_date": d.decision_date,
            }
            for d in pending
        ],
    }


@app.post("/api/reviews")
def create_review(data: ReviewCreate):
    db = next(get_db())
    
    decision = db.query(InvestmentDecision).filter(InvestmentDecision.id == data.decision_id).first()
    if not decision:
        raise HTTPException(404, "决策记录不存在")
    
    r = Review(
        decision_id=data.decision_id,
        conclusion=data.conclusion,
        advice_helpful=data.advice_helpful,
    )
    db.add(r)
    
    decision.reviewed = 1
    db.commit()
    db.refresh(r)
    
    # Save to memory if requested
    if data.save_to_memory and data.conclusion.strip():
        mem = MemoryItem(
            memory_type="投资经验",
            content=data.conclusion.strip(),
            source_review_id=r.id,
        )
        db.add(mem)
        db.commit()
        log.info(f"已写入长期记忆: {data.conclusion[:50]}…")
    
    log.info(f"复盘完成: 决策 #{data.decision_id}")
    return {"id": r.id, "message": "复盘已保存", "memory_saved": data.save_to_memory}


# ── Memory ──────────────────────────────────────────────

@app.get("/api/memories")
def list_memories():
    db = next(get_db())
    items = db.query(MemoryItem).order_by(MemoryItem.id.desc()).all()
    return [
        {
            "id": m.id,
            "memory_type": m.memory_type,
            "content": m.content,
            "created_at": m.created_at,
        }
        for m in items
    ]


# ── Settings ────────────────────────────────────────────

@app.get("/api/settings")
def get_settings():
    db = next(get_db())
    profile = get_or_create_profile(db)
    return {
        "risk_profile": profile.risk_profile,
        "investment_goal": profile.investment_goal,
        "investment_term": profile.investment_term,
        "experience": profile.experience,
        "ai_provider": get_setting(db, "ai_provider", "deepseek"),
        "api_key": get_setting(db, "api_key", ""),
        "model": get_setting(db, "model", "deepseek-chat"),
        "base_url": get_setting(db, "base_url", "https://api.deepseek.com/v1"),
    }


@app.put("/api/settings/profile")
def update_profile(data: ProfileUpdate):
    db = next(get_db())
    profile = get_or_create_profile(db)
    updates = {k: v for k, v in data.model_dump().items() if v is not None}
    for k, v in updates.items():
        setattr(profile, k, v)
    db.commit()
    return {"message": "用户画像已更新"}


@app.put("/api/settings/ai")
def update_ai_config(data: AIConfigUpdate):
    db = next(get_db())
    updates = {k: v for k, v in data.model_dump().items() if v is not None}
    for k, v in updates.items():
        set_setting(db, k, v)
    return {"message": "AI 配置已更新"}


@app.post("/api/ai/test")
def test_ai_connection(data: AITestInput):
    """Test the AI API connection with provided or saved config."""
    db = next(get_db())
    api_key = data.api_key or get_setting(db, "api_key", "")
    model = data.model or get_setting(db, "model", "deepseek-chat")
    base_url = data.base_url or get_setting(db, "base_url", "https://api.deepseek.com/v1")
    
    if not api_key:
        raise HTTPException(400, "请提供 API Key")
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    
    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": "简单回复：连接测试成功。"}
        ],
        "max_tokens": 50,
    }
    
    try:
        resp = httpx.post(
            f"{base_url.rstrip('/')}/chat/completions",
            headers=headers,
            json=payload,
            timeout=15.0,
        )
        resp.raise_for_status()
        return {"message": f"连接成功 ({model})", "status": "ok"}
    except httpx.HTTPStatusError as e:
        raise HTTPException(502, f"API 返回错误 ({e.response.status_code}): {e.response.text[:150]}")
    except httpx.TimeoutException:
        raise HTTPException(504, "连接超时，请检查 API 地址")
    except Exception as e:
        raise HTTPException(500, f"连接失败: {str(e)[:150]}")


# ══════════════════════════════════════════════════════════
#  Entry Point
# ══════════════════════════════════════════════════════════

if __name__ == "__main__":
    import uvicorn
    requested_port = int(os.environ.get("PORT", "8000"))
    RUN_PORT = find_available_port(requested_port, RUN_HOST)
    if RUN_PORT != requested_port:
        print(f"提示：端口 {requested_port} 已被占用，已自动切换到 {RUN_PORT}。")
    print("╔════════════════════════════════════════════╗")
    print("║     本地 AI 投资管家  v0.1.0 (MVP)        ║")
    print("║    Local AI Investment Agent              ║")
    print("╠════════════════════════════════════════════╣")
    print(f"║  数据库: {DB_PATH / 'app.db'}  ")
    print(f"║  访问地址: http://localhost:{RUN_PORT:<5}          ║")
    print("╚════════════════════════════════════════════╝")
    uvicorn.run(app, host=RUN_HOST, port=RUN_PORT, log_level="info")
