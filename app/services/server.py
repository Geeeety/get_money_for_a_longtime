import socket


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

