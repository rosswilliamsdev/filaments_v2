"""Mobile layout and accessibility pass (roadmap step 16)."""

import re
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from tests.test_web_detail import ORIGIN, make, path

pytestmark = pytest.mark.django_db

SOURCE_CSS = Path(__file__).resolve().parents[1] / "ui" / "tailwind" / "source.css"


@pytest.fixture
def web():
    client = Client()
    client.force_login(get_user_model().objects.create_user("ross", password="pw"))
    return client


def pane_headers(url: str) -> dict:
    return {"HX-Request": "true", "HX-Target": "detail-pane", "HX-Current-URL": ORIGIN + url}


# --- Single-column flow ---------------------------------------------------------------


def test_open_filament_sits_under_the_header_and_marks_the_pane_open(web):
    shelf = make("Shelf brackets")

    html = web.get(path(shelf)).text

    assert f'data-pane-open="{shelf.pk}"' in html
    assert "top-14 bottom-0" in html and "overscroll-contain" in html
    assert '<h1 id="detail-title" tabindex="-1"' in html


def test_not_found_also_marks_the_pane_open(web):
    html = web.get("/filaments/not-a-uuid").text

    assert 'data-pane-open="missing"' in html
    assert '<div id="detail-missing" tabindex="-1"' in html  # a focus target


def test_placeholder_has_no_open_marker(web):
    assert "data-pane-open" not in web.get("/").text


def test_pane_script_is_loaded_after_htmx(web):
    html = web.get("/").text

    assert '<script src="/static/js/pane.js" defer></script>' in html
    assert html.index("vendor/htmx.min.js") < html.index("js/pane.js")


def test_skip_link_targets_the_focusable_feed(web):
    html = web.get("/").text

    assert '<a href="#feed-results"' in html and "Skip to filaments" in html
    assert '<div id="feed-results" tabindex="-1"' in html
    assert html.index("Skip to filaments") < html.index('id="feed-search"')


# --- Phone tags: close and filter -------------------------------------------------------


def test_pane_request_to_another_feed_closes_and_returns_the_feed(web):
    shelf = make("Shelf brackets", tags=["printing"])
    make("Other", tags=["music"])

    response = web.get("/?tag=printing", headers=pane_headers(path(shelf)))

    html = response.text
    assert 'id="home-graph"' in html  # the pane closes to the tag graph
    results = re.search(r'<div id="feed-results" hx-swap-oob="innerHTML">(.*?)</ol>', html, re.S)
    assert results and "Shelf brackets" in results.group(1) and "Other" not in results.group(1)
    assert '<div id="feed-tag-inputs" hx-swap-oob="true">' in html
    assert 'value="printing"' in html
    assert response["HX-Push-Url"] == "/?tag=printing"


def test_close_to_the_same_feed_doesnt_resend_the_feed(web):
    shelf = make("Shelf brackets")

    html = web.get("/?q=shelf", headers=pane_headers(path(shelf) + "?q=shelf")).text

    assert 'id="feed-results"' not in html


# --- Titles -----------------------------------------------------------------------------


def test_full_page_titles(web):
    shelf = make("Shelf brackets")

    assert "<title>Filaments</title>" in web.get("/").text
    open_ = web.get(path(shelf)).text
    assert "<title>Shelf brackets · Filaments</title>" in open_
    assert open_.count("<title>") == 1
    assert "<title>Not found · Filaments</title>" in web.get("/filaments/not-a-uuid").text


def test_pane_responses_carry_the_title(web):
    shelf = make("Shelf brackets")

    opened = web.get(path(shelf), headers=pane_headers("/")).text
    closed = web.get("/", headers=pane_headers(path(shelf))).text
    editing = web.get(f"{path(shelf)}/edit", headers=pane_headers(path(shelf))).text

    assert "<title>Shelf brackets · Filaments</title>" in opened
    assert "<title>Filaments</title>" in closed
    assert "<title>Shelf brackets · Filaments</title>" in editing


def test_title_is_escaped(web):
    shelf = make("<b>bold</b>")

    html = web.get(path(shelf), headers=pane_headers("/")).text

    assert "<title>&lt;b&gt;bold&lt;/b&gt; · Filaments</title>" in html


# --- Contrast (WCAG AA) -------------------------------------------------------------------


def tokens() -> dict[str, str]:
    css = SOURCE_CSS.read_text(encoding="utf-8")
    return dict(re.findall(r"--color-([a-z0-9-]+):\s*(#[0-9a-fA-F]{6})", css))


def ratio(foreground: str, background: str) -> float:
    def luminance(hex_colour):
        channels = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    light, dark = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


