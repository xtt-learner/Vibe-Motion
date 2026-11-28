"""Shot s01 (Manim): 3D Coordinate System & Spatial Point x / mu in R^3."""
from __future__ import annotations

import numpy as np
from manim import *
from studio.manim_theme import (
    ACCENT_AMBER,
    ACCENT_CYAN,
    AXIS_X_COL,
    AXIS_Y_COL,
    AXIS_Z_COL,
    STUDIO_GRID,
    TEXT_MUTED,
    TEXT_PRIMARY,
    make_formula_card,
    setup_studio_3d,
)


class Shot01AxesAndSpace(ThreeDScene):
    def construct(self) -> None:
        setup_studio_3d(self, phi=66 * DEGREES, theta=-48 * DEGREES)

        # Subtle XY reference plane grid
        grid = NumberPlane(
            x_range=[-4, 4, 1],
            y_range=[-4, 4, 1],
            x_length=8.0,
            y_length=8.0,
            background_line_style={
                "stroke_color": STUDIO_GRID,
                "stroke_width": 1.2,
                "stroke_opacity": 0.65,
            },
            axis_config={"stroke_opacity": 0.0},
        )

        axes = ThreeDAxes(
            x_range=[-4, 4, 1],
            y_range=[-4, 4, 1],
            z_range=[-3, 3, 1],
            x_length=8.0,
            y_length=8.0,
            z_length=5.6,
            axis_config={"stroke_width": 3.5, "include_tip": True, "tip_length": 0.24},
        )
        axes.x_axis.set_color(AXIS_X_COL)
        axes.y_axis.set_color(AXIS_Y_COL)
        axes.z_axis.set_color(AXIS_Z_COL)

        lbl_x = MathTex("X", color=AXIS_X_COL).scale(0.8).move_to(axes.c2p(4.35, 0, 0))
        lbl_y = MathTex("Y", color=AXIS_Y_COL).scale(0.8).move_to(axes.c2p(0, 4.35, 0))
        lbl_z = MathTex("Z", color=AXIS_Z_COL).scale(0.8).move_to(axes.c2p(0, 0, 3.3))

        # Spatial vector mu = (1.6, 1.2, 1.1) with dashed projection lines
        target_pt = axes.c2p(1.6, 1.2, 1.1)
        xy_pt = axes.c2p(1.6, 1.2, 0.0)
        vec_mu = Arrow3D(
            start=axes.c2p(0, 0, 0),
            end=target_pt,
            color=ACCENT_CYAN,
            thickness=0.025,
        )
        dot_mu = Dot3D(point=target_pt, radius=0.11, color=ACCENT_AMBER)
        drop_z = DashedLine(target_pt, xy_pt, color=TEXT_MUTED, stroke_width=2.0)
        drop_x = DashedLine(xy_pt, axes.c2p(1.6, 0, 0), color=AXIS_X_COL, stroke_opacity=0.6)
        drop_y = DashedLine(xy_pt, axes.c2p(0, 1.2, 0), color=AXIS_Y_COL, stroke_opacity=0.6)

        # HUD Formula Card (safe below top chapter pill & well above bottom subtitle zone)
        eq = MathTex(
            r"\mathbf{x}, \boldsymbol{\mu} \in \mathbb{R}^3",
            r"\quad (X, Y, Z)",
            color=TEXT_PRIMARY,
        ).scale(0.78)
        eq[0].set_color(ACCENT_CYAN)
        hud_card = make_formula_card(eq, border_color=ACCENT_CYAN)
        hud_card.to_corner(UL, buff=0.55).shift(DOWN * 0.72)

        self.begin_ambient_camera_rotation(rate=0.14)
        self.play(Create(grid), Create(axes), Write(lbl_x), Write(lbl_y), Write(lbl_z), run_time=1.5)
        self.add_fixed_in_frame_mobjects(hud_card)
        self.play(FadeIn(hud_card, shift=RIGHT * 0.2), run_time=0.6)
        self.play(
            Create(vec_mu),
            FadeIn(dot_mu, scale=0.5),
            Create(drop_z),
            Create(drop_x),
            Create(drop_y),
            run_time=1.4,
        )
        self.wait(1.4)
        self.stop_ambient_camera_rotation()
