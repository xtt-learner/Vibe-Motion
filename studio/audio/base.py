"""Base interfaces and budget protection for swappable Audio Providers."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from pathlib import Path
import wave


class BudgetApprovalRequiredError(RuntimeError):
    """Raised when a paid provider is invoked without explicit user authorization."""


@dataclass
class BudgetGuard:
    allow_paid_apis: bool
    max_episode_budget_usd: float
    spent_usd: float = 0.0

    def authorize(self, provider_name: str, is_paid: bool, estimated_cost_usd: float) -> None:
        if not is_paid and estimated_cost_usd <= 0.0:
            return
        if not self.allow_paid_apis:
            raise BudgetApprovalRequiredError(
                f"PAUSE_REQUIRED: Provider '{provider_name}' incurs paid API charges "
                f"(~${estimated_cost_usd:.4f} USD), but ALLOW_PAID_APIS=false in .env. "
                "Ask the user for explicit approval before calling paid services."
            )
        if self.spent_usd + estimated_cost_usd > self.max_episode_budget_usd:
            raise BudgetApprovalRequiredError(
                f"PAUSE_REQUIRED: Estimated charge ${estimated_cost_usd:.4f} for '{provider_name}' "
                f"exceeds remaining episode budget (${self.max_episode_budget_usd - self.spent_usd:.4f} USD)."
            )
        self.spent_usd += estimated_cost_usd


@dataclass
class AudioAssetResult:
    provider_name: str
    modality: str  # "tts" | "music" | "sfx"
    is_paid_external_api: bool
    is_local_or_test_asset: bool
    license_note: str
    output_path: str
    duration_sec: float
    sample_rate: int
    estimated_cost_usd: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


def wav_duration_and_rate(path: Path) -> tuple[float, int]:
    with wave.open(str(path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return (frames / float(rate) if rate else 0.0, rate)


class TTSProvider(ABC):
    name: str = "abstract_tts"
    is_paid: bool = False

    @abstractmethod
    def synthesize(self, text: str, output_wav: Path, guard: BudgetGuard) -> AudioAssetResult:
        raise NotImplementedError


class MusicProvider(ABC):
    name: str = "abstract_music"
    is_paid: bool = False

    @abstractmethod
    def provide_bgm(self, duration_sec: float, output_wav: Path, guard: BudgetGuard) -> AudioAssetResult:
        raise NotImplementedError


class SFXProvider(ABC):
    name: str = "abstract_sfx"
    is_paid: bool = False

    @abstractmethod
    def provide_sfx(self, cue_name: str, output_wav: Path, guard: BudgetGuard) -> AudioAssetResult:
        raise NotImplementedError
