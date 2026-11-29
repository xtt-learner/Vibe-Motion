"""Pydantic schemas for Episode Config, Claims Ledger, Storyboard, and Pipeline State."""
from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class PaperSourceSpec(BaseModel):
    title: str
    query_or_url: str = ""
    arxiv_id: str = ""
    authors: list[str] = Field(default_factory=list)
    venue: str = ""
    year: int | None = None
    project_url: str = ""
    code_url: str = ""


class TargetVideoSpec(BaseModel):
    language: str = "en-US"
    subtitle_mode: str = "bilingual_en_zh"
    min_duration_sec: float = 300.0
    max_duration_sec: float = 480.0
    width: int = 1920
    height: int = 1080
    fps: int = 30
    aspect_ratio: str = "16:9"
    mode: Literal["full_episode", "short_test"] = "full_episode"

    @field_validator("aspect_ratio", mode="before")
    @classmethod
    def normalize_aspect_ratio(cls, v: Any) -> str:
        if v == 969:  # YAML 1.1 sexagesimal 16:9
            return "16:9"
        return str(v)


class EpisodeConfig(BaseModel):
    episode_id: str
    paper: PaperSourceSpec
    video: TargetVideoSpec = Field(default_factory=TargetVideoSpec)
    user_requirements: str = ""
    created_at: str = ""


class ClaimEntry(BaseModel):
    claim_id: str
    statement: str
    source_locator: str
    verified: bool = True
    notes: str = ""


class ClaimsLedger(BaseModel):
    episode_id: str
    paper_title: str
    unverified_items: list[str] = Field(default_factory=list)
    unresolved_contradictions: list[str] = Field(default_factory=list)
    claims: list[ClaimEntry] = Field(default_factory=list)


class IntroSpec(BaseModel):
    enabled: bool = True
    duration_sec: float = 2.2
    badge: str = "PAPER VIDEO STUDIO · 论文可视化"
    headline: str
    subheadline: str


class OutroSpec(BaseModel):
    enabled: bool = True
    duration_sec: float = 2.3
    takeaway: str
    citation: str


class BlenderCGSpec(BaseModel):
    """Optional Stage 7 CG recipe; old storyboards need no new fields."""
    model_config = ConfigDict(extra="forbid")
    preset: Literal["all", "still", "draft", "cg_final"] = "all"
    overrides: dict[Literal["still", "draft", "cg_final"], dict[str, Any]] = Field(default_factory=dict)
    dependencies: list[str] = Field(default_factory=list)

    @field_validator("overrides")
    @classmethod
    def validate_overrides(cls, values):
        from studio.cg_config import resolve_cg_config
        for preset, settings in values.items():
            if "frame_count" in settings:
                raise ValueError("Stage 7 derives frame_count from shot duration and fps")
            if preset != "still" and "frames" in settings:
                raise ValueError("frames selects still PNGs only")
            resolve_cg_config(preset, settings, use_environment=False)
        return values


class ShotSpec(BaseModel):
    shot_id: str
    chapter: str
    engine: Literal["manim", "blender"]
    scene_name: str = ""
    script_path: str
    duration_sec: float = Field(gt=1.0, le=60.0)
    narration: str
    narration_zh: str = ""
    claim_ids: list[str] = Field(default_factory=list)
    visual_goal: str
    camera: str = "Static framed view"
    formula_latex: str = ""
    callout_label: str = ""
    sfx_cue: str = ""
    blender_mode: Literal["auto", "legacy", "cg"] = "auto"
    blender_cg: BlenderCGSpec | None = None

    @model_validator(mode="after")
    def check_manim_scene_name(self) -> "ShotSpec":
        if self.engine == "manim" and not self.scene_name:
            raise ValueError(f"Shot {self.shot_id} uses engine='manim' and requires scene_name.")
        if self.engine != "blender" and (self.blender_cg is not None or self.blender_mode != "auto"):
            raise ValueError("Blender CG settings require engine='blender'")
        if self.blender_mode == "legacy" and self.blender_cg is not None:
            raise ValueError("blender_cg conflicts with blender_mode='legacy'")
        return self


class StoryboardSpec(BaseModel):
    episode_id: str
    title: str
    subtitle: str = ""
    fps: int = 30
    width: int = 1920
    height: int = 1080
    intro: IntroSpec
    outro: OutroSpec
    shots: list[ShotSpec] = Field(min_length=1)


STAGE_NAMES: dict[int, str] = {
    1: "Paper Research",
    2: "Scientific Fact Checking",
    3: "Story & Script Generation",
    4: "Storyboard Design",
    5: "Visual Asset Planning",
    6: "Manim Animation",
    7: "Blender Animation",
    8: "Voice Generation",
    9: "Background Music & SFX",
    10: "Remotion Editing",
    11: "FFmpeg Rendering",
    12: "Independent Quality Review",
    13: "Automatic Fix & Re-render",
    14: "Final Delivery",
}
