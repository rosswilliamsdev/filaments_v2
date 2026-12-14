"""The FastMCP server: twelve tools, one per API route.

Tool parameters are plain, described types so the published schema stays flat. Input is
validated inside each tool with the shared `schemas` models, so validation failures and
API 422s go through the same plain-language formatter instead of the framework's own
error text. FastMCP is only used in this module.
"""

import uuid
from typing import Annotated, Any

import httpx
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import RemoteAuthProvider
from fastmcp.server.auth.providers.introspection import IntrospectionTokenVerifier
from pydantic import BaseModel, Field, ValidationError

from filaments_mcp import formatting
from filaments_mcp.api_client import NOT_FOUND, ApiClient
from filaments_mcp.config import Config, HttpConfig
from schemas import (
    MAX_TAGS,
    DictationListParams,
    FilamentCreate,
    FilamentListParams,
    FilamentUpdate,
    GuideUpdate,
    TagMerge,
    ThemeAssign,
    ThemeRename,
)

INSTRUCTIONS = f"""\
Filaments is the user's private notes store. Save what they dictate as a note with a short
title, a Markdown body and tags; find notes again by keyword, tag and date.
- Before your first save or change in a conversation, call get_writing_guide and follow
  it. It says how to keep the user's voice.
- When a note comes from what the user said, pass their words unchanged as `dictation`,
  even with mistakes and filler. Clean up only the body.
- To change the guide, read the change back to the user in one sentence and call
  update_writing_guide only after they say yes.
- Always write notes in the first person, and never mention Claude in them, even if the
  guide can't be read.
- Before choosing tags, call list_tags and reuse existing tags where they fit.
  Use at most {MAX_TAGS} tags; they are normalized to lowercase-with-hyphens.
- If a save is refused because a tag is close to an existing one, use the existing tag
  and save again. Don't ask the user.
- Only merge tags after reading the merge back to the user and hearing yes.
- Tags are grouped into themes. After every create_filament or update_filament, tidy
  the themes right away, without asking the user:
  - When the reply says "No theme yet", call set_tag_theme for those tags: put each in
    the theme from list_tags that fits best, start a new theme when none fits, or leave
    out the theme to mark it loose when it names a kind of note (journal, todo) rather
    than a topic.
  - Also move tags that already have a theme or are loose, start themes, or rename a
    theme (rename_theme) when that clearly makes the groups better. Keep themes stable:
    don't change them for small gains.
  - Work from a current list_tags reply: one from just before this save will do;
    otherwise call list_tags again, since themes can change on the web.
  - If a theme can't be started because there are already 12, use the existing theme
    that fits best.
  - Don't mention themes to the user: reply with the save result only.
- When the user asks you to tidy their themes, do the same without asking, then say in
  a sentence what changed.
- Dates are the user's local calendar days, written YYYY-MM-DD.
- Only delete a note when the user explicitly asks.
- Replies end with an id or version in brackets for follow-up calls. Never read them aloud.
"""

# MCP's destructiveHint defaults to true for tools that aren't read-only, so set it on
# every writing tool. Saving must never look destructive (no confirmation for a capture);
# updating overwrites text with no history, so it is marked destructive on purpose.
READ_ONLY = {"readOnlyHint": True, "openWorldHint": False}
CREATES = {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}
OVERWRITES = {
    "readOnlyHint": False,
    "destructiveHint": True,
    "idempotentHint": True,
    "openWorldHint": False,
}
DELETES = {"readOnlyHint": False, "destructiveHint": True, "openWorldHint": False}
# Claude tidies themes after every save without asking (step 21), so setting a tag's
# theme and renaming a theme must never look destructive.
SETS_THEME = {
    "readOnlyHint": False,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": False,
}


def _describe(model: type[BaseModel], field: str, extra: str = "") -> str:
    """A tool parameter's description, taken from the shared schema so the two can't drift."""
    description = model.model_fields[field].description or ""
    return f"{description} {extra}".strip()


Id = Annotated[str, Field(description="The note's id, from the [id …] in an earlier reply.")]
DictationText = Annotated[str | None, Field(description=_describe(FilamentCreate, "dictation"))]
TagList = Annotated[
    list[str] | None,
    Field(description=_describe(FilamentCreate, "tags", "Reuse existing tags from list_tags.")),
]


def _validated[M: BaseModel](model: type[M], **fields: Any) -> M:
    try:
        return model(**fields)
    except ValidationError as exc:
        raise ToolError(formatting.validation_message(exc.errors())) from None


def _note_path(note_id: str) -> str:
    # Parse the id so nothing but a UUID can reach the URL path (e.g. "../tags").
    try:
        return f"filaments/{uuid.UUID(note_id.strip())}"
    except ValueError:
        raise ToolError(NOT_FOUND) from None


