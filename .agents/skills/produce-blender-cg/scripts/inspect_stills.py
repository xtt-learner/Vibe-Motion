"""Make a diagnostic contact sheet from existing Stage 7 stills. Run at repo root."""
import argparse
import hashlib
import re
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

FRAME = re.compile(r"(?:frame_|f)([0-9]+)\.png", re.I)
WIDTH, HEIGHT, GAP, LABEL = 384, 216, 12, 34


def within(root, name):
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"Path escapes {root.name}: {name}")
    return path


def numbered(paths):
    result = {}
    for path in paths:
        match = FRAME.fullmatch(path.name)
        if not match or not path.is_file():
            raise ValueError(f"Expected fNNN.png or frame_NNNN.png: {path}")
        frame = int(match[1])
        if frame < 1 or frame in result:
            raise ValueError(f"Invalid or ambiguous frame {frame} in {path.parent}")
        result[frame] = path
    return result


def review(episode, frames, compare, focus):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", episode):
        raise ValueError("Use a single episode ID")
    root = Path.cwd() / "episodes" / episode
    if not root.is_dir() or root.resolve() != root:
        raise ValueError(f"Expected local episode directory: {root}")
    if not all(0 <= c <= 1 for c in focus):
        raise ValueError("Focus coordinates must be in [0,1]")
    source = numbered(within(root, f) for f in frames)
    if len({p.parent for p in source.values()}) != 1:
        raise ValueError("Choose one source directory. Use --compare for another version.")
    if len(source) > 12:
        raise ValueError("Choose up to 12 keyframes per sheet")
    versions = [source]
    if compare:
        folder = within(root, compare)
        if not folder.is_dir() or folder == next(iter(source.values())).parent:
            raise ValueError("Choose a different comparison directory")
        versions.append(numbered(within(root, p) for p in folder.iterdir()
                                 if (m := FRAME.fullmatch(p.name)) and int(m[1]) in source))

    rows = len(source) * len(versions)
    sheet = Image.new("RGB", (3 * WIDTH + 4 * GAP, rows * (HEIGHT + LABEL) + GAP), "#13171d")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for index, frame in enumerate(sorted(source)):
        size = None
        for v, mapping in enumerate(versions):
            if frame not in mapping:
                raise ValueError(f"Missing comparison for frame {frame}")
            path = mapping[frame]
            with Image.open(path, formats=["PNG"]) as png:
                png.verify()
            with Image.open(path, formats=["PNG"]) as png:
                if size and png.size != size:
                    raise ValueError(f"Resolution mismatch at frame {frame}")
                size = png.size
                rgb = png.convert("RGB")
            w, h = size
            x = max(0, min(w - WIDTH, round(w * focus[0]) - WIDTH // 2))
            y = max(0, min(h - HEIGHT, round(h * focus[1]) - HEIGHT // 2))
            detail = rgb.crop((x, y, min(x + WIDTH, w), min(y + HEIGHT, h)))
            thumb = ImageOps.contain(rgb, (WIDTH, HEIGHT), Image.Resampling.LANCZOS)
            row = index * len(versions) + v
            top = row * (HEIGHT + LABEL)
            label = f"{'AB'[v]}  f{frame:04d}  {w} x {h}   {str(path.parent.relative_to(root))[-31:]}"
            for col, (image, title) in enumerate([
                (thumb, label), (ImageOps.grayscale(thumb), "VALUE"),
                (detail, f"1:1   x {x}   y {y}"),
            ]):
                left = GAP + col * (WIDTH + GAP)
                draw.text((left, top + 11), title, font=font, fill="#d7e6f3")
                sheet.paste(image, (left + (WIDTH - image.width) // 2,
                                    top + LABEL + (HEIGHT - image.height) // 2))
    output = root / "reports" / "still_review"
    if output.resolve() != output:
        raise ValueError("Refusing a redirected review directory")
    output.mkdir(parents=True, exist_ok=True)
    encoded = BytesIO()
    sheet.save(encoded, format="PNG")
    data = encoded.getvalue()
    dest = output / f"sheet_{hashlib.sha256(data).hexdigest()[:16]}.png"
    if dest.is_symlink():
        raise ValueError("Refusing a redirected review file")
    if not dest.exists():
        with dest.open("xb") as stream:
            stream.write(data)
    elif dest.read_bytes() != data:
        raise ValueError(f"Existing review differs: {dest}")
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode")
    parser.add_argument("frames", nargs="+", help="Episode-relative fNNN.png or frame_NNNN.png")
    parser.add_argument("--compare", help="Second directory of equally sized PNGs, episode-relative")
    parser.add_argument("--focus", nargs=2, type=float, default=(.5, .5), metavar=("X", "Y"),
                        help="Normalized center of detail crop, from top left")
    args = parser.parse_args()
    try:
        print(review(args.episode, args.frames, args.compare, args.focus))
    except (ValueError, OSError, SyntaxError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
