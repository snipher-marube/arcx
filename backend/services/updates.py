"""Is there a newer ARCx? Asked once when the installed app starts.

It makes one request to GitHub, carrying no learner data: GitHub's "latest
release" page redirects to the newest version's tag, and the tag is all we read.
That page has no rate limit, unlike GitHub's API, which allows only 60 requests
an hour per internet address: a school's computers often share one. Without
internet the check fails quietly and nothing changes. ARCX_UPDATE_CHECK=0
turns it off (see config.py and docs/CHILD_SAFETY.md).

The result is kept here for the web app to show teachers and parents (see
routers/updates.py). Only the installed app checks; a checkout never does. A hub
(ARCX_HOST=0.0.0.0) never asks GitHub: it is updated with app packs by USB stick or
upload (services/packs.py), and its devices ask the hub (GET /api/update).
"""

from __future__ import annotations

import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass

from config import settings
from version import VERSION

REPO = "snipher-marube/arcx"
LATEST_URL = f"https://github.com/{REPO}/releases/latest"
_TAG = re.compile(r"/releases/tag/v(\d+\.\d+\.\d+)$")


@dataclass(frozen=True)
class Update:
    version: str
    page_url: str  # the release page, with notes and both installers
    download_url: str  # the installer for this computer's system


latest: Update | None = None  # set by check(), read by the web app


def parse_version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def installer_name(version: str, platform: str | None = None) -> str:
    """The release file for this system, as the release workflow names it."""
    if (platform or sys.platform) == "win32":
        return f"ARCxSetup-{version}.exe"
    return f"arcx_{version}_amd64.deb"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None  # keep the 302, so its Location can be read


def latest_version(timeout: float = 10.0) -> str | None:
    """The newest released version, or None if GitHub can't be reached or answers oddly."""
    opener = urllib.request.build_opener(_NoRedirect)
    request = urllib.request.Request(
        LATEST_URL, method="HEAD", headers={"User-Agent": f"arcx/{VERSION}"}
    )
    try:
        with opener.open(request, timeout=timeout):
            return None  # no redirect: no releases, or the page changed
    except urllib.error.HTTPError as e:
        location = e.headers.get("Location", "") if e.code in (301, 302, 303, 307) else ""
    except OSError:
        return None
    match = _TAG.search(location)
    return match.group(1) if match else None


def check(current: str = VERSION, find_latest=latest_version) -> Update | None:
    """Look for a newer version and remember it. Never raises."""
    global latest
    if settings.ARCX_HOST == "0.0.0.0":
        latest = None
        return None
    try:
        newest = find_latest()
        if newest is None or parse_version(newest) <= parse_version(current):
            latest = None
        else:
            latest = Update(
                version=newest,
                page_url=f"https://github.com/{REPO}/releases/tag/v{newest}",
                download_url=(
                    f"https://github.com/{REPO}/releases/download/v{newest}/"
                    + installer_name(newest)
                ),
            )
    except Exception:  # an update check must never stop the tutor
        latest = None
    return latest