def oauth_provider(
    http: HttpConfig, introspection_client: httpx.AsyncClient | None = None
) -> RemoteAuthProvider:
    """OAuth for --http: every request's token is checked by Django's introspection.

    No caching, so a revoked token stops working on the very next request. The token
    must carry scope `notes` and be bound (`aud`) to this server's public /mcp URL.
    """
    verifier = IntrospectionTokenVerifier(
        introspection_url=http.introspection_url,
        client_id=http.client_id,
        client_secret=http.client_secret,  # sent as HTTP Basic
        required_scopes=["notes"],
        audience=http.resource_url,
        http_client=introspection_client,  # tests inject a fake introspection endpoint
    )
    return RemoteAuthProvider(
        token_verifier=verifier,
        authorization_servers=[http.public_url],  # Django: /.well-known/oauth-authorization-server
        base_url=http.public_url,
        resource_name="Filaments",
    )


def allowed_hosts(http: HttpConfig) -> list[str]:
    """Host headers the HTTP server accepts (FastMCP's DNS-rebinding guard)."""
    hosts = [http.public_host, "mcp"]  # the public name, and the Docker service name
    return hosts + [f"{host}:*" for host in hosts if ":" not in host]


# Origins a browser-side Claude client could send. Behind the edge uvicorn sees plain
# http, so FastMCP's same-origin fallback would reject even our own https origin.
CLAUDE_ORIGINS = ["https://claude.ai", "https://claude.com"]


def http_options(http: HttpConfig) -> dict:
    """Options for FastMCP's HTTP app, shared by `--http` and the tests."""
    return {
        "path": "/mcp",
        "allowed_hosts": allowed_hosts(http),
        "allowed_origins": [http.public_origin, *CLAUDE_ORIGINS],
        # Off by default in FastMCP 4: allowed_hosts alone does nothing.
        "host_origin_protection": True,
    }


