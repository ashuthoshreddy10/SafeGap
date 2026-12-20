"""The landing page survives st.html's sanitiser (DOMPurify) and only shows files that exist in the repo."""
import json
import re
from pathlib import Path

from safegap import landing

MARKUP = re.compile(r"<[/\w]")  # DOMPurify drops a <style> or <script> whose text looks like markup


def test_css_is_one_style_tag_without_markup():
    css = landing.page_css()
    assert css.count("<style>") == 1 and css.endswith("</style>")
    assert not MARKUP.search(landing._inner(css))


def test_svg_moved_into_script_and_script_text_is_clean():
    body = landing.page_body()
    html_part, script = body.split("<script>", 1)
    assert "<svg" not in html_part                      # inline SVG would be stripped
    assert not MARKUP.search(script.removesuffix("</script>"))
    svgs = json.loads(re.search(r"const svg = (\[.*?\]);", script, re.S).group(1))
    assert len(svgs) == html_part.count("data-svg=") and all(s.startswith("<svg") for s in svgs)


def test_media_files_exist():
    root = Path(__file__).resolve().parents[1]
    for src in re.findall(r'(?:src|poster)="app/(static/[^"]+)"', landing.page_body()):
        assert (root / src).exists(), src
