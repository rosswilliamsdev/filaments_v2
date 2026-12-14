"""Shared Pydantic schemas used by the Ninja API and the MCP server.

Must not import Django: the MCP server installs this package on its own.
"""

from schemas.common import ErrorDetail, HealthStatus
from schemas.filaments import (
    MAX_DICTATION_LENGTH,
    DictationItem,
    DictationList,
    DictationListParams,
    FilamentCreate,
    FilamentList,
    FilamentListParams,
    FilamentOut,
    FilamentUpdate,
)
from schemas.guide import MAX_GUIDE_LENGTH, GuideOut, GuideUpdate
from schemas.tags import (
    MAX_TAG_LENGTH,
    MAX_TAGS,
    MAX_THEME_NAME_LENGTH,
    MAX_THEMES,
    TagMerge,
    TagMergeOut,
    TagWithCount,
    ThemeAssign,
    ThemeAssignOut,
    ThemeRename,
    ThemeRenameOut,
    close_tag_message,
    is_close,
    normalize_tag,
    normalize_tags,
    tag_key,
)

__all__ = [
    "MAX_DICTATION_LENGTH",
    "MAX_GUIDE_LENGTH",
    "MAX_TAGS",
    "MAX_TAG_LENGTH",
    "MAX_THEMES",
    "MAX_THEME_NAME_LENGTH",
    "DictationItem",
    "DictationList",
    "DictationListParams",
    "ErrorDetail",
    "FilamentCreate",
    "GuideOut",
    "GuideUpdate",
    "FilamentList",
    "FilamentListParams",
    "FilamentOut",
    "FilamentUpdate",
    "HealthStatus",
    "TagMerge",
    "TagMergeOut",
    "TagWithCount",
    "ThemeAssign",
    "ThemeAssignOut",
    "ThemeRename",
    "ThemeRenameOut",
    "close_tag_message",
    "is_close",
    "normalize_tag",
    "normalize_tags",
    "tag_key",
]
