---
trigger: always_on
---

# Scientific Integrity & Source Traceability Rules

1. **Primary Source Grounding**: Always read the original paper (arXiv PDF/HTML, official project page, or user-supplied PDF) before writing scripts or designing animations.
2. **Claim Traceability**: Every quantitative metric, architectural mechanism, equation, and comparative claim in `narration.md` and `storyboard.yaml` must map to a verified entry in `research_report.md` citing section, equation, figure, or table numbers.
3. **Zero Fabrication**: Never invent intermediate steps, loss terms, or geometric behaviors not present in the paper. Simplified pedagogical analogies (e.g. comparing a 3D Gaussian to a glowing translucent cloud) must be explicitly framed as visual analogies while keeping the underlying math exact.
4. **Unverified Marker**: Any ambiguity or missing detail must be tagged `[UNVERIFIED]` in `research_report.md` and excluded from definitive narration assertions.
5. **No Generative AI Video for Core Visuals**: Never use text-to-video diffusion models for scientific animations or primary visuals. Use deterministic programmatic engines: **Manim** (2D math/diagrams/equations), **Blender** (3D scenes/ellipsoids/point clouds/cameras), **Remotion** (compositing/typography/subtitles), and **FFmpeg** (mastering).
