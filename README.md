# app-store-screenshots-downloader

Small Python script that takes an Apple App Store URL and downloads the app's
screenshots and icon into a folder, along with an `info.md` containing the
app's metadata (name, developer, description, ratings, etc.).

Useful for collecting reference material when researching competitor apps,
building store-listing mockups, or archiving app pages.

## Requirements

- Python 3.10+ (standard library only — no `pip install` needed)

## Usage

Single app:

```
py download.py https://apps.apple.com/us/app/fake-live-stream-livebluff/id6478694870
```

Multiple apps at once:

```
py download.py <url1> <url2> <url3>
```

Batch from a file (one URL per line, `#` for comments):

```
py download.py --file urls.txt
```

Include iPad screenshots too (saved as `ipad_screenshot_NN.jpg`):

```
py download.py --ipad <url>
py download.py --ipad --file urls.txt
```

## Output

Each app gets its own folder under `apps/<App Name>/`:

```
apps/
└── Fake Live Stream - LiveBluff/
    ├── icon.png               # 1024x1024
    ├── screenshot_01.jpg      # up to 2000px wide
    ├── screenshot_02.jpg
    ├── ...
    └── info.md                # metadata + description
```

## How it works

- App ID is parsed from the URL.
- Metadata comes from Apple's public iTunes Lookup API
  (`https://itunes.apple.com/lookup?id=...`).
- Screenshot URLs returned by the API point to 392×696 thumbnails; the script
  rewrites them to `2000x0w.jpg` to request a higher-resolution version from
  Apple's image CDN.
- The icon URL is similarly rewritten to `1024x1024bb.png`.

No scraping, no auth, no API keys.

## Limitations

- iPhone screenshots by default; pass `--ipad` to also fetch iPad screenshots.
- Preview videos (the autoplay clips on app pages) are not downloaded — they
  are served as HLS and require `ffmpeg`.
- Apple's metadata is per-country; the script uses the country code from the
  URL (e.g. `/us/`), defaulting to `us`.

## License

MIT
