"""/api/guide: read and replace the writing guide Claude follows (add-voice-guide)."""

from ninja import Router
from ninja.errors import HttpError

from filaments import services
from filaments.models import WritingGuide
from schemas import ErrorDetail, GuideOut, GuideUpdate

router = Router(tags=["guide"])

STALE = "The guide changed since you read it"


def to_out(guide: WritingGuide) -> GuideOut:
    return GuideOut(text=guide.text, version=services.guide_version(guide))


@router.get("", response=GuideOut)
def get_guide(request):
    return to_out(services.get_guide())


@router.put("", response={200: GuideOut, 409: ErrorDetail})
def update_guide(request, data: GuideUpdate):
    """Replace the whole guide; 409 if it changed since `version` (nothing is written)."""
    try:
        guide = services.save_guide(data.text, expected_version=data.version)
    except services.GuideConflict:
        raise HttpError(409, STALE) from None
    return to_out(guide)
