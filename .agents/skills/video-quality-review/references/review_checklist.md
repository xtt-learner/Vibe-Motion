# Independent Video Quality Review Checklist

1. **Paper Accuracy**: Do all claims match `research_report.md` and the primary paper?
2. **Narration Rigor**: Zero hallucinated mechanisms, zero `[UNVERIFIED]` items stated as fact, clear Chinese phrasing for general viewers?
3. **Visual Mechanism Fidelity**: Do Manim formulas and Blender 3D animations accurately depict the mathematical quantities (e.g., $\mu, S, R, \alpha$)?
   - For cinematic CG apply the [art direction guide](../../produce-blender-cg/references/art-direction.md). Compare the first read to `visual_goal` at the decisive beat. Inspect playback around the cut or action for sliding contacts, abrupt exposure changes and repeated effects.
4. **Shot Continuity & Safe Margins**: Smooth pacing, unified Intro & Outro present, no text cut off or colliding with bottom subtitles?
5. **Subtitle Synchronization**: Do `subtitles.srt` and burned-in subtitles match `timeline.json` and spoken narration?
6. **Audio Quality**: Do `checks.no_audio_clipping` and `audio.peak_dbfs` confirm headroom in the mix? Listen for balance and smooth fades.
7. **Deliverable & Honesty Standards**: `1920x1080 @ 30fps` MP4 playable, all 6 episode docs generated, local vs. external API usage transparently documented?
