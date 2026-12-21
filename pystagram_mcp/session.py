import logging
import threading
import time
from dataclasses import replace

from pystagram import AccessTokenFlow, ApiHost, InstagramLoginFlow, PystagramClient
from pystagram.helpers.errors import PystagramApiError

from pystagram_mcp.config import Config
from pystagram_mcp.credentials import Credentials, CredentialsError, CredentialsStore

logger = logging.getLogger(__name__)

DAY = 24 * 60 * 60
REFRESH_MIN_AGE = DAY
""" Instagram rejects the refresh of younger tokens."""
REFRESH_BEFORE = 10 * DAY
REFRESH_RETRY = 60 * 60
WARN_BEFORE = 7 * DAY


class NotLoggedInError(Exception):
    """ There is no usable access token."""


def refresh_credentials(credentials: Credentials, now: float) -> Credentials:
    """ Extend an access token obtained with Instagram Login."""
    # The app ID and secret are not used to refresh a token.
    client = PystagramClient(InstagramLoginFlow("", ""), access_token=credentials.access_token)
    token = client.refresh_token()
    return replace(
        credentials,
        access_token=token.access_token,
        obtained_at=now,
        expires_at=now + token.expires_in if token.expires_in else None,
    )


class Session:
    """ Gives the tools a client with a valid access token. Tools run in threads, hence the lock."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self.store = CredentialsStore(config.config_dir)
        self._lock = threading.Lock()
        self._client: PystagramClient[AccessTokenFlow] | None = None
        self._stored: Credentials | None = None
        self._current: Credentials | None = None
        self._last_refresh = float("-inf")

    @property
    def host(self) -> ApiHost | None:
        """ The host of the access token, None if there is no token yet."""
        if self.config.access_token:
            return self.config.host
        try:
            credentials = self.store.load()
        except CredentialsError:
            return None
        return credentials.host if credentials else None

    @property
    def token(self) -> str | None:
        """ The access token in use, to remove it from outputs."""
        return self._client._access_token if self._client else self.config.access_token

    def client(self) -> PystagramClient[AccessTokenFlow]:
        """ Return a client ready to send requests.

        :raises NotLoggedInError: There is no access token, or it is expired.
        """
        with self._lock:
            if self.config.access_token and self.config.host:
                if self._client is None:
                    self._client = self._build(self.config.access_token, self.config.host, self.config.user_id)
                return self._client
            return self._client_from_file()

    def login_warning(self) -> str | None:
        """ Tell that the user must log in again soon."""
        credentials = self._current
        if credentials is None or credentials.expires_at is None:
            return None
        remaining = credentials.expires_at - time.time()
        if remaining > WARN_BEFORE:
            return None
        return f"The access token expires in {max(0, int(remaining // DAY))} day(s), run `pystagram-mcp login` again."

    def _client_from_file(self) -> PystagramClient[AccessTokenFlow]:
        # Read on every call, so that a login is taken into account without restarting the server.
        try:
            stored = self.store.load()
        except CredentialsError as err:
            raise NotLoggedInError(str(err)) from None
        if stored is None:
            self._client = self._stored = self._current = None
            raise NotLoggedInError(
                "Not logged in. Ask the user to run `pystagram-mcp login` in a terminal, "
                "or to set PYSTAGRAM_ACCESS_TOKEN and PYSTAGRAM_HOST."
            )
        if stored != self._stored or self._current is None:
            self._stored = self._current = stored
            self._client = None
            self._last_refresh = float("-inf")
        self._refresh_if_needed(self._current)
        current = self._current
        if current.expires_at is not None and current.expires_at <= time.time():
            raise NotLoggedInError("The access token is expired. Ask the user to run `pystagram-mcp login` again.")
        if self._client is None:
            self._client = self._build(current.access_token, current.host, self.config.user_id or current.user_id)
        return self._client

    def _refresh_if_needed(self, credentials: Credentials) -> None:
        now = time.time()
        if credentials.host is not ApiHost.INSTAGRAM or credentials.expires_at is None:
            return
        if not now < credentials.expires_at < now + REFRESH_BEFORE or now - credentials.obtained_at < REFRESH_MIN_AGE:
            return
        if now - self._last_refresh < REFRESH_RETRY:
            return
        self._last_refresh = now
        try:
            refreshed = refresh_credentials(credentials, now)
        except PystagramApiError as err:
            # The message is left out, as it may hold the URL of the request, thus the token.
            logger.warning("The access token could not be refreshed (%s), it is still valid.", type(err).__name__)
            return
        self._current = refreshed
        self._client = None
        try:
            self.store.save(refreshed)
            self._stored = refreshed
        except OSError as err:
            logger.warning("The refreshed access token could not be saved: %s", err.strerror)

    @staticmethod
    def _build(access_token: str, host: ApiHost, user_id: str | None) -> PystagramClient[AccessTokenFlow]:
        client = PystagramClient(AccessTokenFlow(access_token, host), user_id=user_id)
        # Otherwise paginated endpoints fetch every page, which may be the whole account.
        client.MAX_PAGES = 1
        return client
