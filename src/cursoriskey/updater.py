"""Updates from GitHub Releases: check, download, and replace this copy.

Nothing happens without the user asking: the app checks when the button is
pressed, downloads only after the user says yes, never restarts itself, and
never touches the running copy until a complete file is on disk.
"""

from __future__ import annotations

import json
import logging
import os
import platform
import shutil
import stat
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

LOGGER = logging.getLogger(__name__)

REPO = "IGIFI-IT/CursorisKey"
API_URL = "https://api.github.com/repos/%s/releases/latest" % REPO
USER_AGENT = "CursorisKey-updater"
TIMEOUT = 10


class UpdateError(Exception):
    """Something the user should see in plain words."""


@dataclass
class UpdateInfo:
    version: str
    url: str
    size: int
    notes: str = ""
    page_url: str = ""


def parse_version(text: str) -> Tuple[int, ...]:
    """Turn "v1.2.3" or "1.2.3" into (1, 2, 3); junk becomes zeros."""
    cleaned = str(text or "").strip().lstrip("vV")
    parts = []
    for piece in cleaned.split("."):
        digits = "".join(ch for ch in piece if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def is_newer(latest: str, current: str) -> bool:
    return parse_version(latest) > parse_version(current)


def asset_name(platform: str | None = None) -> str:
    platform = sys.platform if platform is None else platform
    if platform.startswith("win"):
        return "CursorisKey-windows-x86_64.exe"
    if platform == "darwin":
        return "CursorisKey-macos.zip"
    return "CursorisKey-linux-x86_64"


def check(current: str, platform: str | None = None, opener=None, url: str = API_URL) -> Optional[UpdateInfo]:
    """Ask GitHub for the newest release. None means we are up to date."""
    opener = opener or urllib.request.urlopen
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"}
    )
    try:
        with opener(request, timeout=TIMEOUT) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise UpdateError("GitHub answered with %s; try again later" % exc.code)
    except urllib.error.URLError as exc:
        raise UpdateError("no connection to GitHub (%s)" % getattr(exc, "reason", exc))
    except (ValueError, OSError) as exc:
        raise UpdateError("could not read the answer from GitHub (%s)" % exc)

    version = str(payload.get("tag_name") or payload.get("name") or "")
    if not is_newer(version, current):
        return None

    wanted = asset_name(platform)
    for asset in payload.get("assets") or []:
        if asset.get("name") == wanted:
            return UpdateInfo(
                version=version.lstrip("vV"),
                url=asset.get("browser_download_url", ""),
                size=int(asset.get("size") or 0),
                notes=str(payload.get("body") or "")[:2000],
                page_url=str(payload.get("html_url") or ""),
            )
    raise UpdateError("release %s has no download for this system (%s)" % (version, wanted))


def download(info: UpdateInfo, directory=None, opener=None, progress=None) -> Path:
    """Download the release file and check it is all there."""
    opener = opener or urllib.request.urlopen
    target_dir = Path(directory) if directory else Path(tempfile.mkdtemp(prefix="cursoriskey-update-"))
    target_dir.mkdir(parents=True, exist_ok=True)
    name = os.path.basename(info.url.split("?")[0]) or asset_name()
    target = target_dir / name
    request = urllib.request.Request(info.url, headers={"User-Agent": USER_AGENT})
    total = 0
    try:
        with opener(request, timeout=60) as response, open(target, "wb") as handle:
            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                handle.write(chunk)
                total += len(chunk)
                if progress is not None:
                    progress(total, info.size)
    except urllib.error.URLError as exc:
        raise UpdateError("the download stopped (%s)" % getattr(exc, "reason", exc))
    except OSError as exc:
        raise UpdateError("could not write the download (%s)" % exc)

    if info.size and total != info.size:
        try:
            target.unlink()
        except OSError:
            pass
        raise UpdateError("the download is incomplete (%d of %d bytes)" % (total, info.size))
    return target


def apply_update(downloaded: Path, platform: str | None = None) -> str:
    """Replace this copy with the downloaded file. Returns a message for the user."""
    platform = sys.platform if platform is None else platform
    if not getattr(sys, "frozen", False):
        raise UpdateError("this copy runs from source; download the release by hand instead")
    current = Path(sys.executable)

    if platform.startswith("win"):
        backup = current.with_suffix(current.suffix + ".old")
        try:
            if backup.exists():
                backup.unlink()
            os.replace(current, backup)
            shutil.copy2(downloaded, current)
        except OSError as exc:
            raise UpdateError("could not replace the app while it is running (%s)" % exc)
        return "Updated. Close CursorisKey and open it again to use the new version."

    if platform == "darwin":
        bundle = current.parent.parent
        if bundle.suffix != ".app":
            raise UpdateError("could not find the app bundle to replace")
        parent = bundle.parent
        try:
            if downloaded.suffix == ".zip":
                shutil.unpack_archive(str(downloaded), str(parent))
                return "Updated. Close CursorisKey and open it again to use the new version."
            old = parent / (bundle.name + ".old")
            if old.exists():
                shutil.rmtree(old)
            os.rename(bundle, old)
            shutil.copytree(downloaded, bundle)
        except (OSError, shutil.Error) as exc:
            raise UpdateError("could not replace the app bundle (%s)" % exc)
        return "Updated. Close CursorisKey and open it again to use the new version."

    try:
        mode = current.stat().st_mode
        os.chmod(downloaded, mode | stat.S_IXUSR)
        os.replace(downloaded, current)
    except OSError as exc:
        raise UpdateError("could not replace the app file (%s)" % exc)
    return "Updated. Close CursorisKey and open it again to use the new version."


def platform_label(platform: str | None = None) -> str:
    platform = sys.platform if platform is None else platform
    if platform.startswith("win"):
        return "Windows"
    if platform == "darwin":
        return "macOS"
    return "Linux"


def machine_label() -> str:
    return "%s (%s)" % (platform_label(), platform.machine() or "unknown")
