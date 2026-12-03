"""merge_tags and the close-tag refusal as Claude sees them (add-tag-dedup)."""

import pytest
from conftest import NOTE
from fastmcp.exceptions import ToolError

from filaments_mcp.server import INSTRUCTIONS

pytestmark = pytest.mark.anyio

REFUSED = "dreams is close to your existing tag dream; use dream"


async def call(client, tool: str, **arguments) -> str:
    result = await client.call_tool(tool, arguments)
    return result.content[0].text


async def fails(client, tool: str, **arguments) -> str:
    with pytest.raises(ToolError) as exc:
        await client.call_tool(tool, arguments)
    return str(exc.value)


@pytest.mark.parametrize(("changed", "noun"), [(1, "note"), (2, "notes"), (0, "notes")])
async def test_merge(mcp_client, api, changed, noun):
    api.body = {"from_tag": "dreams", "into_tag": "dream", "changed": changed}

    reply = await call(mcp_client, "merge_tags", from_tag="Dreams", into_tag="dream")

    assert (api.last.method, api.last.url.path) == ("POST", "/api/tags/merge")
    assert api.last_json() == {"from_tag": "dreams", "into_tag": "dream"}
    assert reply == f'Merged "dreams" into "dream": {changed} {noun} changed.'


async def test_merge_unknown_tag(mcp_client, api):
    api.status, api.body = 404, {"detail": "There's no tag dreamz"}

    assert await fails(mcp_client, "merge_tags", from_tag="dreamz", into_tag="dream") == (
        "There's no tag dreamz"
    )


async def test_merge_same_tag(mcp_client, api):
    api.status, api.body = 422, {"detail": "Those are the same tag"}

    assert await fails(mcp_client, "merge_tags", from_tag="dream", into_tag="dream") == (
        "Those are the same tag"
    )


async def test_close_tag_refusal_reaches_claude(mcp_client, api):
    api.status = 422
    api.body = {"detail": [{"type": "close_tag", "loc": ["body", "data", "tags"], "msg": REFUSED}]}

    message = await fails(
        mcp_client, "create_filament", title="T", body=NOTE["body"], tags=["dreams"]
    )

    assert message == f"tags: {REFUSED}"


def test_instructions():
    assert "close to an existing one, use the existing tag" in INSTRUCTIONS
    assert "Don't ask the user" in INSTRUCTIONS
    assert "merge tags after reading the merge back" in INSTRUCTIONS
