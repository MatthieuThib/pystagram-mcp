import argparse
import sys
from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime

from pystagram.helpers.errors import PystagramApiError

from pystagram_mcp import __version__
from pystagram_mcp.config import Config, ConfigError, load_config
from pystagram_mcp.credentials import FLOW_HOSTS, CredentialsError, CredentialsStore
from pystagram_mcp.login import LoginError, login
from pystagram_mcp.results import describe_error
from pystagram_mcp.server import create_server


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pystagram-mcp", description="MCP server for an Instagram professional account.")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--read-only", action="store_true", help="leave out the tools which change the account")
    commands = parser.add_subparsers(dest="command", title="commands")
    serve = commands.add_parser("serve", help="run the server on stdio (default)")
    connect = commands.add_parser("login", help="log in to Instagram and save the access token")
    for command in (serve, connect):
        # SUPPRESS keeps the value given before the command.
        command.add_argument("--read-only", action="store_true", default=argparse.SUPPRESS)
    connect.add_argument("--flow", choices=sorted(FLOW_HOSTS), required=True, help="the login set up in the Meta app")
    connect.add_argument("--app-id", help="defaults to PYSTAGRAM_APP_ID")
    connect.add_argument("--config-id", help="only with unified, defaults to PYSTAGRAM_CONFIG_ID")
    connect.add_argument("--redirect-uri", help="defaults to PYSTAGRAM_REDIRECT_URI, then https://localhost/")
    connect.add_argument("--no-browser", action="store_true", help="only print the URL of the login page")
    commands.add_parser("status", help="show the saved login")
    commands.add_parser("logout", help="delete the saved access token")
    return parser


def _date(timestamp: float | None) -> str:
    return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d") if timestamp else "unknown"


def _status(config: Config) -> int:
    if config.access_token and config.host:
        print(f"Using PYSTAGRAM_ACCESS_TOKEN on {config.host.value}, saved logins are ignored.")
        return 0
    credentials = CredentialsStore(config.config_dir).load()
    if credentials is None:
        print("Not logged in.")
        return 1
    print(f"Logged in with {credentials.flow}, account {credentials.user_id}, token expiry: {_date(credentials.expires_at)}.")
    return 0


def _run(args: argparse.Namespace) -> int:
    config = load_config()
    if args.command == "login":
        credentials, username = login(
            config, args.flow, app_id=args.app_id, config_id=args.config_id, redirect_uri=args.redirect_uri,
            read_only=args.read_only or config.read_only, browser=not args.no_browser,
        )
        print(f"\nLogged in as {username or credentials.user_id}, token expiry: {_date(credentials.expires_at)}.")
        if config.access_token:
            print("PYSTAGRAM_ACCESS_TOKEN is set and takes precedence, unset it to use this login.")
        return 0
    if args.command == "status":
        return _status(config)
    if args.command == "logout":
        print("Logged out." if CredentialsStore(config.config_dir).delete() else "Not logged in.")
        print("To revoke the access itself, remove the app from the settings of your Instagram or Facebook account.")
        return 0
    create_server(replace(config, read_only=config.read_only or args.read_only)).run()
    return 0


def main(argv: Sequence[str] | None = None) -> None:
    """ Entry point of the `pystagram-mcp` command."""
    args = _parser().parse_args(argv)
    try:
        sys.exit(_run(args))
    except PystagramApiError as err:
        message = describe_error(err, None)
    except (ConfigError, CredentialsError, LoginError) as err:
        message = str(err)
    except OSError as err:
        message = f"{err.filename or ''} {err.strerror or err}".strip()
    except (KeyboardInterrupt, EOFError):
        message = "Cancelled."
    print(message, file=sys.stderr)
    sys.exit(1)
