"""set_tag_theme, rename_theme and the "No theme yet" reply as Claude sees them
(tag-themes-graph, step 20)."""

import pytest
from conftest import NOTE
from test_tag_tools import call, fails

from filaments_mcp.server import INSTRUCTIONS

pytestmark = pytest.mark.anyio


async def test_set_tag_theme(mcp_client, api):
    api.body = {"tags": ["ocean"], "theme": "Night", "loose": False}

    reply = await call(mcp_client, "set_tag_theme", tags=["Ocean"], theme="night")

    assert (api.last.method, api.last.url.path) == ("POST", "/api/themes/assign")
    assert api.last_json() == {"tags": ["ocean"], "theme": "night", "loose": False}
    assert reply == "Put ocean in Night."


async def test_set_tag_theme_without_a_theme_marks_loose(mcp_client, api):
    api.body = {"tags": ["journal"], "theme": None, "loose": True}

    reply = await call(mcp_client, "set_tag_theme", tags=["journal"])

    assert api.last_json() == {"tags": ["journal"], "theme": None, "loose": True}
    assert reply == "Marked journal as loose."


async def test_set_tag_theme_unknown_tag(mcp_client, api):
    api.status, api.body = 404, {"detail": "There's no tag oceans"}

    assert await fails(mcp_client, "set_tag_theme", tags=["oceans"], theme="Night") == (
        "There's no tag oceans"
    )


async def test_set_tag_theme_limit(mcp_client, api):
    api.status, api.body = 422, {"detail": "There are already 12 themes; use one of them"}

    assert await fails(mcp_client, "set_tag_theme", tags=["ocean"], theme="New") == (
        "There are already 12 themes; use one of them"
    )


async def test_long_theme_name_fails_before_any_request(mcp_client, api):
    message = await fails(mcp_client, "set_tag_theme", tags=["ocean"], theme="x" * 41)

    assert message == "theme: Theme names are at most 40 characters"
    assert api.requests == []


async def test_rename_theme(mcp_client, api):
    api.body = {"old_name": "Night", "new_name": "The Deep"}

    reply = await call(mcp_client, "rename_theme", theme="Night", new_name="The Deep")

    assert (api.last.method, api.last.url.path) == ("POST", "/api/themes/rename")
    assert reply == "Renamed Night to The Deep."


async def test_rename_theme_errors(mcp_client, api):
    api.status, api.body = 404, {"detail": "There's no theme Nite"}
    assert await fails(mcp_client, "rename_theme", theme="Nite", new_name="X") == (
        "There's no theme Nite"
    )

    api.status = 422
    api.body = {"detail": "There's already a theme Spirit; move the tags instead"}
    assert await fails(mcp_client, "rename_theme", theme="Night", new_name="spirit") == (
        "There's already a theme Spirit; move the tags instead"
    )


async def test_save_reply_names_unthemed_tags(mcp_client, api):
    api.status = 201
    api.body = NOTE | {"tags": ["design", "typography"], "unthemed_tags": ["typography"]}

    reply = await call(
        mcp_client, "create_filament", title="T", body=NOTE["body"], tags=["design", "typography"]
    )

    assert reply == (
        f'Saved "{NOTE["title"]}" with tags design and typography. '
        f"No theme yet: typography. [id {NOTE['id']}]"
    )


def test_instructions():
    # Step 21: a full tidy after every save, without asking (the user chose option B).
    assert "After every create_filament or update_filament, tidy\n  the themes" in INSTRUCTIONS
    assert "without asking the user" in INSTRUCTIONS
    assert 'When the reply says "No theme yet", call set_tag_theme' in INSTRUCTIONS
    assert "Also move tags that already have a theme or are loose" in INSTRUCTIONS
    assert "rename a\n    theme (rename_theme)" in INSTRUCTIONS
    assert "Keep themes stable" in INSTRUCTIONS
    # Code review: a stale list_tags would recreate a theme renamed on the web.
    assert "Work from a current list_tags reply" in INSTRUCTIONS
    assert "call list_tags again, since themes can change on the web" in INSTRUCTIONS
    # Code review: the 12-theme cap has a silent fallback.
    assert "already 12, use the existing theme\n    that fits best" in INSTRUCTIONS
    assert "Don't mention themes to the user" in INSTRUCTIONS
    assert "say in\n  a sentence what changed" in INSTRUCTIONS
    # The step 20 confirm-first rule for themes is gone; merging still asks.
    assert "read the changes back" not in INSTRUCTIONS
    assert "merge tags after reading the merge back" in INSTRUCTIONS


async def test_theme_tools_never_ask(mcp_client):
    tools = {tool.name: tool for tool in await mcp_client.list_tools()}
    for name in ("set_tag_theme", "rename_theme"):
        assert "say yes" not in tools[name].description
        assert "hearing yes" not in tools[name].description
        assert "without asking" in tools[name].description
