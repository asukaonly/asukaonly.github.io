"""Finish a Hugo build for GitHub Pages after its media has been uploaded to R2."""

import argparse
import json
from pathlib import Path
import re
import shutil
from urllib.parse import quote, urlsplit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public", type=Path, help="Hugo output directory")
    parser.add_argument("media_base", help="public HTTPS URL of the R2 bucket")
    args = parser.parse_args()
    base = args.media_base.rstrip("/")
    if urlsplit(base).scheme != "https" or not urlsplit(base).hostname:
        parser.error("set R2_PUBLIC_BASE_URL to the HTTPS URL of the bucket")

    public = args.public.resolve()
    root = Path(__file__).resolve().parents[1]
    if public == root or not (public / "index.html").is_file():
        parser.error("expected a built Hugo site")
    host = (public / "CNAME").read_text().strip()
    media = json.loads((root / "data/generated_media.json").read_text())
    # PaperMod also emits media URLs in favicons, social cards, JSON-LD and RSS.
    urls = {}
    for path, entry in media.items():
        for spelling in {path, quote(path)}:
            urls[spelling] = base + entry["original"]
    pattern = re.compile(
        r"(?<![\w./:-])(?:https?://" + re.escape(host) + r")?"
        r"(?P<path>" + "|".join(map(re.escape, urls)) + r")"
        r"(?=$|[\s\"'<>?,#)]|&(?:quot|apos|gt|#34|#39);)"
    )
    for page in public.rglob("*"):
        if page.suffix not in {".html", ".xml", ".json"}:
            continue
        content = page.read_text()
        updated, count = pattern.subn(lambda m: urls[m["path"]], content)
        if count:
            page.write_text(updated)

    for path in media:
        (public / path.lstrip("/")).unlink(missing_ok=True)
    previews = public / "media/previews"
    if previews.is_dir():
        shutil.rmtree(previews)
    print(f"Prepared Pages with {len(media)} media files served from {base}.")


if __name__ == "__main__":
    main()
