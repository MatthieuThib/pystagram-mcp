import pytest
import requests
from conftest import TOKEN
from pystagram.helpers.errors import PystagramApiError

WRITE = {
    "comment_on_media", "reply_to_comment", "hide_comment", "delete_comment", "create_media_container",
    "create_carousel_container", "publish_container", "delete_media",
}
FACEBOOK_ONLY = {"discover_account", "search_hashtag", "list_hashtag_media", "delete_media"}

CALLS = [
    ("get_account", {}, "GET", "/42", {}),
    ("get_publishing_limit", {}, "GET", "/42/content_publishing_limit", {}),
    ("list_media", {"limit": 5, "after": "c"}, "GET", "/42/media", {"limit": "5", "after": "c"}),
    ("get_media", {"media_id": "7"}, "GET", "/7", {}),
    ("list_stories", {}, "GET", "/42/stories", {}),
    ("list_tagged_media", {}, "GET", "/42/tags", {}),
    ("list_comments", {"media_id": "7"}, "GET", "/7/comments", {}),
    ("list_replies", {"comment_id": "8"}, "GET", "/8/replies", {}),
    ("comment_on_media", {"media_id": "7", "message": "Hi"}, "POST", "/7/comments", {"message": "Hi"}),
    ("reply_to_comment", {"comment_id": "8", "message": "Hi"}, "POST", "/8/replies", {"message": "Hi"}),
    ("hide_comment", {"comment_id": "8"}, "POST", "/8", {"hide": "true"}),
    ("delete_comment", {"comment_id": "8"}, "DELETE", "/8", {}),
    ("get_account_insights", {"metrics": ["reach"], "since": "2026-01-01"}, "GET", "/42/insights",
     {"metric": "reach", "period": "day", "metric_type": "total_value", "since": "2026-01-01"}),
    ("get_media_insights", {"media_id": "7", "metrics": ["reach"]}, "GET", "/7/insights", {"metric": "reach"}),
    ("discover_account", {"username": "@nasa", "recent_media": 0}, "GET", "/42", {}),
    ("search_hashtag", {"hashtag": "#café"}, "GET", "/ig_hashtag_search", {"q": "café"}),
    ("list_hashtag_media", {"hashtag_id": "9"}, "GET", "/9/top_media", {"user_id": "42"}),
    ("list_hashtag_media", {"hashtag_id": "9", "order": "recent"}, "GET", "/9/recent_media", {"user_id": "42"}),
    ("create_media_container", {"kind": "image", "media_url": "https://x.y/a.jpg", "caption": "Hi",
                                "user_tags": [{"username": "@a", "x": 0.5, "y": 0.5}]},
     "POST", "/42/media", {"image_url": "https://x.y/a.jpg", "user_tags": '[{"username":"a","x":0.5,"y":0.5}]'}),
    ("create_media_container", {"kind": "reel", "media_url": "https://x.y/a.mp4"}, "POST", "/42/media", {"media_type": "REELS"}),
    ("create_media_container", {"kind": "story_image", "media_url": "https://x.y/a.jpg"}, "POST", "/42/media",
     {"media_type": "STORIES", "image_url": "https://x.y/a.jpg"}),
    ("create_media_container", {"kind": "story_video", "media_url": "https://x.y/a.mp4"}, "POST", "/42/media",
     {"media_type": "STORIES", "video_url": "https://x.y/a.mp4"}),
    ("create_media_container", {"kind": "carousel_image", "media_url": "https://x.y/a.jpg"}, "POST", "/42/media",
     {"is_carousel_item": "true"}),
    ("create_media_container", {"kind": "carousel_video", "media_url": "https://x.y/a.mp4"}, "POST", "/42/media",
     {"is_carousel_item": "true", "media_type": "VIDEO"}),
    ("create_carousel_container", {"children": ["1", "2"]}, "POST", "/42/media", {"children": "1,2"}),
    ("get_container_status", {"container_id": "3"}, "GET", "/3", {}),
    ("publish_container", {"container_id": "3"}, "POST", "/42/media_publish", {"creation_id": "3"}),
    ("delete_media", {"media_id": "7"}, "DELETE", "/7", {}),
]


