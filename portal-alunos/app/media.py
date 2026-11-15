"""Transforma links do YouTube, Vimeo e Google Drive em players embutidos."""
import re
from urllib.parse import parse_qs, urlparse

_YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def video_embed(url: str) -> str | None:
    url = (url or "").strip()
    if not url:
        return None
    try:
        u = urlparse(url if "://" in url else "https://" + url)
    except ValueError:
        return None
    host = (u.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    vid = None
    if host == "youtu.be":
        vid = u.path.lstrip("/").split("/")[0]
    elif host in ("youtube.com", "youtube-nocookie.com"):
        if u.path == "/watch":
            vid = parse_qs(u.query).get("v", [""])[0]
        else:
            parts = u.path.strip("/").split("/")
            if len(parts) >= 2 and parts[0] in ("embed", "shorts", "live", "v"):
                vid = parts[1]
    if vid and _YT_ID.match(vid):
        return f"https://www.youtube-nocookie.com/embed/{vid}?rel=0"
    if host == "vimeo.com":
        m = re.match(r"^/(\d+)", u.path)
        if m:
            return f"https://player.vimeo.com/video/{m.group(1)}"
    if host == "drive.google.com":
        m = re.search(r"/file/d/([A-Za-z0-9_-]+)", u.path)
        if m:
            return f"https://drive.google.com/file/d/{m.group(1)}/preview"
    return None


def safe_link(url: str) -> str:
    """Só aceita http(s); qualquer outra coisa vira vazio."""
    url = (url or "").strip()
    if not url:
        return ""
    # "javascript:", "data:" etc. são recusados; sem esquema vira https://
    if not re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:(?!\d)", url):
        url = "https://" + url
    return url[:500] if urlparse(url).scheme.lower() in ("http", "https") else ""
