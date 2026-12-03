"""Dictation on create/update, the writing guide tools and list_dictations (add-voice-guide)."""

import pytest
from conftest import NOTE, NOTE_ID
from fastmcp.exceptions import ToolError

from filaments_mcp import api_client
from filaments_mcp.server import INSTRUCTIONS

pytestmark = pytest.mark.anyio

GUIDE = {"text": "# Writing guide\n\nKeep my words.\n", "version": "2026-12-02T10:00:00+00:00"}
RAW = "  so um, like, matte sleeve\n"


async def call(client, tool: str, **arguments) -> str:
    result = await client.call_tool(tool, arguments)
    return result.content[0].text


async def fails(client, tool: str, **arguments) -> str:
    with pytest.raises(ToolError) as exc:
        await client.call_tool(tool, arguments)
    return str(exc.value)


# --- Dictation -------------------------------------------------------------------


async def test_create_sends_dictation_exactly(mcp_client, api):
    reply = await call(
        mcp_client, "create_filament", title="Album cover ideas", body="Matte", dictation=RAW
    )

    assert api.last_json()["dictation"] == RAW
    assert "matte sleeve" not in reply  # the reply never repeats the dictation


async def test_create_without_dictation_sends_none(mcp_client, api):
    await call(mcp_client, "create_filament", title="Album cover ideas", body="Matte")

    assert "dictation" not in api.last_json()


async def test_blank_dictation_fails_before_any_request(mcp_client, api):
    message = await fails(mcp_client, "create_filament", title="T", body="B", dictation="  ")

    assert message == "dictation: Dictation can't be empty"
    assert api.requests == []


async def test_update_sends_body_and_dictation(mcp_client, api):
    reply = await call(
        mcp_client,
        "update_filament",
        id=NOTE_ID,
        body="Matte.\n\nAlso foil.",
        dictation="also foil",
    )

    assert api.last_json() == {"body": "Matte.\n\nAlso foil.", "dictation": "also foil"}
    assert reply.startswith('Updated "Album cover ideas": body changed.')


async def test_update_dictation_without_body_fails_before_any_request(mcp_client, api):
    message = await fails(mcp_client, "update_filament", id=NOTE_ID, dictation="also foil")

    assert message == "Send the new body with the dictation"
    assert api.requests == []


async def test_dictation_described_from_the_shared_schema(mcp_client):
    tools = {tool.name: tool for tool in await mcp_client.list_tools()}

    for name in ("create_filament", "update_filament"):
        prop = tools[name].input_schema["properties"]["dictation"]
        assert "exactly as received" in str(prop)
    update = str(tools["update_filament"].input_schema["properties"]["dictation"])
    assert "sent with the new body" in update


# --- Writing guide ---------------------------------------------------------------


async def test_get_writing_guide(mcp_client, api):
    api.body = GUIDE

    reply = await call(mcp_client, "get_writing_guide")

    assert (api.last.method, api.last.url.path) == ("GET", "/api/guide")
    assert reply == f"# Writing guide\n\nKeep my words.\n\n[version {GUIDE['version']}]"


async def test_update_writing_guide(mcp_client, api):
    api.body = GUIDE

    reply = await call(mcp_client, "update_writing_guide", text="# New\n", version=GUIDE["version"])

    assert (api.last.method, api.last.url.path) == ("PUT", "/api/guide")
    assert api.last_json() == {"text": "# New\n", "version": GUIDE["version"]}
    assert reply == "Updated the writing guide."


async def test_update_writing_guide_stale(mcp_client, api):
    api.status, api.body = 409, {"detail": "The guide changed since you read it"}

    message = await fails(mcp_client, "update_writing_guide", text="# New\n", version="old")

    assert message == api_client.GUIDE_CHANGED
    assert message == "The guide changed since you read it. Read it again, then make the change."


async def test_update_writing_guide_too_long_fails_before_any_request(mcp_client, api):
    message = await fails(mcp_client, "update_writing_guide", text="a" * 4001, version="v")

    assert message == "text: The guide is too long (4,000 characters max)"
    assert api.requests == []


# --- Dictation list --------------------------------------------------------------


def _item(title: str, text: str) -> dict:
    return {
        "filament_id": NOTE_ID,
        "title": title,
        "body": NOTE["body"],
        "text": text,
        "received_at": "2026-11-24T23:30:00-06:00",
    }


async def test_list_dictations(mcp_client, api):
    api.body = {"items": [_item("Album cover ideas", RAW)], "total": 1, "limit": 5, "offset": 0}

    reply = await call(mcp_client, "list_dictations")

    assert (api.last.method, api.last.url.path) == ("GET", "/api/dictations")
    assert dict(api.last.url.params) == {"limit": "5", "offset": "0"}
    assert reply == "\n".join(
        [
            '1. "Album cover ideas" — Tue Nov 24, 11:30 PM',
            "What you said:",
            "so um, like, matte sleeve",
            "The note:",
            NOTE["body"],
            f"[id {NOTE_ID}]",
        ]
    )


async def test_list_dictations_pages(mcp_client, api):
    api.body = {"items": [_item("A", "a")], "total": 3, "limit": 1, "offset": 1}

    reply = await call(mcp_client, "list_dictations", limit=1, offset=1)

    assert reply.startswith('2. "A"')
    assert reply.endswith("Showing 2–2 of 3.")


async def test_no_dictations(mcp_client, api):
    api.body = {"items": [], "total": 0, "limit": 5, "offset": 0}

    assert await call(mcp_client, "list_dictations") == "No dictations saved yet."


async def test_list_dictations_limit(mcp_client, api):
    message = await fails(mcp_client, "list_dictations", limit=21)

    assert message.startswith("limit:")
    assert api.requests == []


# --- Instructions ----------------------------------------------------------------


def test_instructions_point_to_the_guide():
    assert "get_writing_guide" in INSTRUCTIONS
    assert "`dictation`" in INSTRUCTIONS
    assert "read the change back" in INSTRUCTIONS and "say yes" in INSTRUCTIONS
    assert "first person" in INSTRUCTIONS and "never mention Claude" in INSTRUCTIONS
