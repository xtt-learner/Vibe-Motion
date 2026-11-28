---
trigger: always_on
---

# Channel Identity, Audience & Broadcast Standards

1. **Audience**: General curious viewers without prior domain knowledge in computer graphics, machine learning, or systems. Introduce every concept from tangible visual intuition before showing notation.
2. **Language & Bilingual Standard**:
   - **Voiceover**: Natural, conversational **English (`en-US`)** accessible to non-specialists. Keep spoken cadence clear (~2.3–2.7 words/sec).
   - **Subtitles**: **Bilingual stacked subtitles** centered at the bottom — **English transcript on top**, with the **Simplified Chinese (`zh-CN`) translation directly below** it.
3. **Technical Output Contract**:
   - Resolution: `1920x1080` (16:9 progressive)
   - Frame rate: `30` fps exact
   - Video codec: `H.264` (`libx264`, pixel format `yuv420p`, `movflags +faststart`)
   - Audio codec: `AAC` (`48 kHz`, stereo, target integrated loudness `-16 LUFS`, true peak `<= -1.0 dBTP`)
   - Duration: `5–8 minutes` (`300–480s`) by default unless the user explicitly specifies a test/short duration.
4. **Unified Episode Packaging**:
   - Opening: 2.5s–3.5s PaperVideoStudio title & paper metadata sting.
   - Body: Chapter indicator pill in top-left, clean safe margins (`>= 80px` horizontal, `>= 70px` vertical), synchronized Chinese subtitles at bottom center.
   - Ending: 3.0s–4.0s citation & key takeaway outro card.
