"""Stage 2: Scientific Fact Checking gate verifying research report & claims ledger."""
from __future__ import annotations

import json
import yaml

from studio.episode import EpisodeWorkspace
from studio.models import ClaimsLedger


def run_fact_check(ep: EpisodeWorkspace) -> dict:
    if not ep.research_report_path.exists():
        raise FileNotFoundError(f"Missing {ep.research_report_path}. Complete Stage 1 first.")
    if not ep.claims_ledger_path.exists():
        raise FileNotFoundError(f"Missing {ep.claims_ledger_path}. Complete Stage 1 claims ledger first.")

    report_text = ep.research_report_path.read_text(encoding="utf-8")
    ledger_raw = yaml.safe_load(ep.claims_ledger_path.read_text(encoding="utf-8"))
    ledger = ClaimsLedger.model_validate(ledger_raw)

    issues: list[str] = []
    if len(report_text.strip()) < 300:
        issues.append("research_report.md is too brief (< 300 chars).")
    if not ledger.claims:
        issues.append("claims_ledger.yaml contains zero claims.")

    for claim in ledger.claims:
        if not claim.source_locator.strip():
            issues.append(f"Claim {claim.claim_id} is missing source_locator citation.")

    if ledger.unresolved_contradictions:
        issues.append(
            "PAUSE_REQUIRED: Unresolved scientific contradictions found: "
            + "; ".join(ledger.unresolved_contradictions)
        )

    result = {
        "episode_id": ep.episode_id,
        "passed": len(issues) == 0,
        "verified_claims_count": sum(1 for c in ledger.claims if c.verified),
        "unverified_items_count": len(ledger.unverified_items),
        "unverified_items": ledger.unverified_items,
        "issues": issues,
    }
    out_path = ep.root / "reports" / "factcheck_report.json"
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    if not result["passed"]:
        raise RuntimeError("Stage 2 Fact-Check failed: " + " | ".join(issues))
    return result