def create_server(
    config: Config,
    transport: httpx.AsyncBaseTransport | None = None,
    auth: RemoteAuthProvider | None = None,
) -> FastMCP:
    """Build the server. `transport` lets tests replace the HTTP API with a fake; `auth`
    is set for --http and left out for stdio (local only)."""
    api = ApiClient(config, transport)
    # mask_error_details: an unexpected exception reaches Claude as a generic failure;
    # ToolError messages (ours) still pass through unchanged.
    mcp = FastMCP("filaments", instructions=INSTRUCTIONS, mask_error_details=True, auth=auth)

    @mcp.tool(output_schema=None, annotations=CREATES)
    async def create_filament(
        title: Annotated[str, Field(description=_describe(FilamentCreate, "title"))],
        body: Annotated[str, Field(description=_describe(FilamentCreate, "body"))],
        tags: TagList = None,
        dictation: DictationText = None,
    ) -> str:
        """Save a new note, written by the writing guide. Replies with a one-line
        confirmation."""
        fields: dict[str, Any] = {"title": title, "body": body, "tags": tags or []}
        if dictation is not None:
            fields["dictation"] = dictation
        data = _validated(FilamentCreate, **fields)
        payload = data.model_dump(mode="json", exclude_none=True)
        filament = await api.request("POST", "filaments", json=payload)
        return formatting.saved(filament)

    @mcp.tool(output_schema=None, annotations=READ_ONLY)
    async def search_filaments(
        query: Annotated[
            str | None,
            Field(
                description=(
                    "Keywords matched against titles, bodies and tags. All words must match; "
                    'supports "quoted phrases", -exclusions and "or". Omit to list newest first.'
                )
            ),
        ] = None,
        tags: Annotated[
            list[str] | None, Field(description=_describe(FilamentListParams, "tags"))
        ] = None,
        date_from: Annotated[
            str | None,
            Field(description=_describe(FilamentListParams, "date_from", "Format YYYY-MM-DD.")),
        ] = None,
        date_to: Annotated[
            str | None,
            Field(description=_describe(FilamentListParams, "date_to", "Format YYYY-MM-DD.")),
        ] = None,
        # Default 10, not the API's 20: enough for a spoken answer, lighter on context.
        limit: Annotated[int, Field(description=_describe(FilamentListParams, "limit"))] = 10,
        offset: Annotated[int, Field(description=_describe(FilamentListParams, "offset"))] = 0,
    ) -> str:
        """Find notes by keyword, tag and date, or list the newest. Shows short excerpts;
        use get_filament for a note's full text."""
        params = _validated(
            FilamentListParams,
            q=query,
            tags=tags or [],
            date_from=date_from,
            date_to=date_to,
            limit=limit,
            offset=offset,
        )
        page = await api.request(
            "GET", "filaments", params=params.model_dump(mode="json", exclude_none=True)
        )
        return formatting.search_results(page, has_query=params.q is not None)

    @mcp.tool(output_schema=None, annotations=READ_ONLY)
    async def get_filament(id: Id) -> str:
        """Read one note in full."""
        return formatting.full_filament(await api.request("GET", _note_path(id)))

    @mcp.tool(output_schema=None, annotations=OVERWRITES)
    async def update_filament(
        id: Id,
        title: Annotated[str | None, Field(description="New title. Omit to keep it.")] = None,
        body: Annotated[str | None, Field(description="New body. Omit to keep it.")] = None,
        tags: Annotated[
            list[str] | None,
            Field(description="Replaces all tags; [] removes them. Omit to keep them."),
        ] = None,
        dictation: Annotated[
            str | None,
            Field(
                description=_describe(
                    FilamentUpdate, "dictation", "Only the new words, sent with the new body."
                )
            ),
        ] = None,
    ) -> str:
        """Change a note's title, body or tags. Only the fields you send change. To add to
        a note, send the whole body with the new words appended at the end."""
        path = _note_path(id)
        sent = {
            name: value
            for name, value in {
                "title": title,
                "body": body,
                "tags": tags,
                "dictation": dictation,
            }.items()
            if value is not None
        }
        update = _validated(FilamentUpdate, **sent)
        changes = update.changes()
        payload = changes | ({"dictation": update.dictation} if dictation is not None else {})
        filament = await api.request("PATCH", path, json=payload)
        return formatting.updated(filament, changes)

    @mcp.tool(output_schema=None, annotations=DELETES)
    async def delete_filament(id: Id) -> str:
        """Delete a note. Only when the user explicitly asks."""
        return formatting.deleted(await api.request("DELETE", _note_path(id)))

    @mcp.tool(output_schema=None, annotations=READ_ONLY)
    async def list_tags() -> str:
        """All tags in use with how many notes have each, grouped by theme, most used
        first; then tags with no theme yet, then loose tags."""
        return formatting.tag_counts(await api.request("GET", "tags"))

    @mcp.tool(output_schema=None, annotations=DELETES)
    async def merge_tags(
        from_tag: Annotated[str, Field(description=_describe(TagMerge, "from_tag"))],
        into_tag: Annotated[str, Field(description=_describe(TagMerge, "into_tag"))],
    ) -> str:
        """Move every note from one tag to another and remove the first tag. Can't be
        undone: only after reading the merge back to the user and hearing yes."""
        data = _validated(TagMerge, from_tag=from_tag, into_tag=into_tag)
        result = await api.request("POST", "tags/merge", json=data.model_dump(mode="json"))
        return formatting.merged(result)

    @mcp.tool(output_schema=None, annotations=SETS_THEME)
    async def set_tag_theme(
        tags: Annotated[list[str], Field(description=_describe(ThemeAssign, "tags"))],
        theme: Annotated[
            str | None,
            Field(
                description=_describe(
                    ThemeAssign, "theme", "Leave out to mark the tags loose (no theme)."
                )
            ),
        ] = None,
    ) -> str:
        """Put tags in a theme, or mark them loose. Use it without asking when tidying
        themes after a save."""
        data = _validated(ThemeAssign, tags=tags, theme=theme, loose=theme is None)
        result = await api.request("POST", "themes/assign", json=data.model_dump(mode="json"))
        return formatting.theme_set(result)

    @mcp.tool(output_schema=None, annotations=SETS_THEME)
    async def rename_theme(
        theme: Annotated[str, Field(description=_describe(ThemeRename, "theme"))],
        new_name: Annotated[str, Field(description=_describe(ThemeRename, "new_name"))],
    ) -> str:
        """Rename a theme; its tags and colour stay. Use it without asking when tidying
        themes after a save."""
        data = _validated(ThemeRename, theme=theme, new_name=new_name)
        result = await api.request("POST", "themes/rename", json=data.model_dump(mode="json"))
        return formatting.theme_renamed(result)

    @mcp.tool(output_schema=None, annotations=READ_ONLY)
    async def get_writing_guide() -> str:
        """The user's writing guide: how to write and change notes in their voice. Read it
        before your first save or change in a conversation."""
        return formatting.guide(await api.request("GET", "guide"))

    @mcp.tool(output_schema=None, annotations=OVERWRITES)
    async def update_writing_guide(
        text: Annotated[str, Field(description=_describe(GuideUpdate, "text"))],
        version: Annotated[str, Field(description=_describe(GuideUpdate, "version"))],
    ) -> str:
        """Replace the whole writing guide. Only after reading the change back to the user
        and hearing yes."""
        data = _validated(GuideUpdate, text=text, version=version)
        await api.request("PUT", "guide", json=data.model_dump(mode="json"))
        return formatting.guide_updated()

    @mcp.tool(output_schema=None, annotations=READ_ONLY)
    async def list_dictations(
        limit: Annotated[int, Field(description=_describe(DictationListParams, "limit"))] = 5,
        offset: Annotated[int, Field(description=_describe(DictationListParams, "offset"))] = 0,
    ) -> str:
        """The user's recent dictations, each beside the note as it reads now. For a voice
        check: compare them, then suggest guide changes for the user to approve."""
        params = _validated(DictationListParams, limit=limit, offset=offset)
        page = await api.request("GET", "dictations", params=params.model_dump(mode="json"))
        return formatting.dictations(page)

    return mcp
