"""/api/themes: put tags in a theme (or mark them loose), and rename a theme (step 20).

Each route is one MCP tool: `set_tag_theme` and `rename_theme`. Refusals are speakable
sentences; the MCP client passes them through as they are.
"""

from ninja import Router
from ninja.errors import HttpError

from filaments import services
from schemas import ErrorDetail, ThemeAssign, ThemeAssignOut, ThemeRename, ThemeRenameOut

router = Router(tags=["themes"])


@router.post("/assign", response={200: ThemeAssignOut, 404: ErrorDetail, 422: ErrorDetail})
def assign(request, data: ThemeAssign):
    try:
        theme = services.assign_theme(data.tags, data.theme, loose=data.loose)
    except services.TagNotFound as exc:
        raise HttpError(404, str(exc)) from None
    except services.ThemeError as exc:
        raise HttpError(422, str(exc)) from None
    return ThemeAssignOut(tags=data.tags, theme=theme.name if theme else None, loose=data.loose)


@router.post("/rename", response={200: ThemeRenameOut, 404: ErrorDetail, 422: ErrorDetail})
def rename(request, data: ThemeRename):
    try:
        old_name, new_name = services.rename_theme(data.theme, data.new_name)
    except services.ThemeNotFound as exc:
        raise HttpError(404, str(exc)) from None
    except services.ThemeError as exc:
        raise HttpError(422, str(exc)) from None
    return ThemeRenameOut(old_name=old_name, new_name=new_name)
