from typing import Annotated

from pydantic import Field

# IDs are part of the URL: anything but digits could reach another endpoint, such as `me/accounts`.
type Id = Annotated[str, Field(pattern=r"^[0-9]+$", description="Numeric ID")]
type Limit = Annotated[int, Field(ge=1, le=100, description="Number of results")]
type Cursor = Annotated[str | None, Field(description="`next_cursor` of the previous page")]
type Username = Annotated[str, Field(pattern=r"^@?[A-Za-z0-9._]+$", description="Instagram username")]
type PublicUrl = Annotated[str, Field(pattern=r"^https?://\S+$", description="URL that Instagram can download without authentication")]
