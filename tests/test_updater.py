import io
import json

import pytest

from cursoriskey import updater


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def fake_opener(payload=None, body=b"", error=None):
    def opener(request, timeout=None):
        if error is not None:
            raise error
        if payload is not None:
            return FakeResponse(json.dumps(payload).encode("utf-8"))
        return FakeResponse(body)

    return opener


def test_versions_compare_the_way_a_person_expects():
    assert updater.parse_version("v1.0.1") == (1, 0, 1)
    assert updater.parse_version("1.1.5") == (1, 1, 5)
    assert updater.parse_version("2") == (2, 0, 0)
    assert updater.is_newer("v1.0.1", "1.0.0")
    assert updater.is_newer("1.1.5", "1.0.9")
    assert not updater.is_newer("1.0.0", "1.0.0")
    assert not updater.is_newer("v0.9.9", "1.0.0")


def test_the_asset_matches_the_platform():
    assert updater.asset_name("win32") == "CursorisKey-windows-x86_64.exe"
    assert updater.asset_name("darwin") == "CursorisKey-macos.zip"
    assert updater.asset_name("linux") == "CursorisKey-linux-x86_64"


def test_check_finds_a_newer_release():
    payload = {
        "tag_name": "v0.2.0",
        "body": "notes",
        "assets": [
            {"name": "CursorisKey-linux-x86_64", "browser_download_url": "https://example.test/linux", "size": 12}
        ],
    }
    info = updater.check("0.1.0", platform="linux", opener=fake_opener(payload))
    assert info is not None
    assert info.version == "0.2.0"
    assert info.url == "https://example.test/linux"


def test_check_says_when_we_are_up_to_date():
    payload = {"tag_name": "v0.1.0", "assets": []}
    assert updater.check("0.1.0", platform="linux", opener=fake_opener(payload)) is None


def test_check_reports_a_missing_asset_for_this_system():
    payload = {"tag_name": "v0.9.0", "assets": [{"name": "something-else", "browser_download_url": "x"}]}
    with pytest.raises(updater.UpdateError):
        updater.check("0.1.0", platform="linux", opener=fake_opener(payload))


def test_check_reports_a_dead_connection_in_words():
    import urllib.error

    error = urllib.error.URLError("no route to host")
    with pytest.raises(updater.UpdateError) as caught:
        updater.check("0.1.0", platform="linux", opener=fake_opener(error=error))
    assert "no connection" in str(caught.value)


def test_download_writes_the_file_and_checks_the_size(tmp_path):
    info = updater.UpdateInfo(version="0.2.0", url="https://example.test/CursorisKey-linux-x86_64", size=10)
    path = updater.download(info, directory=tmp_path, opener=fake_opener(body=b"0123456789"))
    assert path.read_bytes() == b"0123456789"


def test_a_short_download_is_rejected(tmp_path):
    info = updater.UpdateInfo(version="0.2.0", url="https://example.test/CursorisKey-linux-x86_64", size=99)
    with pytest.raises(updater.UpdateError) as caught:
        updater.download(info, directory=tmp_path, opener=fake_opener(body=b"0123456789"))
    assert "incomplete" in str(caught.value)


def test_apply_refuses_when_running_from_source(tmp_path):
    target = tmp_path / "CursorisKey"
    target.write_text("new")
    with pytest.raises(updater.UpdateError) as caught:
        updater.apply_update(target, platform="linux")
    assert "from source" in str(caught.value)


def test_check_keeps_the_release_page_url():
    payload = {
        "tag_name": "v0.3.0",
        "html_url": "https://github.com/IGIFI-IT/CursorisKey/releases/tag/v0.3.0",
        "assets": [
            {"name": "CursorisKey-linux-x86_64", "browser_download_url": "https://example.test/linux", "size": 5}
        ],
    }
    info = updater.check("0.2.0", platform="linux", opener=fake_opener(payload))
    assert info.page_url.endswith("/v0.3.0")
