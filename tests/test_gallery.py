"""gallery/ is generated: every committed file must match gallery/build_gallery.py, with no
stale files left over, and every registered chip must be documented."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

import pytest
from test_readme import FIX, ROOT, diff, gallery

import mintchip as mc

GALLERY_README = ROOT / "gallery" / "README.md"


@pytest.fixture(scope="module")
def outputs() -> dict:
    return gallery().outputs()


def test_gallery_readme_matches_the_generator() -> None:
    text = GALLERY_README.read_text(encoding="utf-8")
    expected = gallery().documents()[GALLERY_README]
    assert text == expected, f"gallery/README.md is stale; {FIX}:\n{diff(text, expected)}"


def test_output_files_match_the_generator(outputs: dict) -> None:
    stale = [
        p for p, content in outputs.items() if not p.exists() or p.read_text("utf-8") != content
    ]
    assert not stale, f"{len(stale)} stale file(s), e.g. {stale[0].relative_to(ROOT)}; {FIX}"
    left = gallery().stale(outputs)
    assert not left, f"files the build no longer makes: {left[:3]}; {FIX}"


def test_every_chip_is_documented(outputs: dict) -> None:
    text = GALLERY_README.read_text(encoding="utf-8")
    index = (ROOT / "gallery/output/index.html").read_text(encoding="utf-8")
    baseline = (ROOT / "gallery/output/baseline.html").read_text(encoding="utf-8")
    for entry in mc.CATALOG:
        kind = entry["name"]
        assert f"[`{kind}`](#{kind})" in text, f"{kind} missing from gallery TOC"
        assert f'<a id="{kind}"></a>' in text, kind
        assert f"output/cards/{kind}_light.svg" in text, kind
        assert f"output/cards/{kind}_dark.svg" in text, kind
        assert f'id="{kind}"' in index and f">{kind}</div>" in baseline, kind


def test_gallery_links_live_pages() -> None:
    text = GALLERY_README.read_text(encoding="utf-8")
    assert "https://blaiszik.github.io/mintchip/" in text
    assert "https://blaiszik.github.io/mintchip/baseline.html" in text
    assert "(output/index.html)" not in text
    assert "(output/baseline.html)" not in text


def test_markdown_images_are_committed_files() -> None:
    text = GALLERY_README.read_text(encoding="utf-8")
    md_images = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text)
    img_srcs = re.findall(r'<img\b[^>]*\bsrc="([^"]+)"', text)
    source_srcs = re.findall(r'<source\b[^>]*\bsrcset="([^"]+)"', text)
    images = md_images + img_srcs + source_srcs
    assert images, "gallery/README.md shows images"
    for src in images:
        assert not src.startswith(("data:", "http")), src
        assert (GALLERY_README.parent / src).is_file(), src
    for src in img_srcs:
        if src.endswith(".svg"):
            assert src.endswith("_light.svg"), f"fallback <img> must be static light SVG: {src}"


def test_standalone_chips_adapt_to_light_and_dark(outputs: dict) -> None:
    svgs = [p for p in outputs if p.suffix == ".svg"]
    assert svgs
    for path in svgs:
        content = outputs[path]
        if path.stem.endswith(("_light", "_dark")):
            assert "prefers-color-scheme:dark" not in content, path.name
        else:
            assert "prefers-color-scheme:dark" in content, path.name
        ET.fromstring(content)  # well-formed, so GitHub's image proxy will serve it


def test_composed_images_show_chips_at_their_real_size(outputs: dict) -> None:
    g = gallery()
    for path, content in outputs.items():
        if path.parent.name not in ("pairs", "cards") and not path.name.startswith("catalog"):
            continue
        root = ET.fromstring(content)
        assert root.get("font-size") == f"{g.FS:g}"
        nested = [el for el in root.iter() if el.tag.endswith("svg") and el is not root]
        for el in nested:
            w = float(el.get("viewBox").split()[2])
            assert float(el.get("height")) == g.FS, path.name
            assert abs(float(el.get("width")) - w / 16 * g.FS) < 0.01, path.name


def test_index_is_a_mintchip_document(outputs: dict) -> None:
    page = outputs[ROOT / "gallery/output/index.html"]
    assert mc.css() in page and 'class="mc-doc"' in page
    assert 'class="mc-bar"' in page
    for scheme in ("", "light", "dark", "mint", "mint_dark"):
        assert f'data-set-scheme="{scheme}"' in page
    assert 'class="mc-copy"' in page
    assert "<script src=" not in page and 'href="http' not in page
    ids = re.findall(r' id="(mc-[0-9a-f]{8}-\d+)"', page)
    assert ids and len(ids) == len(set(ids)), "popover ids are unique"
