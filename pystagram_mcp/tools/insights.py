from typing import Annotated, Any

from pydantic import Field
from pystagram.components.breakdown import Breakdown
from pystagram.components.fields import MediaFields
from pystagram.components.metric_type import MetricType
from pystagram.components.metrics import InsightMetrics, MediaMetrics, ReelMetrics, StoryMetrics
from pystagram.components.periods import Periods
from pystagram.components.strtotime import Strtotime
from pystagram.components.timeframe import Timeframe

from pystagram_mcp.toolbox import Toolbox
from pystagram_mcp.tools.types import Id

type Date = Annotated[str | None, Field(description="Date such as `2026-01-31`, or Unix timestamp")]

STORY_METRICS = [
    StoryMetrics.REACH, StoryMetrics.VIEWS, StoryMetrics.REPLIES, StoryMetrics.SHARES,
    StoryMetrics.NAVIGATION, StoryMetrics.TOTAL_INTERACTIONS,
]
REEL_METRICS = [
    ReelMetrics.REACH, ReelMetrics.VIEWS, ReelMetrics.LIKES, ReelMetrics.COMMENTS, ReelMetrics.SHARES,
    ReelMetrics.SAVED, ReelMetrics.TOTAL_INTERACTIONS, ReelMetrics.IG_REELS_AVG_WATCH_TIME,
]
FEED_METRICS = [
    MediaMetrics.REACH, MediaMetrics.VIEWS, MediaMetrics.LIKES, MediaMetrics.COMMENTS, MediaMetrics.SHARES,
    MediaMetrics.SAVED, MediaMetrics.TOTAL_INTERACTIONS,
]
DEFAULT_METRICS = {"STORY": STORY_METRICS, "REELS": REEL_METRICS}


def register(toolbox: Toolbox) -> None:
    @toolbox.tool()
    def get_account_insights(
        metrics: Annotated[list[InsightMetrics], Field(min_length=1)],
        period: Periods = Periods.DAY,
        since: Date = None,
        until: Date = None,
        metric_type: MetricType | None = MetricType.TOTAL_VALUE,
        breakdown: Breakdown | None = None,
        timeframe: Timeframe | None = None,
    ) -> dict[str, Any]:
        """ Get statistics of the user's account, such as reach, views, accounts_engaged or total_interactions.

        Most metrics need the `day` period and the `total_value` metric type.
        `time_series` gives one value per day, for `reach` and `follower_count`.
        Demographic metrics need the `lifetime` period, a `timeframe`, and a `breakdown` by age, city, country or gender.
        """
        return toolbox.client.user.insights.get(
            metric=metrics,
            period=period,
            since=Strtotime(since) if since else None,
            until=Strtotime(until) if until else None,
            metric_type=metric_type,
            breakdown=breakdown,
            timeframe=timeframe,
        ).data

    @toolbox.tool()
    def get_media_insights(
        media_id: Id,
        metrics: Annotated[
            list[str] | None, Field(min_length=1, description="Defaults to the main metrics for the type of the media")
        ] = None,
    ) -> dict[str, Any]:
        """ Get statistics of a post, reel or story of the user. Those of stories last 24 hours."""
        client = toolbox.client
        if metrics is None:
            media = client.media.get(media_id, fields=[MediaFields.MEDIA_PRODUCT_TYPE]).data
            return client.media.insights.get(
                media_id, DEFAULT_METRICS.get(media.get("media_product_type"), FEED_METRICS)
            ).data
        return client.media.insights.get(media_id, metrics).data
