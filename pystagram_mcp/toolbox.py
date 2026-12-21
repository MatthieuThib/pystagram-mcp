from collections.abc import Callable
from functools import wraps
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations
from pystagram import AccessTokenFlow, ApiHost, PystagramClient
from pystagram.helpers.errors import PystagramApiError

from pystagram_mcp.results import clean_result, describe_error, redact
from pystagram_mcp.session import NotLoggedInError, Session


class Toolbox:
    """ Registers the tools allowed by the settings, and cleans everything they return."""

    def __init__(self, server: MCPServer, session: Session, read_only: bool) -> None:
        self.session = session
        self._server = server
        self._read_only = read_only
        # Without a token yet, every tool is registered: the user may log in while the server runs.
        self._instagram_login = session.host is ApiHost.INSTAGRAM

    @property
    def client(self) -> PystagramClient[AccessTokenFlow]:
        """ A client ready to send requests."""
        return self.session.client()

    def tool[**P](
        self, *, write: bool = False, destructive: bool = False, idempotent: bool = False, facebook_only: bool = False
    ) -> Callable[[Callable[P, Any]], Callable[P, dict[str, Any]]]:
        """ Register a function returning the data of an answer of the API.

        :param write: Whether the tool changes the account, in which case it is left out in read-only mode.
        :param destructive: Whether clients should ask for a confirmation: the effect cannot be undone.
        :param idempotent: Whether repeating a write has no further effect.
        :param facebook_only: Whether the tool is not available with Instagram Login.
        """
        annotations = ToolAnnotations(
            read_only_hint=not write,
            destructive_hint=destructive,
            idempotent_hint=idempotent or not write,
            open_world_hint=True,
        )

        def decorator(func: Callable[P, Any]) -> Callable[P, dict[str, Any]]:
            @wraps(func)
            def wrapper(*args: P.args, **kwargs: P.kwargs) -> dict[str, Any]:
                # Causes are dropped, as the SDK may log them and they may hold the access token.
                try:
                    return clean_result(func(*args, **kwargs), self.session.token)
                except NotLoggedInError as err:
                    raise ToolError(str(err)) from None
                except PystagramApiError as err:
                    raise ToolError(describe_error(err, self.session.token)) from None
                except ValueError as err:
                    # Invalid combination of parameters, rejected by pystagram.
                    raise ToolError(redact(str(err), self.session.token)) from None

            if not (write and self._read_only) and not (facebook_only and self._instagram_login):
                self._server.tool(annotations=annotations)(wrapper)
            return wrapper

        return decorator
