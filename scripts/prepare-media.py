"""Prepare responsive photo albums locally or on a macOS GitHub runner."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "static"
MANIFEST = ROOT / "data/generated_media.json"
ENCODER = ROOT / "scripts/photo-previews.m"
PHOTOS = {".jpg", ".jpeg", ".png"}
VIDEOS = {".mp4", ".mov", ".m4v", ".webm"}
MEDIA = PHOTOS | VIDEOS | {".avif", ".gif", ".svg", ".webp", ".ico"}


def fingerprint(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()[:24]


def make_previews(source, key, encoder, old):
    relative = Path("media/previews") / key
    directory = STATIC / relative
    if old and old.get("variants") and all(
        Path(v["src"]).parent.as_posix() == "/" + relative.as_posix()
        and (STATIC / v["src"].lstrip("/")).is_file() for v in old["variants"]
    ):
        return old
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent) as tmp:
        result = subprocess.check_output([encoder, source, tmp])
        entry = json.loads(result)
        directory.mkdir(exist_ok=True)
        for v in entry["variants"]:
            filename = v.pop("file")
            os.replace(Path(tmp) / filename, directory / filename)
            v["src"] = "/" + (relative / filename).as_posix()
    return entry


def stage(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():  # An identical photo can be used in multiple albums.
        return
    try:
        os.link(source, destination)
    except OSError:
        shutil.copyfile(source, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, help="empty directory for this build's R2 objects")
    args = parser.parse_args()
    if args.stage and args.stage.exists() and any(args.stage.iterdir()):
        parser.error("--stage must be an empty directory")
    previous = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    media = {}
    albums = json.loads((ROOT / "data/media_albums.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        encoder = Path(tmp) / "photo-previews"
        subprocess.run(["xcrun", "clang", "-fobjc-arc", "-O2", "-framework", "Foundation",
                        "-framework", "CoreImage", "-framework", "ImageIO", "-framework", "CoreGraphics",
                        str(ENCODER), "-o", str(encoder)], check=True)
        recipe = fingerprint(ENCODER)
        gallery_dirs = {STATIC / "img" / album for album in albums}
        for folder in gallery_dirs:
            if not folder.is_dir():
                raise FileNotFoundError(folder)
        # Include site icons and older illustrations, leaving generated previews out of the inputs.
        previews = STATIC / "media/previews"
        for source in sorted(STATIC.rglob("*")):
            ext = source.suffix.lower()
            if ext not in MEDIA or previews in source.parents or not source.is_file():
                continue
            digest = fingerprint(source)
            url = "/" + source.relative_to(STATIC).as_posix()
            entry = {}
            if ext in PHOTOS and gallery_dirs.intersection(source.parents):
                key = f"{recipe}-{digest}"
                entry = make_previews(source, key, encoder, previous.get(url))
            entry["original"] = f"/media/originals/{digest}{ext}"
            media[url] = entry
            if args.stage:
                stage(source, args.stage / entry["original"].lstrip("/"))
                for variant in entry.get("variants", []):
                    path = variant["src"].lstrip("/")
                    stage(STATIC / path, args.stage / path)
    # A failed conversion must never leave Hugo with a half-written manifest.
    with tempfile.NamedTemporaryFile(mode="w", dir=MANIFEST.parent, delete=False) as output:
        json.dump(media, output, indent=2, ensure_ascii=False, sort_keys=True)
        output.write("\n")
    os.replace(output.name, MANIFEST)
    print(f"Prepared {len(media)} media files ({len(albums)} preview album(s)).")


if __name__ == "__main__":
    main()
