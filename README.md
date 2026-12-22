# pystagram-mcp

<!-- mcp-name: io.github.MatthieuThib/pystagram-mcp -->

MCP server giving an assistant such as Claude access to **your** Instagram professional account (Business or Creator). It runs on your computer, and is built on [pystagram](https://github.com/MatthieuThib/pystagram).

## Get access to your account

You need a [Meta app](https://developers.facebook.com/apps/) with one of these logins:

| Login | `--flow` | Facebook Page | Notes |
|---|---|---|---|
| Unified Login | `unified` | Not required | Permissions are set in a login configuration, whose ID is needed |
| Facebook Login | `facebook` | Required | |
| Instagram Login | `instagram` | Not required | No account discovery, hashtags or media deletion. The token is refreshed automatically |

The tools need these permissions. `login` requests them with `facebook` and `instagram`. With `unified`, select them in the login configuration. An existing access token must already have them.

| | Facebook Login, Unified Login | Instagram Login |
|---|---|---|
| Account and media | `instagram_basic`, `pages_show_list`, `pages_read_engagement` | `instagram_business_basic` |
| Comments | `instagram_manage_comments` | `instagram_business_manage_comments` |
| Insights | `instagram_manage_insights` | `instagram_business_manage_insights` |
| Publishing | `instagram_content_publish` | `instagram_business_content_publish` |
| `delete_media` | `instagram_manage_contents` | Not available |

### Option 1: log in

Add `https://localhost/` to the valid OAuth redirect URIs of the app, then:

```sh
uvx pystagram-mcp login --flow instagram --app-id YOUR_APP_ID
```

With `instagram`, use the *Instagram* app ID and secret, which differ from those of the Meta app. The app secret is asked for, and never saved. After the login, your browser lands on a page which cannot be displayed: copy its URL into the terminal.

The access token is saved unencrypted in `~/.config/pystagram-mcp/credentials.json`, readable by your user only. `pystagram-mcp status` shows when it expires, and `pystagram-mcp logout` deletes it.

### Option 2: use an existing access token

Set `PYSTAGRAM_ACCESS_TOKEN`, and `PYSTAGRAM_HOST` to `instagram` (Instagram Login) or `facebook` (Facebook Login and Unified Login). It takes precedence over a saved login, and is never refreshed.

## Add the server to your assistant

Claude Code:

```sh
claude mcp add instagram -- uvx pystagram-mcp
```

Claude Desktop, and other clients using the same format:

```json
{
  "mcpServers": {
    "instagram": {
      "command": "uvx",
      "args": ["pystagram-mcp"]
    }
  }
}
```

### Docker

With an access token set in your environment:

```json
{
  "mcpServers": {
    "instagram": {
      "command": "docker",
      "args": ["run", "-i", "--rm", "-e", "PYSTAGRAM_ACCESS_TOKEN", "-e", "PYSTAGRAM_HOST", "matthieuthib/pystagram-mcp"],
      "env": {"PYSTAGRAM_ACCESS_TOKEN": "...", "PYSTAGRAM_HOST": "instagram"}
    }
  }
}
```

Or log in once, keeping the token in a volume:

```sh
docker run -it --rm -v pystagram-mcp:/config matthieuthib/pystagram-mcp login --flow instagram --app-id YOUR_APP_ID
```

then use `["run", "-i", "--rm", "-v", "pystagram-mcp:/config", "matthieuthib/pystagram-mcp"]` as `args`.

## Tools

| | Read | Write |
|---|---|---|
| Account | `get_account`, `get_publishing_limit` | |
| Media | `list_media`, `get_media`, `list_stories`, `list_tagged_media` | `delete_media` ¹ |
| Comments | `list_comments`, `list_replies` | `comment_on_media`, `reply_to_comment`, `hide_comment`, `delete_comment` |
| Insights | `get_account_insights`, `get_media_insights` | |
| Discovery ¹ | `discover_account`, `search_hashtag`, `list_hashtag_media` | |
| Publishing | `get_container_status` | `create_media_container`, `create_carousel_container`, `publish_container` |

¹ Not available with Instagram Login. Hashtags and account discovery may also require Meta to review your app.

Media to publish must be at a public URL.

## Stay in control

**The tools which publish, comment and delete are enabled by default.** They are flagged as such, but asking for your confirmation is up to your assistant: do not allow them to run automatically unless you mean it. Comments and captions are written by strangers, and may try to manipulate the assistant.

To leave these tools out, add `--read-only` to the arguments, or set `PYSTAGRAM_READ_ONLY=true`. `login --read-only` also requests fewer permissions. The permission to manage comments is still requested, as it is needed to read them.

## Settings

| Variable | Purpose |
|---|---|
| `PYSTAGRAM_ACCESS_TOKEN`, `PYSTAGRAM_HOST` | Existing access token, and the login it comes from |
| `PYSTAGRAM_USER_ID` | Numeric ID of the account, if you have several. Defaults to the first one |
| `PYSTAGRAM_READ_ONLY` | `true` to leave out the tools which write |
| `PYSTAGRAM_CONFIG_DIR` | Directory of the saved login |
| `PYSTAGRAM_APP_ID`, `PYSTAGRAM_APP_SECRET`, `PYSTAGRAM_CONFIG_ID`, `PYSTAGRAM_REDIRECT_URI` | Only used by `login` |

## Requirements

Python 3.14, which `uvx` downloads if needed.

On Macs with an Intel processor, the latest version of `cryptography`, a dependency of the MCP SDK, has no prebuilt package. Use Docker, or `uvx --no-build-package cryptography pystagram-mcp` to get an older version instead of compiling it.

## License

MIT
