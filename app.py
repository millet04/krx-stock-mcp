"""ASGI entry point for Streamable HTTP deployments.

Run with, for example:

    uvicorn app:app --host 127.0.0.1 --port 8000 --workers 4
"""

from types import SimpleNamespace
import os

from main import Config, load_config
from src.server import KrxStockServer


def create_app():
    args = SimpleNamespace(
        config=os.getenv("KRX_CONFIG", "config.toml"),
        server_name=os.getenv("KRX_SERVER_NAME"),
        transport="streamable-http",
        host=os.getenv("KRX_HOST"),
        port=int(os.environ["KRX_PORT"]) if os.getenv("KRX_PORT") else None,
        path=os.getenv("KRX_PATH"),
    )
    config: Config = load_config(args)
    server = KrxStockServer(config)
    return server.mcp.http_app(path=config.path)


app = create_app()
