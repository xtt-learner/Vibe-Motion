# Independent Video Quality Review Checklist

1. **Paper Accuracy**: Do all claims match `research_report.md` and the primary paper?
2. **Narration Rigor**: Zero hallucinated mechanisms, zero `[UNVERIFIED]` items stated as fact, clear Chinese phrasing for general viewers?
3. **Visual Mechanism Fidelity**: Do Manim formulas and Blender 3D animations accurately depict the mathematical quantities (e.g., $\mu, S, R, \alpha$)?
4. **Shot Continuity & Safe Margins**: Smooth pacing, unified Intro & Outro present, no text cut off or colliding with bottom subtitles?
5. **Subtitle Synchronization**: Do `subtitles.srt` and burned-in subtitles match `timeline.json` and spoken narration?
6. **Audio Quality**: No clipping (`max_peak_dbfs <= -0.5`), balanced voice-to-BGM ratio, smooth fade-in/out?
7. **Deliverable & Honesty Standards**: `1920x1080 @ 30fps` MP4 playable, all 6 episode docs generated, local vs. external API usage transparently documented?
