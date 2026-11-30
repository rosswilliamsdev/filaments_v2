"""Markdown rendering for the detail pane (no database)."""

from ui.markdown import render


def test_headings_emphasis_and_strikethrough():
    html = render("# Plan\n\n**2 kilos** of *PLA*, ~~ABS~~")

    assert "<h1>Plan</h1>" in html
    assert "<strong>2 kilos</strong>" in html and "<em>PLA</em>" in html
    assert "<s>ABS</s>" in html


def test_lists_quotes_and_code():
    html = render("- one\n- two\n\n1. first\n\n> quoted\n\n`inline`\n\n```python\nprint(1)\n```")

    assert "<ul>" in html and "<ol>" in html and "<blockquote>" in html
    assert "<code>inline</code>" in html
    assert '<pre><code class="language-python">print(1)' in html


def test_tables():
    html = render("| a | b |\n|---|---|\n| 1 | 2 |")

    assert "<table>" in html and "<td>1</td>" in html


def test_raw_html_is_text():
    html = render("<script>alert(1)</script>\n\nhi <img src=x onerror=alert(1)>")

    assert "<script" not in html and "<img" not in html
    assert "&lt;script&gt;" in html and "&lt;img src=x onerror=alert(1)&gt;" in html


def test_unsafe_links_are_not_links():
    for url in ("javascript:alert(1)", "JavaScript:alert(1)", "data:text/html,hi", "vbscript:x"):
        html = render(f"[click]({url}) <{url}>")

        assert "<a " not in html, url


def test_unsafe_images_are_not_images_or_links():
    html = render("![x](javascript:alert(1))")

    assert "<img" not in html and "<a " not in html


def test_images_become_links_and_are_never_loaded():
    html = render("![a cat](https://img.example/cat.png?id=1) ![](/local.png)")

    assert "<img" not in html
    assert (
        '<a href="https://img.example/cat.png?id=1" target="_blank" '
        'rel="noopener noreferrer">a cat</a>' in html
    )
    assert '<a href="/local.png">/local.png</a>' in html


def test_relative_and_fragment_links_stay_in_the_tab():
    html = render("[below](#notes) [other](/filaments/x) [far](//example.com/x)")

    assert '<a href="#notes">below</a>' in html
    assert '<a href="/filaments/x">other</a>' in html
    assert 'href="//example.com/x" target="_blank"' in html


def test_safe_links_open_in_a_new_tab():
    html = render("[docs](https://example.com) [mail](mailto:a@b.c) [rel](/filaments/x)")

    link = '<a href="https://example.com" target="_blank" rel="noopener noreferrer">docs</a>'
    assert link in html
    assert 'href="mailto:a@b.c"' in html and 'href="/filaments/x"' in html


def test_text_is_escaped():
    assert "a &amp; b &lt; c" in render("a & b < c")
