from django.urls import path

from ui.graph import GraphView, TagThemeView, ThemeRenameView
from ui.views import (
    FeedView,
    FilamentDeleteView,
    FilamentEditView,
    FilamentOriginalView,
    GuideView,
    UploadView,
)

# Every view here needs a session (ui.views.HtmxLoginRequiredMixin, so signed-out HTMX
# requests reload at the login page). Each new public path must also be
# added to edge/Caddyfile, or the tunnel answers it with 404.
urlpatterns = [
    path("", FeedView.as_view(), name="home"),
    path("filaments/<str:pk>", FeedView.as_view(), name="filament"),
    path("filaments/<str:pk>/edit", FilamentEditView.as_view(), name="filament-edit"),
    path("filaments/<str:pk>/delete", FilamentDeleteView.as_view(), name="filament-delete"),
    path("filaments/<str:pk>/original", FilamentOriginalView.as_view(), name="filament-original"),
    path("guide", GuideView.as_view(), name="guide"),
    path("upload", UploadView.as_view(), name="upload"),
    path("graph", GraphView.as_view(), name="graph"),
    path("graph/themes", ThemeRenameView.as_view(), name="graph-themes"),
    path("graph/tags", TagThemeView.as_view(), name="graph-tags"),
]
