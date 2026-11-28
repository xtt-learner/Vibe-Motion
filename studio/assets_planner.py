"""Stage 5: Visual Asset Planning & Storyboard validation against claims ledger."""
from __future__ import annotations

import json
import yaml

from studio.episode import EpisodeWorkspace
from studio.models import ClaimsLedger, StoryboardSpec


def build_asset_plan(ep: EpisodeWorkspace) -> dict:
    if not ep.storyboard_path.exists():
        raise FileNotFoundError(f"Missing {ep.storyboard_path}. Complete Stage 4 first.")
    if not ep.narration_path.exists():
        raise FileNotFoundError(f"Missing {ep.narration_path}. Complete Stage 3 first.")

    sb_raw = yaml.safe_load(ep.storyboard_path.read_text(encoding="utf-8"))
    sb = StoryboardSpec.model_validate(sb_raw)
    ep_cfg = ep.load_config()

    valid_claim_ids: set[str] = set()
    unverified_terms: list[str] = []
    if ep.claims_ledger_path.exists():
        ledger = ClaimsLedger.model_validate(
            yaml.safe_load(ep.claims_ledger_path.read_text(encoding="utf-8"))
        )
        valid_claim_ids = {c.claim_id for c in ledger.claims if c.verified}
        unverified_terms = ledger.unverified_items

    manim_shots = []
    blender_shots = []
    shot_entries = []

    for shot in sb.shots:
        missing_claims = [cid for cid in shot.claim_ids if valid_claim_ids and cid not in valid_claim_ids]
        if missing_claims:
            raise ValueError(f"Shot {shot.shot_id} references unknown/unverified claim_ids: {missing_claims}")

        script_abs = ep.root / shot.script_path
        render_abs = (
            ep.root / "manim" / "renders" / f"{shot.shot_id}.mp4"
            if shot.engine == "manim"
            else ep.root / "blender" / "renders" / f"{shot.shot_id}.mp4"
        )
        tts_abs = ep.root / "audio" / "tts" / f"{shot.shot_id}.wav"

        entry = {
            "shot_id": shot.shot_id,
            "chapter": shot.chapter,
            "engine": shot.engine,
            "scene_name": shot.scene_name,
            "planned_duration_sec": shot.duration_sec,
            "script_path": str(script_abs),
            "render_output": str(render_abs),
            "tts_output": str(tts_abs),
            "sfx_cue": shot.sfx_cue,
            "claim_ids": shot.claim_ids,
        }
        shot_entries.append(entry)
        if shot.engine == "manim":
            manim_shots.append(shot.shot_id)
        else:
            blender_shots.append(shot.shot_id)

    planned_total = (
        (sb.intro.duration_sec if sb.intro.enabled else 0.0)
        + sum(s.duration_sec for s in sb.shots)
        + (sb.outro.duration_sec if sb.outro.enabled else 0.0)
    )

    plan = {
        "episode_id": ep.episode_id,
        "mode": ep_cfg.video.mode,
        "target_duration_window_sec": [ep_cfg.video.min_duration_sec, ep_cfg.video.max_duration_sec],
        "planned_total_duration_sec": round(planned_total, 2),
        "manim_shots": manim_shots,
        "blender_shots": blender_shots,
        "unverified_guard_count": len(unverified_terms),
        "shots": shot_entries,
    }
    out_file = ep.root / "storyboard" / "asset_plan.json"
    out_file.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    return plan
