"""Reference snippet for PaperVideoStudio Manim scenes."""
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
TEXT_MUTED = "#94A3B8"
CN_FONT = "Microsoft YaHei"


def configure_studio_scene(scene: Scene) -> None:
    scene.camera.background_color = STUDIO_BG
