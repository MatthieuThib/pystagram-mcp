from typing import Any

from pystagram.components.fields import MediaFields

from pystagram_mcp.toolbox import Toolbox
from pystagram_mcp.tools.types import Cursor, Id, Limit

LIST_FIELDS: list[str | MediaFields] = [
    MediaFields.ID, MediaFields.CAPTION, MediaFields.MEDIA_TYPE, MediaFields.MEDIA_PRODUCT_TYPE,
    MediaFields.PERMALINK, MediaFields.TIMESTAMP, MediaFields.LIKE_COUNT, MediaFields.COMMENTS_COUNT,
]
TAGGED_FIELDS: list[str | MediaFields] = [
    MediaFields.ID, MediaFields.USERNAME, MediaFields.CAPTION, MediaFields.MEDIA_TYPE, MediaFields.PERMALINK,
    MediaFields.TIMESTAMP, MediaFields.LIKE_COUNT, MediaFields.COMMENTS_COUNT,
]
DETAIL_FIELDS: list[str | MediaFields] = [
    *LIST_FIELDS, MediaFields.USERNAME, MediaFields.ALT_TEXT, MediaFields.IS_COMMENT_ENABLED,
    MediaFields.MEDIA_URL, MediaFields.THUMBNAIL_URL,
    "children{id,media_type,media_url,thumbnail_url}",
]


def register(toolbox: Toolbox) -> None:
    @toolbox.tool()
    def list_media(limit: Limit = 25, after: Cursor = None) -> dict[str, Any]:
        """ List the posts and reels of the user, most recent first. Stories are not included."""
        return toolbox.client.user.media.get(fields=LIST_FIELDS, limit=limit, after=after).data

    @toolbox.tool()
    def get_media(media_id: Id) -> dict[str, Any]:
        """ Get the details of a media: caption, counts, file URL, and the items of a carousel."""
        return toolbox.client.media.get(media_id, fields=DETAIL_FIELDS).data

    @toolbox.tool()
    def list_stories(limit: Limit = 25, after: Cursor = None) -> dict[str, Any]:
        """ List the stories of the user which are currently online."""
        return toolbox.client.user.stories.get(fields=LIST_FIELDS, limit=limit, after=after).data

    @toolbox.tool()
    def list_tagged_media(limit: Limit = 25, after: Cursor = None) -> dict[str, Any]:
        """ List the media of other accounts in which the user is tagged."""
        return toolbox.client.user.tags.get(fields=TAGGED_FIELDS, limit=limit, after=after).data
