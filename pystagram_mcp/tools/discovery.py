from typing import Annotated, Any, Literal

from pydantic import Field
from pystagram.components.fields import MediaFields, UserFields

from pystagram_mcp.toolbox import Toolbox
from pystagram_mcp.tools.types import Cursor, Id, Limit, Username

PROFILE_FIELDS: list[str | UserFields] = [
    UserFields.ID, UserFields.USERNAME, UserFields.NAME, UserFields.BIOGRAPHY, UserFields.WEBSITE,
    UserFields.FOLLOWERS_COUNT, UserFields.FOLLOWS_COUNT, UserFields.MEDIA_COUNT,
]
RECENT_MEDIA_FIELDS = "id,caption,media_type,permalink,timestamp,like_count,comments_count"
# The only fields available on the media of a hashtag, which do not tell their author.
HASHTAG_MEDIA_FIELDS: list[str | MediaFields] = [
    MediaFields.ID, MediaFields.CAPTION, MediaFields.MEDIA_TYPE, MediaFields.PERMALINK,
    MediaFields.TIMESTAMP, MediaFields.LIKE_COUNT, MediaFields.COMMENTS_COUNT,
]


def register(toolbox: Toolbox) -> None:
    @toolbox.tool(facebook_only=True)
    def discover_account(
        username: Username,
        recent_media: Annotated[int, Field(ge=0, le=50, description="Number of recent media to include")] = 10,
    ) -> dict[str, Any]:
        """ Get the public profile and recent media of another professional account."""
        fields = list(PROFILE_FIELDS)
        if recent_media:
            fields.append(f"media.limit({recent_media}){{{RECENT_MEDIA_FIELDS}}}")
        return toolbox.client.user.business_discovery.get(username, fields=fields).data

    @toolbox.tool(facebook_only=True)
    def search_hashtag(
        hashtag: Annotated[str, Field(min_length=1, pattern=r"^#?\w+$", description="A single hashtag, without spaces")],
    ) -> dict[str, Any]:
        """ Get the ID of a hashtag, needed by `list_hashtag_media`. Limited to 30 different hashtags per week."""
        return toolbox.client.hashtag_search.get(hashtag).data

    @toolbox.tool(facebook_only=True)
    def list_hashtag_media(
        hashtag_id: Id,
        order: Annotated[Literal["top", "recent"], Field(description="`recent` covers the last 24 hours")] = "top",
        limit: Annotated[int, Field(ge=1, le=50)] = 25,
        after: Cursor = None,
    ) -> dict[str, Any]:
        """ List public media using a hashtag."""
        hashtag = toolbox.client.hashtag
        node = hashtag.top_media if order == "top" else hashtag.recent_media
        return node.get(hashtag_id, fields=HASHTAG_MEDIA_FIELDS, limit=limit, after=after).data
