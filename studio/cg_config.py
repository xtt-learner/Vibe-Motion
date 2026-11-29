"""Validated, bpy-independent CG settings and PNG checkpoint verification."""
from __future__ import annotations

import json
import os
import struct
import zlib
from pathlib import Path

PRESETS = {
    "still": dict(resolution=[1280, 720], fps=30, samples=32, engine="cycles", motion_blur=False),
    "draft": dict(resolution=[1280, 720], fps=30, samples=16, engine="auto", motion_blur=False),
    "cg_final": dict(resolution=[1920, 1080], fps=30, samples=128, engine="cycles", motion_blur=True),
}


def parse_frames(value: str) -> list[int]:
    try:
        frames = sorted(set(int(x.strip()) for x in value.split(",")))
    except (ValueError, AttributeError) as exc:
        raise ValueError("Frames must be comma-separated positive integers, e.g. 1,45,90") from exc
    if not frames or frames[0] < 1:
        raise ValueError("Frame numbers must be positive")
    return frames


def resolve_cg_config(preset: str | None, overrides: dict | None = None, *, use_environment: bool = True) -> dict:
    """CLI overrides > STUDIO_CG_CONFIG JSON object > named preset defaults.

    Called ONLY by the opt-in CG entry point; environment never changes legacy shots.
    """
    preset = preset or (os.getenv("STUDIO_CG_PRESET", "still") if use_environment else "still")
    if preset not in PRESETS:
        raise ValueError(f"Unknown CG preset: {preset}")
    config = {**PRESETS[preset], "frame_count": 60, "frames": [1], "backend": "AUTO"}
    settings = json.loads(os.getenv("STUDIO_CG_CONFIG", "{}")) if use_environment else {}
    if not isinstance(settings, dict):
        raise ValueError("STUDIO_CG_CONFIG must contain a JSON object")
    settings.update({k: v for k, v in (overrides or {}).items() if v is not None})
    unknown = settings.keys() - config.keys()
    if unknown:
        raise ValueError(f"Unknown CG settings: {sorted(unknown)}")
    config.update(settings)
    for key in ("samples", "frame_count", "fps"):
        if type(config[key]) is not int or config[key] <= 0:
            raise ValueError(f"{key} must be a positive integer")
    if config["fps"] not in (24, 30):
        raise ValueError("CG fps must be 24 or 30")
    resolution = config["resolution"]
    if not isinstance(resolution, (list, tuple)) or list(resolution) not in ([1280, 720], [1920, 1080], [3840, 2160]):
        raise ValueError("Resolution must be 1280x720, 1920x1080 or 3840x2160")
    config["resolution"] = list(resolution)
    if config["engine"] not in ("auto", "cycles", "eevee"):
        raise ValueError("Engine must be auto, cycles or eevee")
    if preset != "draft" and config["engine"] != "cycles":
        raise ValueError("still and cg_final require Cycles")
    if config["backend"] not in ("AUTO", "OPTIX", "CUDA", "HIP", "METAL", "CPU"):
        raise ValueError("Invalid Cycles backend")
    if type(config["motion_blur"]) is not bool:
        raise ValueError("motion_blur must be a boolean")
    frames = config["frames"]
    if not isinstance(frames, list) or not frames or any(type(f) is not int or f < 1 for f in frames):
        raise ValueError("frames must be a nonempty list of positive integers")
    config["frames"] = sorted(set(frames))
    config["preset"] = preset
    if preset == "still":
        config["frame_count"] = max(config["frame_count"], max(frames))
    return config


def valid_png(path: Path, resolution: list[int]) -> bool:
    """Check dimensions, every chunk CRC, compressed pixels and terminal IEND.

    Blender placeholders can be empty or partially written after a crash. A mere
    existence/size test would skip these forever and silently poison the MP4.
    """
    try:
        with path.open("rb") as stream:
            if stream.read(8) != b"\x89PNG\r\n\x1a\n":
                return False
            pixels = zlib.decompressobj()
            got_header = got_data = False
            expected_bytes = pixel_bytes = 0
            while header := stream.read(8):
                if len(header) != 8:
                    return False
                length, kind = struct.unpack(">I4s", header)
                data = stream.read(length)
                crc = stream.read(4)
                if len(data) != length or len(crc) != 4:
                    return False
                if struct.unpack(">I", crc)[0] != zlib.crc32(kind + data):
                    return False
                if kind == b"IHDR":
                    if len(data) != 13 or list(struct.unpack(">II", data[:8])) != list(resolution):
                        return False
                    width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", data)
                    # The pipeline emits non-interlaced RGB8; accept RGBA8 too.
                    if depth != 8 or color not in (2, 6) or compression or filtering or interlace:
                        return False
                    expected_bytes = (width * (3 if color == 2 else 4) + 1) * height
                    got_header = True
                elif kind == b"IDAT":
                    if not got_header:
                        return False
                    expanded = pixels.decompress(data, expected_bytes - pixel_bytes + 1)
                    row_bytes = expected_bytes // resolution[1]
                    first_filter = (-pixel_bytes) % row_bytes
                    if any(expanded[i] > 4 for i in range(first_filter, len(expanded), row_bytes)):
                        return False
                    pixel_bytes += len(expanded)
                    if pixel_bytes > expected_bytes:
                        return False
                    got_data = True
                elif kind == b"IEND":
                    return (got_header and got_data and pixels.eof and not pixels.unused_data
                            and pixel_bytes == expected_bytes and length == 0)
    except (OSError, ValueError, struct.error, zlib.error):
        pass
    return False
