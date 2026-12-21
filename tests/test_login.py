import stat
import time
from urllib.parse import parse_qs, urlsplit

import pytest

from pystagram_mcp.cli import main
from pystagram_mcp.config import ConfigError, load_config
from pystagram_mcp.credentials import Credentials, CredentialsStore
from pystagram_mcp.login import LoginError, login, read_code

DAY = 24 * 60 * 60


def save(directory, *, flow="instagram", age=2, remaining=5):
    now = time.time()
    CredentialsStore(directory).save(Credentials(flow, "old", "42", now - age * DAY, now + remaining * DAY))


@pytest.mark.parametrize(("flow", "replies"), [
    ("instagram", [{"access_token": "short"}, {"access_token": "long", "expires_in": 100}, {"user_id": "42"}]),
    ("facebook", [{"access_token": "short"}, {"access_token": "long", "expires_in": 100},
                  {"data": [{"instagram_business_account": {"id": "42"}}]}]),
    ("unified", [{"access_token": "long", "expires_in": 100}, {"data": [{"id": "42"}]}]),
])
def test_login(api, tmp_path, monkeypatch, capsys, flow, replies):
    monkeypatch.setenv("PYSTAGRAM_APP_SECRET", "app-secret")
    for reply in [*replies, {"username": "me"}]:
        api.reply(reply)

    def ask(_prompt):
        url = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("https://"))
        params = parse_qs(urlsplit(url).query)
        assert params["redirect_uri"] == ["https://localhost/"]
        return f"https://localhost/?code=abc&state={params['state'][0]}#_"

    credentials, username = login(load_config(), flow, app_id="1", config_id="2", browser=False, ask=ask)
    store = CredentialsStore(tmp_path)
    assert username == "me"
    assert store.load() == credentials
    assert (credentials.access_token, credentials.user_id) == ("long", "42")
    assert stat.S_IMODE(store.path.stat().st_mode) == 0o600
    assert "app-secret" not in store.path.read_text()
    assert "long" not in repr(credentials)


@pytest.mark.parametrize("url", [
    "https://localhost/?code=abc&state=other",
    "https://localhost/?code=abc",
    "https://localhost/?state=good",
    "https://localhost/?error=access_denied&state=good",
    "abc",
])
def test_invalid_callback(url):
    with pytest.raises(LoginError):
        read_code(url, "good")


def test_login_requires_app_id():
    with pytest.raises(ConfigError, match="--app-id"):
        login(load_config(), "instagram")


def test_refresh(api, serve, tmp_path):
    save(tmp_path)
    api.reply({"access_token": "new", "expires_in": 60 * DAY})
    server = serve(None)
    assert not server.call("get_account").is_error
    assert api.last()[2]["access_token"] == "new"
    assert CredentialsStore(tmp_path).load().access_token == "new"
    server.call("get_account")
    assert len(api.sent) == 3


@pytest.mark.parametrize("login_state", [{"age": 0}, {"remaining": 30}, {"flow": "facebook"}, {"flow": "unified"}])
def test_no_refresh(api, serve, tmp_path, login_state):
    save(tmp_path, **login_state)
    assert not serve(None).call("get_account").is_error
    assert len(api.sent) == 1


def test_failed_refresh_keeps_token(api, serve, tmp_path):
    save(tmp_path)
    api.reply({"error": {"message": "Oops", "code": 1}}, 500)
    server = serve(None)
    result = server.call("get_account")
    assert not result.is_error
    assert "login" in result.structured_content["login_warning"]
    assert api.last()[2]["access_token"] == "old"
    server.call("get_account")
    assert len(api.sent) == 3


def test_expired(api, serve, tmp_path):
    save(tmp_path, remaining=-1)
    result = serve(None).call("get_account")
    assert result.is_error and "expired" in result.content[0].text
    assert not api.sent


def test_login_while_running(api, serve, tmp_path):
    server = serve(None)
    result = server.call("get_account")
    assert result.is_error and "pystagram-mcp login" in result.content[0].text
    save(tmp_path, remaining=30)
    assert not server.call("get_account").is_error


def test_corrupted_file(serve, tmp_path):
    (tmp_path / "credentials.json").write_text('{"access_token": "SECRET"')
    result = serve(None).call("get_account")
    assert result.is_error and "SECRET" not in result.content[0].text


@pytest.mark.parametrize("env", [
    {"PYSTAGRAM_ACCESS_TOKEN": "a"},
    {"PYSTAGRAM_HOST": "twitter"},
    {"PYSTAGRAM_USER_ID": "nasa"},
    {"PYSTAGRAM_READ_ONLY": "ture"},
])
def test_invalid_config(env):
    with pytest.raises(ConfigError):
        load_config(env)


def test_commands(tmp_path, capsys):
    save(tmp_path)
    for command, code, text in (("status", 0, "instagram"), ("logout", 0, "Logged out"), ("status", 1, "Not logged in")):
        with pytest.raises(SystemExit) as exit_info:
            main([command])
        assert exit_info.value.code == code
        assert text in capsys.readouterr().out
