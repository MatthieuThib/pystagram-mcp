import asyncio
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

import pytest
import requests
from mcp import Client

from pystagram_mcp.config import load_config
from pystagram_mcp.server import create_server

TOKEN = "SECRET|token/1"


class FakeApi:
    """ Replaces the network, keeping the requests exactly as they would be sent."""

    def __init__(self) -> None:
        self.sent: list[requests.PreparedRequest] = []
        self._responses: list[tuple[int, Any] | Exception] = []

    def reply(self, payload: Any, status: int = 200) -> None:
        self._responses.append(payload if isinstance(payload, Exception) else (status, payload))

    def request(self, method: str, url: str, timeout: float | None = None, **kwargs: Any) -> requests.Response:
        prepared = requests.Request(method=method, url=url, **kwargs).prepare()
        self.sent.append(prepared)
        reply = self._responses.pop(0) if self._responses else (200, {"id": "1"})
        if isinstance(reply, Exception):
            raise reply
        response = requests.Response()
        response.status_code, payload = reply
        response.url = prepared.url or ""
        response._content = json.dumps(payload).encode()
        return response

    def last(self) -> tuple[str, str, dict[str, str]]:
        """ Method, path and parameters of the last request."""
        sent = self.sent[-1]
        url = urlsplit(str(sent.url))
        params = dict(parse_qsl(url.query)) | (dict(parse_qsl(sent.body)) if isinstance(sent.body, str) else {})
        return str(sent.method), url.path, params


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> FakeApi:
    fake = FakeApi()
    monkeypatch.setattr("pystagram.helpers.api_client.base_api_client.request", fake.request)
    return fake


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """ Never read the settings nor the login of the developer."""
    for name in ("ACCESS_TOKEN", "HOST", "USER_ID", "READ_ONLY", "APP_ID", "APP_SECRET", "CONFIG_ID", "REDIRECT_URI"):
        monkeypatch.delenv(f"PYSTAGRAM_{name}", raising=False)
    monkeypatch.setenv("PYSTAGRAM_CONFIG_DIR", str(tmp_path))


class Server:
    """ Calls a server through the protocol, in memory."""

    def __init__(self, env: dict[str, str]) -> None:
        self.server = create_server(load_config(env))

    def tools(self) -> dict[str, Any]:
        async def run() -> Any:
            async with Client(self.server) as client:
                return (await client.list_tools()).tools
        return {tool.name: tool for tool in asyncio.run(run())}

    def call(self, name: str, **arguments: Any) -> Any:
        async def run() -> Any:
            async with Client(self.server) as client:
                return await client.call_tool(name, arguments)
        return asyncio.run(run())


@pytest.fixture
def serve(tmp_path: Path) -> Callable[..., Server]:
    def build(host: str | None = "facebook", **env: str) -> Server:
        base = {"PYSTAGRAM_CONFIG_DIR": str(tmp_path)}
        if host:
            base |= {"PYSTAGRAM_ACCESS_TOKEN": TOKEN, "PYSTAGRAM_HOST": host, "PYSTAGRAM_USER_ID": "42"}
        return Server(base | env)
    return build
