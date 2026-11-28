---
name: paper-research
description: >-
  Conducts Stage 1 (Paper Research) and Stage 2 (Scientific Fact Checking) for a
  research paper episode. Use when gathering original paper metadata, PDFs,
  official codebases, mathematical mechanisms, experimental benchmarks, and
  citation-backed claim ledgers.
---

# Paper Research & Fact-Checking Skill

Executes **Stage 1 (Paper Research)** and **Stage 2 (Scientific Fact Checking)** for an episode under `episodes/<episode_id>/`.

## Inputs & Outputs

- **Inputs**:
  - `episodes/<episode_id>/episode_config.yaml` (`paper.title`, `paper.url` or `paper.arxiv_id`, `user_notes`)
- **Outputs**:
  - `episodes/<episode_id>/research/paper_meta.json` (fetched paper metadata & local PDF path if available)
  - `episodes/<episode_id>/research/claims_ledger.yaml` (structured atomic claims with `claim_id`, `statement`, `source_locator`, `verified: true|false`)
  - `episodes/<episode_id>/research_report.md` (comprehensive research report)
  - `episodes/<episode_id>/reports/factcheck_report.json` (Stage 2 automated + editorial verification result)

## Execution Steps

1. **Fetch Primary Sources**:
   - Run helper script [fetch_arxiv.py](./scripts/fetch_arxiv.py) if an arXiv ID/URL or paper query is provided:
     `.\.venv\Scripts\python.exe .agents\skills\paper-research\scripts\fetch_arxiv.py --query "<arxiv_id_or_title>" --out-dir "episodes/<episode_id>/research"`
   - Search official project page and GitHub repository via `search_web` if needed.
2. **Synthesize Research Report**:
   - Follow [research_report_template.md](./references/research_report_template.md) to document Background, Core Challenge, Mathematical Mechanism (exact equations & symbol table), Quantitative Experiments, and Limitations.
   - Tag any ambiguous or unconfirmed detail explicitly as `[UNVERIFIED]`.
3. **Build Claims Ledger**:
   - Populate `episodes/<episode_id>/research/claims_ledger.yaml` so every downstream script claim has a `claim_id` (e.g., `C01`, `C02`) and exact `source_locator` (e.g., `Sec. 4, Eq. 6`).
4. **Run Fact-Check Gate (Stage 2)**:
   - Execute `.\.venv\Scripts\python.exe -m studio.cli run-stage <episode_id> --stage 2` to verify citation coverage, equation definitions, and zero unresolved contradictions.

## Quality Checklist

- [ ] Original paper authors, year, venue/arXiv ID, and official repository URL verified.
- [ ] Every core formula includes explicit variable meanings and dimensions.
- [ ] Every claim in `claims_ledger.yaml` cites a specific section, equation, figure, or table.
- [ ] Uncertain details are marked `[UNVERIFIED]` and flagged as off-limits for narration assertions.
- [ ] If irreconcilable scientific contradictions exist in the source material, execution pauses to notify the user.
