"""Hard-delete filaments soft-deleted more than 30 days ago. Run nightly by host cron
(ops/filaments.cron), after a successful backup."""

from django.core.management.base import BaseCommand

from filaments.services import PURGE_AFTER_DAYS, purge_deleted_filaments


def _filaments(n: int) -> str:
    return f"{n} filament" if n == 1 else f"{n} filaments"


class Command(BaseCommand):
    help = f"Permanently delete filaments soft-deleted more than {PURGE_AFTER_DAYS} days ago."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report how many would be deleted; change nothing.",
        )

    def handle(self, *args, dry_run: bool = False, **options):
        count = purge_deleted_filaments(dry_run=dry_run)
        verb = "Would purge" if dry_run else "Purged"
        self.stdout.write(f"{verb} {_filaments(count)}")
