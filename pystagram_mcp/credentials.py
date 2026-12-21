import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from pystagram import ApiHost

FLOW_HOSTS = {
    "facebook": ApiHost.FACEBOOK,
    "instagram": ApiHost.INSTAGRAM,
    "unified": ApiHost.UNIFIED,
}


class CredentialsError(Exception):
    """ The credentials file cannot be read."""


@dataclass(frozen=True)
class Credentials:
    """ Access token obtained with `pystagram-mcp login`. The app secret is never part of it."""
    flow: str
    access_token: str = field(repr=False)
    user_id: str
    obtained_at: float
    expires_at: float | None = None

    @property
    def host(self) -> ApiHost:
        """ The host accepting the access token."""
        return FLOW_HOSTS[self.flow]


class CredentialsStore:
    """ File holding the access token, readable by its owner only."""

    def __init__(self, directory: Path) -> None:
        self.path = directory / "credentials.json"

    def load(self) -> Credentials | None:
        """ Read the credentials, None if the user is not logged in."""
        try:
            credentials = Credentials(**json.loads(self.path.read_text(encoding="utf-8")))
            _ = credentials.host
        except FileNotFoundError:
            return None
        except (OSError, ValueError, TypeError, KeyError):
            # The cause is left out, as it may quote the content of the file.
            raise CredentialsError(f"{self.path} cannot be read, run `pystagram-mcp login` again.") from None
        return credentials

    def save(self, credentials: Credentials) -> None:
        """ Replace the file at once, so that a running server never reads half of it."""
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Created with permissions 0600.
        descriptor, temporary = tempfile.mkstemp(dir=self.path.parent, prefix=".credentials-")
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                json.dump(asdict(credentials), file)
            os.replace(temporary, self.path)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise

    def delete(self) -> bool:
        """ Remove the file, and return whether there was one."""
        try:
            self.path.unlink()
        except FileNotFoundError:
            return False
        return True
