import logging

from whitenoise.storage import CompressedManifestStaticFilesStorage

logger = logging.getLogger(__name__)


class StaticStorage(CompressedManifestStaticFilesStorage):
    """Hashed, compressed static files, without a 500 when the manifest is missing.

    The manifest is written by `collectstatic` when the image is built. Without it (e.g.
    `runserver` with DEBUG off), the stock storage raises on every `{% static %}`, which
    would break the login page Claude's OAuth sign-in uses. Here the plain name is used
    instead, and WhiteNoise serves it through the finders.
    """

    def stored_name(self, name):
        if not self.hashed_files:
            if not getattr(self, "_warned_no_manifest", False):
                logger.warning("No staticfiles manifest; serving unhashed names.")
                self._warned_no_manifest = True
            return name
        return super().stored_name(name)
