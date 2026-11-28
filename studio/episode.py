"""Episode directory manager, checkpoint state.json tracker, and production logger."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import yaml

from studio.config import StudioConfig, get_config
from studio.models import EpisodeConfig, PaperSourceSpec, STAGE_NAMES, TargetVideoSpec


EPISODE_SUBDIRS = (
    "research",
    "script",
    "storyboard",
    "manim",
    "blender",
    "audio",
    "remotion",
    "preview",
    "output",
    "reports",
)


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class EpisodeWorkspace:
    """Encapsulates isolated paths, checkpoint state, and audit logs for one episode."""

    def __init__(self, episode_id: str, cfg: StudioConfig | None = None) -> None:
        self.cfg = cfg or get_config()
        self.episode_id = episode_id
        self.root = self.cfg.episodes_dir / episode_id

    @property
    def config_path(self) -> Path:
        return self.root / "episode_config.yaml"

    @property
    def research_report_path(self) -> Path:
        return self.root / "research_report.md"

    @property
    def claims_ledger_path(self) -> Path:
        return self.root / "research" / "claims_ledger.yaml"

    @property
    def narration_path(self) -> Path:
        return self.root / "narration.md"

    @property
    def storyboard_path(self) -> Path:
        return self.root / "storyboard.yaml"

    @property
    def production_log_path(self) -> Path:
        return self.root / "production_log.md"

    @property
    def quality_report_path(self) -> Path:
        return self.root / "quality_report.md"

    @property
    def state_path(self) -> Path:
        return self.root / "state.json"

    def ensure_dirs(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        for sub in EPISODE_SUBDIRS:
            (self.root / sub).mkdir(parents=True, exist_ok=True)
        (self.root / "manim" / "renders").mkdir(parents=True, exist_ok=True)
        (self.root / "blender" / "renders").mkdir(parents=True, exist_ok=True)
        (self.root / "audio" / "tts").mkdir(parents=True, exist_ok=True)
        (self.root / "audio" / "sfx").mkdir(parents=True, exist_ok=True)
        (self.root / "preview" / "frames").mkdir(parents=True, exist_ok=True)

    def init_episode(
        self,
        title: str,
        paper_query: str = "",
        min_sec: float = 300.0,
        max_sec: float = 480.0,
        mode: str = "full_episode",
        user_requirements: str = "",
    ) -> EpisodeConfig:
        self.ensure_dirs()
        now = datetime.now(timezone.utc).isoformat()
        ep_cfg = EpisodeConfig(
            episode_id=self.episode_id,
            paper=PaperSourceSpec(title=title, query_or_url=paper_query),
            video=TargetVideoSpec(
                min_duration_sec=min_sec,
                max_duration_sec=max_sec,
                mode="short_test" if mode == "short_test" else "full_episode",
            ),
            user_requirements=user_requirements,
            created_at=now,
        )
        if not self.config_path.exists():
            self.config_path.write_text(
                yaml.safe_dump(ep_cfg.model_dump(), allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
        if not self.state_path.exists():
            init_state = {
                "episode_id": self.episode_id,
                "created_at": now,
                "stages": {
                    str(k): {"name": v, "status": "pending", "updated_at": None, "details": {}}
                    for k, v in STAGE_NAMES.items()
                },
                "shots": {},
            }
            self.save_state(init_state)
        if not self.production_log_path.exists():
            self.production_log_path.write_text(
                f"# Production Log — `{self.episode_id}`\n\n"
                f"- **Paper**: {title}\n"
                f"- **Created At**: `{now}`\n\n"
                f"## Stage Execution Timeline\n\n",
                encoding="utf-8",
            )
        self.append_log("INIT", f"Initialized isolated workspace at `{self.root}` (mode={mode}, {min_sec}-{max_sec}s).")
        return ep_cfg

    def load_config(self) -> EpisodeConfig:
        data = yaml.safe_load(self.config_path.read_text(encoding="utf-8"))
        return EpisodeConfig.model_validate(data)

    def load_state(self) -> dict:
        if not self.state_path.exists():
            raise FileNotFoundError(f"Episode state missing at {self.state_path}. Run init-episode first.")
        return json.loads(self.state_path.read_text(encoding="utf-8"))

    def save_state(self, state: dict) -> None:
        self.state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    def mark_stage(self, stage_num: int, status: str, details: dict | None = None) -> None:
        state = self.load_state()
        now = datetime.now(timezone.utc).isoformat()
        entry = state["stages"].setdefault(str(stage_num), {"name": STAGE_NAMES[stage_num]})
        entry["status"] = status
        entry["updated_at"] = now
        if details is not None:
            entry["details"] = details
        self.save_state(state)
        self.append_log(
            f"Stage {stage_num:02d} ({STAGE_NAMES[stage_num]})",
            f"Status -> **{status.upper()}**" + (f" | `{json.dumps(details, ensure_ascii=False)}`" if details else ""),
        )

    def is_shot_up_to_date(self, shot_id: str, category: str, source_hash: str, output_file: Path) -> bool:
        if not output_file.exists() or output_file.stat().st_size < 1024:
            return False
        state = self.load_state()
        rec = state.get("shots", {}).get(shot_id, {}).get(category)
        if not rec:
            return False
        return rec.get("source_hash") == source_hash and rec.get("output") == str(output_file)

    def record_shot_artifact(self, shot_id: str, category: str, source_hash: str, output_file: Path, meta: dict | None = None) -> None:
        state = self.load_state()
        shot_entry = state.setdefault("shots", {}).setdefault(shot_id, {})
        shot_entry[category] = {
            "source_hash": source_hash,
            "output": str(output_file),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "meta": meta or {},
        }
        self.save_state(state)

    def append_log(self, tag: str, message: str) -> None:
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        with self.production_log_path.open("a", encoding="utf-8") as f:
            f.write(f"- `[{ts}]` **{tag}**: {message}\n")
