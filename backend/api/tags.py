"""/api/tags: tags in use with their counts and themes, and merging one tag into another."""

from ninja import Router
from ninja.errors import HttpError

from filaments import queries, services
from schemas import ErrorDetail, TagMerge, TagMergeOut, TagWithCount

router = Router(tags=["tags"])


@router.get("", response=list[TagWithCount])
def list_tags(request):
    return list(queries.tag_counts())


@router.post("/merge", response={200: TagMergeOut, 404: ErrorDetail, 422: ErrorDetail})
def merge_tags(request, data: TagMerge):
    """Move every note from `from_tag` to `into_tag` and delete `from_tag` (step 18)."""
    try:
        changed = services.merge_tags(data.from_tag, data.into_tag)
    except services.TagNotFound as exc:
        # The MCP client passes this "There's no tag …" detail through to Claude.
        raise HttpError(404, str(exc)) from None
    except services.TagMergeError as exc:
        raise HttpError(422, str(exc)) from None
    return TagMergeOut(from_tag=data.from_tag, into_tag=data.into_tag, changed=changed)