# Every text/background pair the templates use for normal-size text.
TEXT_PAIRS = [
    ("neutral-700", "surface-page"),  # body
    ("neutral-500", "surface-raised"),  # feed metadata, counts
    ("neutral-500", "brand-50"),  # metadata on the selected card
    ("neutral-600", "surface-raised"),  # excerpts
    ("neutral-600", "surface-input"),  # placeholders
    ("neutral-600", "surface-page"),  # "What I said", the guide page's intro
    ("brand-700", "brand-100"),  # tags, secondary buttons
    ("brand-700", "brand-200"),  # tag hover
    ("brand-600", "surface-page"),  # links, ghost buttons
    ("white", "brand-600"),  # primary button
    ("white", "error"),  # destructive button
    ("error", "surface-page"),  # destructive ghost button
    ("error-strong", "error-light"),  # destructive ghost button, hovered
    ("error-strong", "error-light"),  # status errors, feed error, login error
    ("error-strong", "surface-page"),  # field errors
    ("success-strong", "surface-page"),  # "Saved"
    ("success-strong", "success-light"),  # the "Deleted …" notice
]


@pytest.mark.parametrize(("foreground", "background"), TEXT_PAIRS)
def test_text_contrast_is_aa(foreground, background):
    colours = tokens()

    assert ratio(colours[foreground], colours[background]) >= 4.5


# Step 20: label text on the dark /graph canvas: tag names, and theme names in their colour.
# Step 23: tag names rest softer and brighten when highlighted; theme names sit at an
# opacity, so they're checked as blended onto the canvas; loose tags' names use theme-none.
GRAPH_LABELS = [
    "graph-text",
    "graph-text-strong",
    "theme-none",
    *(f"theme-{slot}" for slot in range(12)),
]


@pytest.mark.parametrize("label", GRAPH_LABELS)
def test_graph_label_contrast_is_aa(label):
    colours = tokens()

    assert ratio(colours[label], colours["graph-bg"]) >= 4.5


def theme_label_opacity():
    css = re.sub(r"/\*.*?\*/", "", SOURCE_CSS.read_text(encoding="utf-8"), flags=re.S)
    # Every rule whose selector list ends in .graph-theme-label (the halo rule is one).
    blocks = re.findall(r"\.graph-theme-label\s*\{([^}]*)\}", css)
    opacity = re.compile(r"(?<![-\w])opacity:\s*([\d.]+)")
    found = [float(m) for block in blocks for m in opacity.findall(block)]
    return min(found, default=1.0)


def blend(foreground, background, alpha):
    fg, bg = (bytes.fromhex(c.lstrip("#")) for c in (foreground, background))
    mixed = (round(alpha * f + (1 - alpha) * b) for f, b in zip(fg, bg, strict=True))
    return "#" + "".join(f"{c:02x}" for c in mixed)


@pytest.mark.parametrize("slot", range(12))
def test_theme_label_contrast_at_its_opacity(slot):
    colours = tokens()
    shown = blend(colours[f"theme-{slot}"], colours["graph-bg"], theme_label_opacity())

    assert ratio(shown, colours["graph-bg"]) >= 4.5


def test_focus_ring_contrast():
    colours = tokens()

    assert ratio(colours["brand-500"], colours["surface-page"]) >= 3


def test_templates_use_strong_colours_for_text_on_tints():
    templates = Path(__file__).resolve().parents[1]
    offenders = []
    for template in list(templates.glob("ui/templates/**/*.html")) + list(
        templates.glob("accounts/templates/**/*.html")
    ):
        for line in template.read_text(encoding="utf-8").splitlines():
            if re.search(r"\btext-(error|success)\b(?!-)", line):
                offenders.append(f"{template.name}: {line.strip()[:80]}")
    assert offenders == []


# --- Touch ------------------------------------------------------------------------------


def test_touch_rules_in_the_stylesheet_source():
    css = SOURCE_CSS.read_text(encoding="utf-8")

    narrow = css[css.index("@media (width < 48rem)") :]
    assert "min-height: 2.75rem" in narrow and ".tag-hit::after" in narrow
    # The hit area never overlaps a neighbour (gap-2 = 8px, so at most 4px each side).
    hit = narrow[narrow.index(".tag-hit::after") :]
    assert "inset: 50% -0.25rem auto" in hit[: hit.index("}")]
    assert "body:has([data-pane-open]) .skip-link" in narrow
    assert "touch-action: manipulation" in css
    assert "@media (pointer: fine)" in css


def test_tags_and_chips_get_the_hit_area(web):
    shelf = make("Shelf brackets", tags=["art"])

    feed = web.get("/?tag=art").text
    pane = web.get(path(shelf), headers=pane_headers("/")).text

    assert 'class="tag tag-hit relative z-10' in feed  # card tag
    assert 'class="tag tag-hit gap-1' in feed  # filter chip
    assert "tag tag-hit hover:bg-brand-200 md:hidden" in pane


def test_fields_are_16px_on_phones(web):
    shelf = make()

    editor = web.get(f"{path(shelf)}/edit", headers=pane_headers(path(shelf))).text

    # .input/.edit-field default to text-base; the tags field is the only smaller one.
    assert "font-mono text-base md:text-sm" in editor
    assert "text-sm" not in re.search(r'<input id="edit-title"[^>]*>', editor, re.S).group(0)


def test_theme_color_and_zoom_allowed(web):
    html = web.get("/").text

    assert '<meta name="theme-color" content="#ffffff">' in html
    assert "maximum-scale" not in html and "user-scalable" not in html
