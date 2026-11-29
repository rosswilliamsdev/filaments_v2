from django.urls import path

from ui.views import ShellView

# Every view here needs a session (LoginRequiredMixin). Each new public path must also be
# added to edge/Caddyfile, or the tunnel answers it with 404.
urlpatterns = [
    path("", ShellView.as_view(), name="home"),
]
