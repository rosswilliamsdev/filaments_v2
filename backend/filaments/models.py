import uuid

from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector, SearchVectorField
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone


class Tag(models.Model):
    """A tag name. Normalization (see `schemas.tags.normalize_tag`) happens in the schemas
    package before writes; the constraints here are only a backstop."""

    name = models.CharField(max_length=50, unique=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(name=Lower("name")),
                name="tag_name_lowercase",
            ),
            models.CheckConstraint(
                condition=models.Q(name__regex=r"^\S+$"),
                name="tag_name_no_whitespace",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class ActiveFilamentManager(models.Manager):
    """Default manager: hides soft-deleted filaments, including via `tag.filaments`."""

    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


class Filament(models.Model):
    class Source(models.TextChoices):
        CLAUDE = "claude", "Claude"
        WEB = "web", "Web"
        UPLOAD = "upload", "Upload"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200)
    body = models.TextField()
    # No default: every write path must say where the filament came from.
    source = models.CharField(max_length=10, choices=Source)
    tags = models.ManyToManyField(Tag, related_name="filaments", blank=True)

    # Computed by Postgres on every write. Tags are deliberately not included:
    # a generated column can only read its own row (keyword-to-tag matching is step 5).
    search_vector = models.GeneratedField(
        expression=SearchVector("title", weight="A", config="english")
        + SearchVector("body", weight="B", config="english"),
        output_field=SearchVectorField(),
        db_persist=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    objects = ActiveFilamentManager()  # declared first, so it's the default manager
    all_objects = models.Manager()  # noqa: DJ012 - a second manager, not a field

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            GinIndex(fields=["search_vector"], name="filament_search_vector_gin"),
            models.Index(fields=["created_at"], name="filament_created_at_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(title__regex=r"\S"),
                name="filament_title_not_blank",
            ),
            models.CheckConstraint(
                condition=models.Q(body__regex=r"\S"),
                name="filament_body_not_blank",
            ),
            models.CheckConstraint(
                condition=models.Q(source__in=["claude", "web", "upload"]),
                name="filament_source_valid",
            ),
        ]

    def __str__(self) -> str:
        return self.title

    def soft_delete(self) -> None:
        self.deleted_at = timezone.now()
        self.save(update_fields=["deleted_at"])

    @property
    def original_filename(self) -> str | None:
        """The uploaded file's name, or None. Read with `select_related("original")` (and
        `defer("original__data")`) in lists, or each row costs a query."""
        try:
            return self.original.filename
        except Original.DoesNotExist:
            return None


class Dictation(models.Model):
    """The user's words exactly as Claude received them, for one capture or addition.

    Never edited and never searched (not in `search_vector` or `queries.py`). Added only
    with a create or update through the API; deleted only with its filament (the purge).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    filament = models.ForeignKey(Filament, on_delete=models.CASCADE, related_name="dictations")
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["created_at"], name="dictation_created_at_idx")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(text__regex=r"\S"),
                name="dictation_text_not_blank",
            ),
        ]

    def __str__(self) -> str:
        return f"Dictation for {self.filament_id} at {self.created_at:%Y-%m-%d %H:%M}"


class Original(models.Model):
    """The file a filament was uploaded from, kept exactly as received (step 19).

    Read-only: editing the filament never touches it. At most one per filament (the
    one-to-one is the primary key). Stored in Postgres so `pg_dump` backs it up; removed
    with its filament by the purge (CASCADE). Only the download view reads `data`.
    """

    class Kind(models.TextChoices):
        MARKDOWN = "markdown", "Markdown"
        PDF = "pdf", "PDF"

    filament = models.OneToOneField(
        Filament, on_delete=models.CASCADE, primary_key=True, related_name="original"
    )
    filename = models.CharField(max_length=255)
    kind = models.CharField(max_length=10, choices=Kind)
    size = models.PositiveIntegerField()
    data = models.BinaryField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(kind__in=["markdown", "pdf"]),
                name="original_kind_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(filename__regex=r"\S"),
                name="original_filename_not_blank",
            ),
        ]

    def __str__(self) -> str:
        return self.filename


class WritingGuide(models.Model):
    """The one writing guide Claude follows (a single row, id 1).

    `updated_at` is the version: a save based on an older one is refused, so Claude's
    change never overwrites the web UI's, or the other way round.
    """

    SINGLETON_ID = 1

    id = models.PositiveSmallIntegerField(primary_key=True, default=SINGLETON_ID)
    text = models.TextField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(id=1), name="writing_guide_single_row"),
            models.CheckConstraint(
                condition=models.Q(text__regex=r"\S"), name="writing_guide_not_blank"
            ),
        ]

    def __str__(self) -> str:
        return "Writing guide"
