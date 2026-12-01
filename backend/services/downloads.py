"""Downloading a big file over a poor connection, carrying on after a break.

Used for Ollama's installer (launcher.install_ai) and Math Tutor's own updates
(services/update_installer.py).
"""

from __future__ import annotations

import time
import urllib.error
import urllib.request
from pathlib import Path


def download(url: str, dest: Path, say=print, attempts: int = 5, wait: float = 5.0) -> bool:
    """Download `url` to `dest`, carrying on from where an earlier try stopped.

    The part already downloaded is kept in `dest` + ".part", so a lost connection or a
    closed window only loses the last few seconds. Returns False if every try failed.
    """
    part = dest.with_name(dest.name + ".part")
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, attempts + 1):
        have = part.stat().st_size if part.exists() else 0
        request = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
        try:
            with urllib.request.urlopen(request, timeout=30) as res:
                if res.status == 206:  # the server carries on from `have`
                    total = have + int(res.headers.get("Content-Length") or 0)
                    mode = "ab"
                else:  # a full download: start again
                    have, mode = 0, "wb"
                    total = int(res.headers.get("Content-Length") or 0)
                shown = -1
                with open(part, mode) as out:
                    while chunk := res.read(1 << 20):
                        out.write(chunk)
                        have += len(chunk)
                        if total:
                            percent = have * 100 // total
                            if percent // 10 > shown // 10:  # every 10%
                                say(f"  Downloaded {percent}%")
                                shown = percent
            if total and have < total:
                raise OSError("the download stopped early")
            part.replace(dest)
            return True
        except urllib.error.HTTPError as e:
            if e.code == 416:  # what was kept can't be continued: start again
                part.unlink(missing_ok=True)
            say(f"  The download failed ({e}).")
        except OSError as e:
            say(f"  The download stopped ({e}).")
        if attempt < attempts:
            say(f"  Trying again in {wait * attempt:.0f} seconds...")
            time.sleep(wait * attempt)
    return False
