from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field
from pystagram.components.containers import (
    CarouselContainer,
    ImageContainer,
    ReelContainer,
    StoryContainer,
    VideoContainer,
)
from pystagram.components.containers.base_container import BaseContainer
from pystagram.components.fields import ContainerFields
from pystagram.components.tags import UserTag

from pystagram_mcp.toolbox import Toolbox
from pystagram_mcp.tools.types import Id, PublicUrl, Username

type Kind = Literal["image", "reel", "story_image", "story_video", "carousel_image", "carousel_video"]
type Caption = Annotated[str | None, Field(max_length=2200, description="Caption, with its hashtags and mentions")]
type Collaborators = Annotated[
    list[Username] | None, Field(max_length=3, description="Accounts invited as co-authors")
]


class TaggedUser(BaseModel):
    """ Account tagged on a media."""
    username: Username
    x: Annotated[float | None, Field(ge=0, le=1, description="Position from the left, required on images")] = None
    y: Annotated[float | None, Field(ge=0, le=1, description="Position from the top, required on images")] = None


OPTIONS: dict[str, frozenset[str]] = {
    "image": frozenset({"caption", "alt_text", "user_tags", "collaborators", "location_id", "is_ai_generated"}),
    "reel": frozenset({
        "caption", "user_tags", "collaborators", "location_id", "cover_url", "thumb_offset", "share_to_feed",
        "is_ai_generated",
    }),
    "story_image": frozenset({"user_tags", "is_ai_generated"}),
    "story_video": frozenset({"user_tags", "is_ai_generated"}),
    "carousel_image": frozenset({"alt_text", "user_tags"}),
    "carousel_video": frozenset({"user_tags", "thumb_offset"}),
}


def build_container(kind: str, media_url: str, options: dict[str, Any]) -> BaseContainer:
    """ Build a container, rejecting the options that Instagram would ignore."""
    options = {key: value for key, value in options.items() if value is not None}
    unsupported = sorted(options.keys() - OPTIONS[kind])
    if unsupported:
        raise ValueError(f"Not available on `{kind}`: {', '.join(unsupported)}.")
    match kind:
        case "image":
            return ImageContainer(media_url, **options)
        case "reel":
            return ReelContainer(media_url, **options)
        case "story_image":
            return StoryContainer(image_url=media_url, **options)
        case "story_video":
            return StoryContainer(video_url=media_url, **options)
        case "carousel_image":
            return ImageContainer(media_url, is_carousel_item=True, **options)
        case _:
            return VideoContainer(media_url, **options)


def register(toolbox: Toolbox) -> None:
    @toolbox.tool(write=True)
    def create_media_container(
        kind: Kind,
        media_url: PublicUrl,
        caption: Caption = None,
        alt_text: Annotated[str | None, Field(max_length=1000)] = None,
        user_tags: list[TaggedUser] | None = None,
        collaborators: Collaborators = None,
        location_id: Id | None = None,
        cover_url: PublicUrl | None = None,
        thumb_offset: Annotated[int | None, Field(ge=0, description="Frame used as thumbnail, in milliseconds")] = None,
        share_to_feed: Annotated[bool | None, Field(description="Whether a reel also appears in the feed")] = None,
        is_ai_generated: Annotated[bool | None, Field(description="Label the media as made with AI")] = None,
    ) -> dict[str, Any]:
        """ Prepare a media to publish. Nothing is public until `publish_container` is called.

        Use the `carousel_*` kinds for the items of a carousel, then `create_carousel_container`.
        Images must be JPEG files. An unpublished container expires after 24 hours.
        """
        container = build_container(kind, media_url, {
            "caption": caption,
            "alt_text": alt_text,
            "user_tags": [UserTag(tag.username.removeprefix("@"), tag.x, tag.y) for tag in user_tags] if user_tags else None,
            "collaborators": [name.removeprefix("@") for name in collaborators] if collaborators else None,
            "location_id": location_id,
            "cover_url": cover_url,
            "thumb_offset": thumb_offset,
            "share_to_feed": share_to_feed,
            "is_ai_generated": is_ai_generated,
        })
        return toolbox.client.user.media.create(container).data

    @toolbox.tool(write=True)
    def create_carousel_container(
        children: Annotated[list[Id], Field(min_length=2, max_length=20, description="IDs of `carousel_*` containers, in order")],
        caption: Caption = None,
        collaborators: Collaborators = None,
        location_id: Id | None = None,
        is_ai_generated: Annotated[bool | None, Field(description="Label the carousel as made with AI")] = None,
    ) -> dict[str, Any]:
        """ Group containers in a carousel. Nothing is public until `publish_container` is called."""
        container = CarouselContainer(
            children,
            caption=caption,
            collaborators=[name.removeprefix("@") for name in collaborators] if collaborators else None,
            location_id=location_id,
            is_ai_generated=is_ai_generated,
        )
        return toolbox.client.user.media.create(container).data

    @toolbox.tool()
    def get_container_status(container_id: Id) -> dict[str, Any]:
        """ Tell whether a container can be published: IN_PROGRESS, FINISHED, PUBLISHED, ERROR or EXPIRED.

        Check at most once per minute, for 5 minutes.
        """
        return toolbox.client.container.get(
            container_id, fields=[ContainerFields.ID, ContainerFields.STATUS_CODE, ContainerFields.STATUS]
        ).data

    # Marked as destructive so that clients ask for a confirmation: Instagram Login cannot delete a post.
    @toolbox.tool(write=True, destructive=True)
    def publish_container(container_id: Id) -> dict[str, Any]:
        """ Publish a container whose status is FINISHED. It becomes public immediately."""
        return toolbox.client.user.media_publish.create(container_id).data

    @toolbox.tool(write=True, destructive=True, facebook_only=True)
    def delete_media(media_id: Id) -> dict[str, Any]:
        """ Permanently delete a media of the user, with its comments and statistics."""
        return toolbox.client.media.delete(media_id).data
