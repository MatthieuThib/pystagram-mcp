from typing import Any

from pystagram.components.fields import PublishingLimitFields, UserFields

from pystagram_mcp.toolbox import Toolbox

ACCOUNT_FIELDS: list[str | UserFields] = [
    UserFields.ID, UserFields.USERNAME, UserFields.NAME, UserFields.BIOGRAPHY, UserFields.WEBSITE,
    UserFields.FOLLOWERS_COUNT, UserFields.FOLLOWS_COUNT, UserFields.MEDIA_COUNT, UserFields.PROFILE_PICTURE_URL,
]


def register(toolbox: Toolbox) -> None:
    @toolbox.tool()
    def get_account() -> dict[str, Any]:
        """ Get the profile of the user's account: username, biography, followers and media counts."""
        data = toolbox.client.user.get(fields=ACCOUNT_FIELDS).data
        warning = toolbox.session.login_warning()
        return {**data, "login_warning": warning} if warning else data

    @toolbox.tool()
    def get_publishing_limit() -> dict[str, Any]:
        """ Get how many posts were published through the API over the current period, and the maximum allowed."""
        return toolbox.client.user.content_publishing_limit.get(
            fields=[PublishingLimitFields.QUOTA_USAGE, PublishingLimitFields.CONFIG]
        ).data
