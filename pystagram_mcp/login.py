import getpass
import hmac
import os
import secrets
import time
import webbrowser
from collections.abc import Callable
from typing import Any
from urllib.parse import parse_qs, urlsplit

from pystagram import FacebookLoginFlow, InstagramLoginFlow, PystagramClient, UnifiedLoginFlow
from pystagram.components.scopes import Scopes
from pystagram.flows import OAuthFlow

from pystagram_mcp.config import Config, ConfigError
from pystagram_mcp.credentials import Credentials, CredentialsStore

try:
    # Without it, terminals cut the pasted URL at 1024 characters.
    import readline  # noqa: F401
except ImportError:
    pass

DEFAULT_REDIRECT_URI = "https://localhost/"

# Instagram requires the permission to manage comments in order to read them.
READ_SCOPES = {
    "facebook": [
        Scopes.INSTAGRAM_BASIC, Scopes.PAGES_SHOW_LIST, Scopes.PAGES_READ_ENGAGEMENT,
        Scopes.INSTAGRAM_MANAGE_COMMENTS, Scopes.INSTAGRAM_MANAGE_INSIGHTS,
    ],
    "instagram": [
        Scopes.INSTAGRAM_BUSINESS_BASIC, Scopes.INSTAGRAM_BUSINESS_MANAGE_COMMENTS,
        Scopes.INSTAGRAM_BUSINESS_MANAGE_INSIGHTS,
    ],
}
WRITE_SCOPES = {
    "facebook": [Scopes.INSTAGRAM_CONTENT_PUBLISH, Scopes.INSTAGRAM_MANAGE_CONTENTS],
    "instagram": [Scopes.INSTAGRAM_BUSINESS_CONTENT_PUBLISH],
}


class LoginError(Exception):
    """ The login could not be completed."""


def read_code(callback_url: str, state: str) -> str:
    """ Extract the authorization code from the URL on which the login ended."""
    params = {key: values[0] for key, values in parse_qs(urlsplit(callback_url.strip()).query).items()}
    if "error" in params:
        raise LoginError(f"Login refused: {params.get('error_description') or params['error']}")
    if not hmac.compare_digest(params.get("state", "").encode(), state.encode()):
        raise LoginError("This URL does not come from this login (invalid `state`), start again.")
    if "code" not in params:
        raise LoginError("There is no authorization code in this URL.")
    return params["code"]


def _setting(value: str | None, name: str) -> str:
    setting = value or os.environ.get(name, "").strip()
    if not setting:
        raise ConfigError(f"Set {name}, or pass --{name.removeprefix('PYSTAGRAM_').lower().replace('_', '-')}.")
    return setting


def login(
    config: Config,
    flow_name: str,
    *,
    app_id: str | None = None,
    config_id: str | None = None,
    redirect_uri: str | None = None,
    read_only: bool = False,
    browser: bool = True,
    ask: Callable[[str], str] = input,
    ask_secret: Callable[[str], str] = getpass.getpass,
) -> tuple[Credentials, str | None]:
    """ Log the user in, and save the access token.

    :return: The credentials, and the username of the account.
    """
    app_id = _setting(app_id, "PYSTAGRAM_APP_ID")
    if flow_name == "unified":
        config_id = _setting(config_id, "PYSTAGRAM_CONFIG_ID")
    redirect_uri = redirect_uri or os.environ.get("PYSTAGRAM_REDIRECT_URI", "").strip() or DEFAULT_REDIRECT_URI
    app_secret = os.environ.get("PYSTAGRAM_APP_SECRET", "").strip() or ask_secret("App secret (hidden): ").strip()
    if not app_secret:
        raise ConfigError("The app secret is required.")

    state = secrets.token_urlsafe(24)
    flow: OAuthFlow
    if flow_name == "unified":
        unified = UnifiedLoginFlow(app_id, app_secret, config_id or "")
        flow, url = unified, unified.authorization_url(redirect_uri, state=state)
    else:
        scopes = READ_SCOPES[flow_name] + ([] if read_only else WRITE_SCOPES[flow_name])
        scoped: Any = (FacebookLoginFlow if flow_name == "facebook" else InstagramLoginFlow)(app_id, app_secret)
        flow, url = scoped, scoped.authorization_url(redirect_uri, scopes=scopes, state=state)

    print(f"\n1. Log in on this page:\n\n{url}\n")
    print(f"2. You are then sent to {redirect_uri}. The page may show an error, which is expected.")
    print("3. Copy its full URL from the address bar right away, as the code it holds expires quickly.\n")
    if browser:
        webbrowser.open(url)
    code = read_code(ask("URL: "), state)

    client = PystagramClient(flow)
    token = client.authenticate(code, redirect_uri)
    now = time.time()
    user_id = config.user_id or client.get_user_id()
    username = client.user.get(user_id, fields=["username"]).data.get("username")
    credentials = Credentials(
        flow=flow_name,
        access_token=token.access_token,
        user_id=user_id,
        obtained_at=now,
        expires_at=now + token.expires_in if token.expires_in else None,
    )
    CredentialsStore(config.config_dir).save(credentials)
    return credentials, username
