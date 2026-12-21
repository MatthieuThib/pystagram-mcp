import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from pystagram import ApiHost

HOSTS = {"facebook": ApiHost.FACEBOOK, "instagram": ApiHost.INSTAGRAM}


class ConfigError(Exception):
    """ The environment variables are missing or invalid."""


@dataclass(frozen=True)
class Config:
    """ Settings read from the environment."""
    config_dir: Path
    access_token: str | None = field(default=None, repr=False)
    host: ApiHost | None = None
    user_id: str | None = None
    read_only: bool = False


def _flag(name: str, value: str | None) -> bool:
    if value is None or value.lower() in ("0", "false", "no", "off"):
        return False
    if value.lower() in ("1", "true", "yes", "on"):
        return True
    # A typo must not silently enable the tools which write.
    raise ConfigError(f"{name} should be true or false.")


def load_config(env: Mapping[str, str] | None = None) -> Config:
    """ Read the settings, an empty variable being the same as a missing one."""
    values = {key: value.strip() for key, value in (os.environ if env is None else env).items() if value.strip()}
    access_token = values.get("PYSTAGRAM_ACCESS_TOKEN")
    host_name = values.get("PYSTAGRAM_HOST")
    if host_name is not None and host_name.lower() not in HOSTS:
        raise ConfigError("PYSTAGRAM_HOST should be `facebook` or `instagram`.")
    if access_token and host_name is None:
        raise ConfigError(
            "PYSTAGRAM_ACCESS_TOKEN requires PYSTAGRAM_HOST: `instagram` for the tokens of Instagram Login, "
            "`facebook` for those of Facebook Login and Unified Login."
        )
    user_id = values.get("PYSTAGRAM_USER_ID")
    if user_id is not None and not user_id.isdecimal():
        raise ConfigError("PYSTAGRAM_USER_ID should be the numeric ID of the account, not its username.")
    directory = values.get("PYSTAGRAM_CONFIG_DIR")
    return Config(
        config_dir=Path(directory).expanduser() if directory else Path.home() / ".config" / "pystagram-mcp",
        access_token=access_token,
        host=HOSTS[host_name.lower()] if host_name else None,
        user_id=user_id,
        read_only=_flag("PYSTAGRAM_READ_ONLY", values.get("PYSTAGRAM_READ_ONLY")),
    )
