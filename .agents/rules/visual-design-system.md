---
trigger: model_decision
description: Visual design system, color palette, typography, formula color-coding, and Manim/Blender/Remotion composition guidelines. Load whenever designing storyboards or writing Manim, Blender, or Remotion code.
---

# PaperVideoStudio Visual Design System

Inspired by 3Blue1Brown's clarity of mathematical storytelling, PaperVideoStudio maintains an independent dark-cosmos visual identity:

## 1. Color Tokens

| Semantic Role | Hex | Usage |
| :--- | :--- | :--- |
| `BG_DEEP` | `#0B0F19` | Primary canvas background across Manim, Blender world, and Remotion |
| `BG_PANEL` | `#111827` | Cards, formula callout plates, subtitle backdrop |
| `GRID_SUBTLE` | `#1E293B` | 2D/3D coordinate grid lines (low visual noise) |
| `AXIS_X` | `#FB7185` | X-axis / first spatial dimension |
| `AXIS_Y` | `#34D399` | Y-axis / second spatial dimension |
| `AXIS_Z` | `#38BDF8` | Z-axis / third spatial dimension |
| `ACCENT_CYAN` | `#38BDF8` | Primary focus object, position vector $\mu$, key highlights |
| `ACCENT_AMBER` | `#F59E0B` | Scale/covariance $S, \Sigma$, energy, key transformations |
| `ACCENT_VIOLET` | `#A78BFA` | Rotation $R, q$, secondary structure, neural/spherical harmonics |
| `ACCENT_EMERALD` | `#34D399` | Opacity $\alpha$, convergence, verified output |
| `TEXT_PRIMARY` | `#F8FAFC` | Main titles, equations, primary subtitles |
| `TEXT_MUTED` | `#94A3B8` | Secondary labels, citations, axis ticks |

## 2. Formula & Geometry Principles

- **Color-Code Variables**: When showing an equation such as $\Sigma = R S S^T R^T$, color $R$ in `#A78BFA` and $S$ in `#F59E0B`, matching the exact colors of the rotation gizmo and scale axes on the 3D ellipsoid.
- **Avoid Text Walls**: Never place paragraphs on screen. Use concise labels (`<= 6` words) and let spoken narration carry prose while visuals show transformation.
- **Safe Zones**: Reserve the bottom `160px` of the `1920x1080` frame for Remotion subtitles so Manim/Blender focal elements are never occluded.
