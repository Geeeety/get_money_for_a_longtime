"""
本地 AI 投资管家 - MVP 后端启动入口
=================================

启动方式：
    pip install -r requirments.txt
    python main.py

然后打开 http://localhost:8000
"""

import os
import uvicorn
from app.config import DEFAULT_PORT, RUN_HOST
from app.application import app, set_runtime_port
from app.services.server import find_available_port


if __name__ == "__main__":
    requested_port = int(os.environ.get("PORT", str(DEFAULT_PORT)))
    run_port = find_available_port(requested_port, RUN_HOST)
    set_runtime_port(run_port)
    if run_port != requested_port:
        print(f"提示：端口 {requested_port} 已被占用，已自动切换到 {run_port}。")
    print("╔════════════════════════════════════════════╗")
    print("║       本地 AI 投资管家  v0.1.0 (MVP)       ║")
    print("║         Local AI Investment Agent          ║")
    print("╚════════════════════════════════════════════╝")
    print(f"访问地址: http://localhost:{run_port:<5}")
    uvicorn.run(app, host=RUN_HOST, port=run_port, log_level="info")
