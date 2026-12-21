from typing import Annotated, Any

from pydantic import Field
from pystagram.components.fields import CommentFields

from pystagram_mcp.toolbox import Toolbox
from pystagram_mcp.tools.types import Cursor, Id, Limit

type Message = Annotated[str, Field(min_length=1, max_length=2200, description="Text of the comment")]

COMMENT_FIELDS: list[str | CommentFields] = [
    CommentFields.ID, CommentFields.USERNAME, CommentFields.TEXT, CommentFields.TIMESTAMP,
    CommentFields.LIKE_COUNT, CommentFields.HIDDEN,
]


def register(toolbox: Toolbox) -> None:
    @toolbox.tool()
    def list_comments(media_id: Id, limit: Limit = 25, after: Cursor = None) -> dict[str, Any]:
        """ List the top-level comments of a media. Use `list_replies` for their replies."""
        return toolbox.client.media.comments.get(media_id, fields=COMMENT_FIELDS, limit=limit, after=after).data

    @toolbox.tool()
    def list_replies(comment_id: Id, limit: Limit = 25, after: Cursor = None) -> dict[str, Any]:
        """ List the replies to a comment."""
        return toolbox.client.comment.replies.get(comment_id, fields=COMMENT_FIELDS, limit=limit, after=after).data

    @toolbox.tool(write=True)
    def comment_on_media(media_id: Id, message: Message) -> dict[str, Any]:
        """ Publish a comment on a media of the user. It is public."""
        return toolbox.client.media.comments.create(media_id, message).data

    @toolbox.tool(write=True)
    def reply_to_comment(comment_id: Id, message: Message) -> dict[str, Any]:
        """ Publish a reply to a comment. It is public."""
        return toolbox.client.comment.replies.create(comment_id, message).data

    @toolbox.tool(write=True, idempotent=True)
    def hide_comment(comment_id: Id, hide: bool = True) -> dict[str, Any]:
        """ Hide a comment left on a media of the user, or show it again with `hide` set to false."""
        return toolbox.client.comment.update(comment_id, hide=hide).data

    @toolbox.tool(write=True, destructive=True)
    def delete_comment(comment_id: Id) -> dict[str, Any]:
        """ Permanently delete a comment. Prefer `hide_comment`, which can be undone."""
        return toolbox.client.comment.delete(comment_id).data