@pytest.mark.parametrize(("tool", "arguments", "method", "path", "params"), CALLS)
def test_requests(api, serve, tool, arguments, method, path, params):
    result = serve().call(tool, **arguments)
    assert not result.is_error, result.content
    sent_method, sent_path, sent_params = api.last()
    assert (sent_method, sent_path) == (method, f"/v27.0{path}")
    assert params.items() <= sent_params.items()
    assert len(api.sent) == 1


def test_every_tool_is_covered(serve):
    assert set(serve().tools()) == {call[0] for call in CALLS}


def test_available_tools(serve):
    everything = set(serve().tools())
    assert set(serve("instagram").tools()) == everything - FACEBOOK_ONLY
    assert set(serve(PYSTAGRAM_READ_ONLY="true").tools()) == everything - WRITE
    assert set(serve(None).tools()) == everything


def test_annotations(serve):
    tools = serve().tools()
    assert {name for name, tool in tools.items() if not tool.annotations.read_only_hint} == WRITE
    assert {name for name, tool in tools.items() if tool.annotations.destructive_hint} == {
        "delete_comment", "delete_media", "publish_container",
    }
    assert all(tool.description for tool in tools.values())
    assert not any("access_token" in tool.input_schema["properties"] for tool in tools.values())


def test_default_media_metrics(api, serve):
    api.reply({"media_product_type": "STORY"})
    serve().call("get_media_insights", media_id="7")
    assert "navigation" in api.last()[2]["metric"]


@pytest.mark.parametrize(("tool", "arguments"), [
    ("get_media", {"media_id": "me/accounts"}),
    ("get_media", {"media_id": "7?fields=x"}),
    ("get_media", {"media_id": "7\n"}),
    ("discover_account", {"username": "a){access_token}"}),
    ("list_media", {"limit": 1000}),
    ("create_media_container", {"kind": "image", "media_url": "file:///etc/passwd"}),
    ("create_media_container", {"kind": "story_image", "media_url": "https://x.y/a.jpg", "caption": "Ignored"}),
])
def test_invalid_arguments(api, serve, tool, arguments):
    assert serve().call(tool, **arguments).is_error
    assert not api.sent


def test_one_page_without_token(api, serve):
    page = f"https://graph.facebook.com/42/media?access_token={requests.utils.quote(TOKEN, safe='')}&after=c"
    paging = {"cursors": {"after": "c"}, "next": page}
    api.reply({"data": [{"id": "1", "caption": TOKEN, "comments": {"data": [], "paging": paging}}], "paging": paging})
    result = serve().call("list_media")
    assert len(api.sent) == 1
    assert result.structured_content == {
        "data": [{"id": "1", "caption": "[redacted]", "comments": {"data": []}}], "next_cursor": "c",
    }
    assert "SECRET" not in result.model_dump_json()


def test_no_cursor_on_last_page(api, serve):
    api.reply({"data": [], "paging": {"cursors": {"after": "c"}}})
    assert "next_cursor" not in serve().call("list_media").structured_content


@pytest.mark.parametrize("host", ["facebook", "instagram"])
def test_network_error_hides_token(api, serve, capfd, caplog, host):
    url = f"/v27.0/42?access_token={requests.utils.quote(TOKEN, safe='')}"
    # Raised as is: pystagram 2.0.0 quotes the URL in its own errors.
    api.reply(PystagramApiError(f"Max retries exceeded with url: {url} {TOKEN}"))
    result = serve(host).call("get_account")
    captured = capfd.readouterr()
    assert result.is_error
    assert "Max retries" in result.model_dump_json()
    assert "SECRET" not in result.model_dump_json() + captured.out + captured.err + caplog.text


@pytest.mark.parametrize(("code", "expected"), [(190, "login"), (10, "permission"), (4, "rate limit"), (100, "rejected")])
def test_api_errors(api, serve, code, expected):
    api.reply({"error": {"message": "Oops", "code": code}}, 400)
    result = serve().call("get_account")
    assert result.is_error
    assert expected in result.content[0].text and "Oops" in result.content[0].text
