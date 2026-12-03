"""/api/dictations: the user's recent dictations beside their notes, for a voice check."""

from django.utils import timezone
from ninja import Query, Router

from filaments import queries
from schemas import DictationItem, DictationList, DictationListParams

router = Router(tags=["dictations"])


@router.get("", response=DictationList)
def list_dictations(request, params: Query[DictationListParams]):
    """Newest first; dictations of soft-deleted filaments are left out."""
    page, total = queries.recent_dictations(params)
    return DictationList(
        items=[
            DictationItem(
                filament_id=dictation.filament_id,
                title=dictation.filament.title,
                body=dictation.filament.body,
                text=dictation.text,
                received_at=timezone.localtime(dictation.created_at),
            )
            for dictation in page
        ],
        total=total,
        limit=params.limit,
        offset=params.offset,
    )
