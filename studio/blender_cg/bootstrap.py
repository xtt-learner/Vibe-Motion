"""Blender-only headless entry point. Scene scripts export build_scene(config)."""
import argparse
import json
from pathlib import Path
import runpy
import sys
import time

# Blender's embedded Python does not inherit the project's virtualenv.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import bpy
from studio.cg_config import valid_png
from studio.blender_cg.render_setup import (
    configure_cycles_gpu, configure_agx_color, setup_cinematic_compositor, select_cycles_device,
)


def write_report(path, data):
    path = Path(path)
    temporary = path.with_suffix(".partial.json")
    temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cg-config", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    job = json.loads(args.cg_config.read_text(encoding="utf-8"))
    scene = bpy.context.scene
    if job.get("probe"):
        scene.render.engine = "CYCLES"
        result = {"blender_version": bpy.app.version_string, **select_cycles_device(scene)}
        write_report(job["report"], result)
        return
    config = job["config"]
    started = time.monotonic()
    module = runpy.run_path(job["script"], run_name="_studio_cg_scene_")
    if not callable(module.get("build_scene")):
        raise RuntimeError("CG scripts must export build_scene(config); use the original entry point for legacy scripts")
    module["build_scene"](dict(config))
    scene = bpy.context.scene  # builders may reset factory settings
    if not scene.camera:
        raise RuntimeError("CG scene builder did not assign scene.camera")
    info = configure_cycles_gpu(scene, config["samples"], config["resolution"], config["fps"], config["motion_blur"])
    if config["backend"] != "AUTO":
        info = select_cycles_device(scene, config["backend"])
    engine = "CYCLES"
    if config["preset"] == "draft" and config["engine"] in ("auto", "eevee"):
        try:
            scene.render.engine = "BLENDER_EEVEE_NEXT"
            scene.eevee.taa_render_samples = config["samples"]
            engine = "BLENDER_EEVEE_NEXT"
        except (TypeError, AttributeError):
            scene.render.engine = "CYCLES"
            print("[CG] EEVEE Next unavailable; using Cycles preview", flush=True)
    configure_agx_color(scene)
    if not scene.use_nodes:
        setup_cinematic_compositor(scene)
    scene.frame_start, scene.frame_end, scene.frame_step = 1, config["frame_count"], 1
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.use_file_extension = True
    scene.render.use_overwrite, scene.render.use_placeholder = False, True
    frame_dir = Path(job["frames_dir"])
    frames = config["frames"] if config["preset"] == "still" else range(1, config["frame_count"] + 1)
    reused = 0
    for frame in frames:
        path = frame_dir / f"frame_{frame:04d}.png"
        if valid_png(path, config["resolution"]) and not job["force"]:
            reused += 1
        elif path.exists():
            path.unlink()  # only damaged placeholders (or explicitly forced frames)
    if config["preset"] == "still":
        for frame in frames:
            path = frame_dir / f"frame_{frame:04d}.png"
            if valid_png(path, config["resolution"]):
                continue
            scene.frame_set(frame)
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
    else:
        scene.render.filepath = str(frame_dir / "frame_")
        if reused < config["frame_count"]:
            bpy.ops.render.render(animation=True)
    missing = [f for f in frames if not valid_png(frame_dir / f"frame_{f:04d}.png", config["resolution"])]
    if missing:
        raise RuntimeError(f"Incomplete PNG sequence: {missing[:20]}")
    report = {"blender_version": bpy.app.version_string, "cycles_device": info,
              "engine": engine, "frames_reused": reused, "frames_total": len(frames),
              "render_elapsed_sec": round(time.monotonic() - started, 3)}
    write_report(job["report"], report)
    print("[CG] " + json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
