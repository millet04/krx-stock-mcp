from __future__ import annotations

import argparse
import asyncio
import tomllib
from dataclasses import dataclass, fields
from pathlib import Path

from src.server import KrxStockServer
from src.settings import ApiSettings


@dataclass
class Config:
    server_name: str = "krx-stock-mcp"
    transport: str = "stdio"
    host: str = "127.0.0.1"
    port: int = 8000
    path: str = "/mcp"
    api: ApiSettings = ApiSettings()


def load_config(args: argparse.Namespace) -> Config:
    values: dict[str, object] = {}
    api_values: dict[str, object] = {}
    config_path = Path(args.config)
    if config_path.exists():
        with config_path.open("rb") as config_file:
            loaded = tomllib.load(config_file)
            values.update(loaded.get("server", {}))
            api_values.update(loaded.get("api", {}))

    for key, value in vars(args).items():
        if key != "config" and value is not None:
            values[key] = value

    api_values.setdefault("api_key", None)
    if api_values["api_key"] is None:
        api_values.pop("api_key")
    values["api"] = ApiSettings.from_values(api_values)
    valid_fields = {field.name for field in fields(Config)}
    return Config(**{key: value for key, value in values.items() if key in valid_fields})


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="KRX Stock MCP Server")
    parser.add_argument("--config", default="config.toml")
    parser.add_argument("--server-name", dest="server_name")
    parser.add_argument("--transport", choices=["stdio", "streamable-http"])
    parser.add_argument("--host")
    parser.add_argument("--port", type=int)
    parser.add_argument("--path")
    return parser.parse_args()


def main() -> None:
    config = load_config(parse_args())
    server = KrxStockServer(config)
    kwargs = {"transport": config.transport}
    if config.transport == "streamable-http":
        kwargs.update(host=config.host, port=config.port, path=config.path)
    asyncio.run(server.run_server(kwargs))


if __name__ == "__main__":
    main()
