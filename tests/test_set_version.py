"""The build stamps the release tag into the package version."""

from pathlib import Path

import pytest

from scripts import set_version


def test_strips_the_v(tmp_path):
    path = tmp_path / "__init__.py"
    path.write_text('"""doc."""\n\n__version__ = "0.1.0"\n', encoding="utf-8")
    assert set_version.write("v1.2.3", path) == "1.2.3"
    assert '__version__ = "1.2.3"' in path.read_text(encoding="utf-8")
    assert '"""doc."""' in path.read_text(encoding="utf-8")


def test_rejects_junk(tmp_path):
    path = tmp_path / "__init__.py"
    path.write_text('__version__ = "0.1.0"\n', encoding="utf-8")
    with pytest.raises(SystemExit):
        set_version.write("main", path)
    assert '__version__ = "0.1.0"' in path.read_text(encoding="utf-8")
