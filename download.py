"""Download App Store assets (full-res screenshots + icon) and write info.md.

Usage:
    py download.py <app-store-url> [<app-store-url> ...]
    py download.py --file urls.txt
    py download.py --ipad <app-store-url>    # also download iPad screenshots

`--file` reads one URL per line; blank lines and lines starting with '#' are skipped.
`--ipad` additionally downloads iPad screenshots (saved as ipad_screenshot_NN.jpg).
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APPS_DIR = ROOT / "apps"

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"


def http_get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def parse_app_id(url: str) -> tuple[str, str]:
    m = re.search(r"/([a-z]{2})/app/[^/]+/id(\d+)", url)
    if not m:
        m2 = re.search(r"id(\d+)", url)
        if not m2:
            raise ValueError(f"Could not parse app id from URL: {url}")
        return "us", m2.group(1)
    return m.group(1), m.group(2)


def lookup(app_id: str, country: str) -> dict:
    url = f"https://itunes.apple.com/lookup?id={app_id}&country={country}"
    data = json.loads(http_get(url))
    if not data.get("results"):
        raise RuntimeError(f"No results from iTunes lookup for id={app_id}")
    return data["results"][0]


def hires_icon_url(artwork_url: str) -> str:
    return re.sub(r"/\d+x\d+[a-z]*\.(jpg|jpeg|png)", "/1024x1024bb.png", artwork_url)


def hires_screenshot_url(shot_url: str) -> str:
    # Rewrite trailing `<W>x<H>{suffix}.jpg` to a large width-preserving variant.
    # `2000x0w.jpg` asks the CDN for max width 2000, height auto, no letterboxing.
    return re.sub(r"/\d+x\d+[a-z]*\.(jpg|jpeg|png)", r"/2000x0w.\1", shot_url)


def sanitize(name: str) -> str:
    name = re.sub(r"[<>:\"/\\|?*]", "", name).strip()
    name = re.sub(r"\s+", " ", name)
    return name[:120] or "app"


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"  -> {dest.name}")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
        dest.write_bytes(r.read())


def write_info_md(app: dict, folder: Path, source_url: str) -> None:
    lines = [
        f"# {app.get('trackName', 'Unknown')}",
        "",
        f"- **Developer:** {app.get('artistName', '')}",
        f"- **Bundle ID:** {app.get('bundleId', '')}",
        f"- **Track ID:** {app.get('trackId', '')}",
        f"- **Category:** {app.get('primaryGenreName', '')}",
        f"- **Price:** {app.get('formattedPrice', '')} ({app.get('currency', '')})",
        f"- **Rating:** {app.get('averageUserRating', 'n/a')} ({app.get('userRatingCount', 0)} ratings)",
        f"- **Content rating:** {app.get('contentAdvisoryRating', '')}",
        f"- **Version:** {app.get('version', '')}",
        f"- **Released:** {app.get('releaseDate', '')}",
        f"- **Last updated:** {app.get('currentVersionReleaseDate', '')}",
        f"- **Size:** {app.get('fileSizeBytes', '')} bytes",
        f"- **Languages:** {', '.join(app.get('languageCodesISO2A', []))}",
        f"- **Min iOS:** {app.get('minimumOsVersion', '')}",
        f"- **Seller:** {app.get('sellerName', '')}",
        f"- **App Store URL:** {app.get('trackViewUrl', source_url)}",
        f"- **Seller URL:** {app.get('sellerUrl', '')}",
        "",
        "## Description",
        "",
        app.get("description", "").strip(),
        "",
    ]
    iaps = app.get("inAppPurchases") or []
    if iaps:
        lines += ["## In-App Purchases", ""] + [f"- {x}" for x in iaps] + [""]
    (folder / "info.md").write_text("\n".join(lines), encoding="utf-8")


def process_one(url: str, include_ipad: bool = False) -> bool:
    try:
        country, app_id = parse_app_id(url)
    except ValueError as e:
        print(f"[skip] {url}: {e}")
        return False
    print(f"\n=== {url}")
    print(f"App id: {app_id} (country: {country})")
    app = lookup(app_id, country)
    name = sanitize(app.get("trackName", f"app-{app_id}"))
    folder = APPS_DIR / name
    folder.mkdir(parents=True, exist_ok=True)
    print(f"Folder: {folder}")

    artwork = app.get("artworkUrl512") or app.get("artworkUrl100") or app.get("artworkUrl60")
    if artwork:
        try:
            download(hires_icon_url(artwork), folder / "icon.png")
        except Exception as e:
            print(f"  ! icon hires failed ({e}); falling back to original")
            download(artwork, folder / "icon.png")

    shots = app.get("screenshotUrls") or []
    for i, s in enumerate(shots, 1):
        hires = hires_screenshot_url(s)
        try:
            download(hires, folder / f"screenshot_{i:02d}.jpg")
        except Exception as e:
            print(f"  ! screenshot {i} hires failed ({e}); falling back to thumbnail")
            download(s, folder / f"screenshot_{i:02d}.jpg")

    ipad_shots = app.get("ipadScreenshotUrls") or [] if include_ipad else []
    for i, s in enumerate(ipad_shots, 1):
        hires = hires_screenshot_url(s)
        try:
            download(hires, folder / f"ipad_screenshot_{i:02d}.jpg")
        except Exception as e:
            print(f"  ! ipad screenshot {i} hires failed ({e}); falling back to thumbnail")
            download(s, folder / f"ipad_screenshot_{i:02d}.jpg")

    write_info_md(app, folder, url)
    summary = f"{len(shots)} iPhone screenshots"
    if include_ipad:
        summary += f", {len(ipad_shots)} iPad screenshots"
    print(f"Done: {summary}.")
    return True


def parse_args(args: list[str]) -> tuple[list[str], bool]:
    urls: list[str] = []
    include_ipad = False
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--file":
            if i + 1 >= len(args):
                raise SystemExit("--file requires a path")
            path = Path(args[i + 1])
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    urls.append(line)
            i += 2
        elif a == "--ipad":
            include_ipad = True
            i += 1
        else:
            urls.append(a)
            i += 1
    return urls, include_ipad


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    urls, include_ipad = parse_args(sys.argv[1:])
    if not urls:
        print("No URLs provided.")
        return 1
    ok = fail = 0
    for u in urls:
        try:
            if process_one(u, include_ipad=include_ipad):
                ok += 1
            else:
                fail += 1
        except Exception as e:
            print(f"[error] {u}: {e}")
            fail += 1
    print(f"\nSummary: {ok} ok, {fail} failed, {len(urls)} total.")
    return 0 if fail == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
