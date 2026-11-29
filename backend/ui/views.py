from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView


class ShellView(LoginRequiredMixin, TemplateView):
    """The web UI's home page: the split-pane shell (feed and detail come in steps 13-14)."""

    template_name = "ui/shell.html"
