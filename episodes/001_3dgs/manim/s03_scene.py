"""Shot s03 (Manim): Demonstrate 3D Gaussian Position (mu), Scale (S), Rotation (R), and Opacity (alpha)."""
from __future__ import annotations

import numpy as np
from manim import *
from studio.manim_theme import (
    ACCENT_AMBER,
    ACCENT_CYAN,
    ACCENT_EMERALD,
    ACCENT_VIOLET,
    AXIS_X_COL,
    AXIS_Y_COL,
    AXIS_Z_COL,
    CN_FONT,
    STUDIO_GRID,
    TEXT_PRIMARY,
    make_formula_card,
    setup_studio_3d,
)


class Shot03GaussianParameters(ThreeDScene):
    def construct(self) -> None:
        setup_studio_3d(self, phi=64 * DEGREES, theta=-42 * DEGREES)

        axes = ThreeDAxes(
            x_range=[-4, 4, 1],
            y_range=[-4, 4, 1],
            z_range=[-2.5, 2.5, 1],
            x_length=7.8,
            y_length=7.8,
            z_length=4.8,
            axis_config={"stroke_width": 3.0},
        )
        axes.x_axis.set_color(AXIS_X_COL)
        axes.y_axis.set_color(AXIS_Y_COL)
        axes.z_axis.set_color(AXIS_Z_COL)

        # 3D Parametric Gaussian Ellipsoid surface
        ellipsoid = Surface(
            lambda u, v: np.array(
                [
                    1.1 * np.cos(u) * np.sin(v),
                    0.85 * np.sin(u) * np.sin(v),
                    0.65 * np.cos(v),
                ]
            ),
            u_range=[0, TAU],
            v_range=[0, PI],
            resolution=(22, 14),
            fill_color=ACCENT_CYAN,
            fill_opacity=0.62,
            stroke_color=ACCENT_CYAN,
            stroke_width=1.1,
            checkerboard_colors=[ACCENT_CYAN, "#0284C7"],
        ).shift(UP * 0.35)

        # HUD Formula Card: Covariance factorization Sigma = R S S^T R^T & alpha
        formula = MathTex(
            r"\boldsymbol{\Sigma} = ",
            r"\mathbf{R}",
            r"\mathbf{S}\mathbf{S}^T",
            r"\mathbf{R}^T",
            r",\quad \boldsymbol{\mu},\ \alpha",
            color=TEXT_PRIMARY,
        ).scale(0.74)
        formula[1].set_color(ACCENT_VIOLET)
        formula[2].set_color(ACCENT_AMBER)
        formula[3].set_color(ACCENT_VIOLET)
        formula_card = make_formula_card(formula, border_color=ACCENT_AMBER)
        formula_card.to_corner(UL, buff=0.52).shift(DOWN * 0.68)

        # Parameter Badges in top-right stack (bilingual EN + ZH, color-matched to live 3D transformations)
        tags = VGroup(
            Text("Position μ · 位置", font=CN_FONT, font_size=20, color=ACCENT_CYAN),
            Text("Scale S · 尺度", font=CN_FONT, font_size=20, color=ACCENT_AMBER),
            Text("Rotation R · 旋转", font=CN_FONT, font_size=20, color=ACCENT_VIOLET),
            Text("Opacity α · 透明度", font=CN_FONT, font_size=20, color=ACCENT_EMERALD),
        ).arrange(DOWN, aligned_edge=LEFT, buff=0.16)
        tags_card = make_formula_card(tags, border_color=STUDIO_GRID, buff=0.24)
        tags_card.to_corner(UR, buff=0.52).shift(DOWN * 0.68)

        self.add(axes, ellipsoid)
        self.add_fixed_in_frame_mobjects(formula_card, tags_card)
        self.begin_ambient_camera_rotation(rate=0.10)

        # 1. Position (mu) shift
        self.play(
            ellipsoid.animate.shift(RIGHT * 1.25 + UP * 0.45),
            Indicate(tags[0], color=ACCENT_CYAN, scale_factor=1.12),
            run_time=1.15,
        )
        # 2. Anisotropic Scale (S) stretch
        self.play(
            ellipsoid.animate.scale([1.65, 0.68, 0.82]).set_color(ACCENT_AMBER),
            Indicate(tags[1], color=ACCENT_AMBER, scale_factor=1.12),
            run_time=1.15,
        )
        # 3. 3D Rotation (R)
        self.play(
            Rotate(ellipsoid, angle=55 * DEGREES, axis=np.array([0.4, 0.5, 1.0])),
            ellipsoid.animate.set_color(ACCENT_VIOLET),
            Indicate(tags[2], color=ACCENT_VIOLET, scale_factor=1.12),
            run_time=1.15,
        )
        # 4. Opacity (alpha) modulation
        self.play(
            ellipsoid.animate.set_fill(ACCENT_EMERALD, opacity=0.18).set_stroke(ACCENT_EMERALD, opacity=0.35),
            Indicate(tags[3], color=ACCENT_EMERALD, scale_factor=1.12),
            run_time=0.75,
        )
        self.play(
            ellipsoid.animate.set_fill(ACCENT_CYAN, opacity=0.78).set_stroke(ACCENT_CYAN, opacity=0.9),
            run_time=0.75,
        )
        self.wait(0.4)
        self.stop_ambient_camera_rotation()
