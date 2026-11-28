---
name: science-script
description: >-
  Executes Stage 3 (Story & Script Generation) to turn a verified paper research
  report into an accessible, engaging Simplified Chinese popular-science script
  with structured chapters and claim citations.
---

# Science Script Skill

Transforms `research_report.md` and `research/claims_ledger.yaml` into a natural, intuition-first Chinese narration script (`narration.md`).

## Inputs & Outputs

- **Inputs**:
  - `episodes/<episode_id>/episode_config.yaml` (target duration, audience level, special notes)
  - `episodes/<episode_id>/research_report.md`
  - `episodes/<episode_id>/research/claims_ledger.yaml`
- **Outputs**:
  - `episodes/<episode_id>/narration.md` (complete chaptered script with per-segment narration, pacing estimate, and `[Cxx]` claim references)
  - `episodes/<episode_id>/script/narration_segments.json` (machine-readable segment breakdown)

## Execution Steps

1. **Design Narrative Arc**:
   - Standard 5–8 min episode: `01 悬念与痛点 (Hook)` → `02 核心直觉 (Intuition)` → `03 数学与空间机制 (Mechanism)` → `04 为什么这么快/强 (Breakthrough)` → `05 实验与局限总结 (Impact & Takeaway)`.
   - Short test episode (20–30s): Compact progressive visual arc directly building from spatial axes → single primitive → attributes → multi-primitive scene.
2. **Draft Spoken English Narration & Paired Chinese Translation**:
   - Follow [narration_template.md](./references/narration_template.md).
   - Write natural spoken **English (`en-US`)** for voiceover + top subtitle line (~2.3–2.6 words/sec), paired with a natural **Simplified Chinese (`zh-CN`)** translation for the bottom subtitle line.
   - Explain intuition *before* introducing symbols; never read raw LaTeX aloud.
3. **Verify Scientific Grounding**:
   - Annotate every technical segment with `[Claims: C01, C02]` linking back to `claims_ledger.yaml`.
   - Confirm zero `[UNVERIFIED]` items appear in spoken text.

## Quality Checklist

- [ ] Accessible to a viewer with zero prior background in the subfield.
- [ ] Every sentence sounds natural when spoken aloud in Chinese (no translationese).
- [ ] Character count matches target duration window at ~4.0 chars/sec.
- [ ] Every technical assertion maps to a verified `claim_id` in `claims_ledger.yaml`.
