import json
import zipfile

import pytest

from django.core.management import call_command, CommandError


def make_archive(tmp_path, prefix, names):
    manifest = {
        "preferences": {"fontPref": {"prefix": prefix}},
        "icons": [
            {"properties": {"name": name, "code": 0xe900 + index}}
            for index, name in enumerate(names)
        ],
    }
    archive_path = tmp_path / "icomoon.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("selection.json", json.dumps(manifest))
        archive.writestr("fonts/", b"")
        archive.writestr("fonts/icomoon.woff", b"new font")
    return str(archive_path)


@pytest.fixture
def webfont(settings, tmp_path):
    fontdir = tmp_path / "fonts"
    fontdir.mkdir()
    font = fontdir / "icomoon.woff"
    font.write_bytes(b"old font")
    stylesheet = tmp_path / "icons.scss"
    stylesheet.write_text("old stylesheet")
    settings.ICOMOON_WEBFONTS = {
        "Default": {"fontdir_path": fontdir, "csspart_path": stylesheet},
    }
    settings.ICOMOON_CSS_TEMPLATE = "icomoon/icon_map.scss"
    return font, stylesheet


@pytest.mark.parametrize("prefix,name", [
    ("icon-", "foo, bar"),
    ("icon-", "foo bar"),
    ("icon-", "foo$bar"),
    ("icon-", ""),
    ("bad prefix-", "home"),
    ("", "3d"),
])
def test_invalid_icon_preserves_installation(tmp_path, webfont, prefix, name):
    archive = make_archive(tmp_path, prefix, ["arrow", name])
    with pytest.raises(CommandError) as error:
        call_command("icomoon_deploy", "Default", archive)

    assert repr(prefix + name) in str(error.value)
    font, stylesheet = webfont
    assert font.read_bytes() == b"old font"
    assert stylesheet.read_text() == "old stylesheet"


@pytest.mark.parametrize("template,selector", [
    ("icomoon/icon_map.scss", "$icon-{}:"),
    ("icomoon/icon_map.css", ".icon-{}::before"),
])
def test_valid_prefixed_icons(tmp_path, settings, webfont, template, selector):
    settings.ICOMOON_CSS_TEMPLATE = template
    names = ["3d", "arrow-left", "user_2", "étoile"]
    archive = make_archive(tmp_path, "icon-", names)
    call_command("icomoon_deploy", "Default", archive)

    font, stylesheet = webfont
    assert font.read_bytes() == b"new font"
    content = stylesheet.read_text()
    for name in names:
        assert selector.format(name) in content
