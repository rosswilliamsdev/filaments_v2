"""List (and with --apply, merge) existing tags that are spelling variants of each other.

A one-time cleanup for roadmap step 18; new close tags are refused on write from then on.
Each group of close tags is merged onto the one on the most live notes, then the oldest.
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Count, Q

from filaments import services
from filaments.models import Tag
from schemas import is_close


def close_groups() -> list[tuple[str, list[tuple[str, int]]]]:
    """[(into, [(from, live notes), …]), …] for every group of close tags."""
    tags = list(
        Tag.objects.annotate(live=Count("filaments", filter=Q(filaments__deleted_at__isnull=True)))
        .order_by("-live", "id")  # the first of a group is the one to keep
        .values_list("name", "live")
    )
    groups: list[list[tuple[str, int]]] = []
    for name, live in tags:
        # Only a tag close to the group's head joins it, and is merged into that head:
        # never a chain (horse <- house <- mouse would merge mouse into horse).
        group = next((g for g in groups if is_close(name, g[0][0])), None)
        if group is None:
            groups.append([(name, live)])
        else:
            group.append((name, live))
    return [(group[0][0], group[1:]) for group in groups if len(group) > 1]


class Command(BaseCommand):
    help = "List tags that are spelling variants of another tag; --apply merges them."

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply", action="store_true", help="Merge them (default: only list them)."
        )

    def handle(self, *args, apply: bool = False, **options):
        groups = close_groups()
        if not groups:
            self.stdout.write("No close tags.")
            return
        with transaction.atomic():
            for into, merges in groups:
                for source, live in merges:
                    noun = "note" if live == 1 else "notes"
                    self.stdout.write(f"{source} → {into} ({live} {noun})")
                    if apply:
                        services.merge_tags(source, into)
        self.stdout.write("Merged." if apply else "Nothing changed. Run with --apply to merge.")
