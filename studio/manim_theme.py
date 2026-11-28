"""Reusable PaperVideoStudio Manim color palette, typography, and layout helpers."""
from __future__ import annotations

from manim import *

STUDIO_BG = "#0B0F19"
STUDIO_PANEL = "#111827"
STUDIO_GRID = "#1E293B"
AXIS_X_COL = "#FB7185"
AXIS_Y_COL = "#34D399"
AXIS_Z_COL = "#38BDF8"
ACCENT_CYAN = "#38BDF8"
ACCENT_AMBER = "#F59E0B"
ACCENT_VIOLET = "#A78BFA"
ACCENT_EMERALD = "#34D399"
TEXT_PRIMARY = "#F8FAFC"
TEXT_SECONDARY = "#CBD5E1"
TEXT_MUTED = "#94A3B8"
CN_FONT = "Microsoft YaHei"


def setup_studio_2d(scene: Scene) -> None:
    """Apply dark-cosmos studio background to a 2D Manim scene."""
    scene.camera.background_color = STUDIO_BG


def setup_studio_3d(scene: ThreeDScene, phi: float = 65 * DEGREES, theta: float = -45 * DEGREES) -> None:
    """Apply dark-cosmos studio background and default camera orientation to a 3D Manim scene."""
    scene.camera.background_color = STUDIO_BG
    scene.set_camera_orientation(phi=phi, theta=theta)


def make_formula_card(tex_mobj: Mobject, border_color: str = ACCENT_CYAN, buff: float = 0.28) -> VGroup:
    """Wrap a MathTex/VGroup inside a translucent dark studio card."""
    box = SurroundingRectangle(
        tex_mobj,
        color=border_color,
        fill_color=STUDIO_PANEL,
        fill_opacity=0.88,
        stroke_width=1.8,
        corner_radius=0.16,
        buff=buff,
    )
    return VGroup(box, tex_mobj)
