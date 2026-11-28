"""Swappable Sound Effects (SFX) Providers for subtle mathematical & chapter transitions."""
from __future__ import annotations

from pathlib import Path
import shutil
import wave
import numpy as np

from studio.audio.base import AudioAssetResult, BudgetGuard, SFXProvider, wav_duration_and_rate


def synthesize_sfx_cue(cue_name: str, output_wav: Path, sample_rate: int = 48000) -> None:
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(abs(hash(cue_name)) % (2**32))

    if "chime" in cue_name:
        dur = 0.75
        t = np.linspace(0.0, dur, int(dur * sample_rate), endpoint=False)
        sig = 0.35 * np.exp(-5.0 * t) * (
            np.sin(2 * np.pi * 587.33 * t) + 0.55 * np.sin(2 * np.pi * 880.0 * t)
        )
    elif "pop" in cue_name:
        dur = 0.32
        t = np.linspace(0.0, dur, int(dur * sample_rate), endpoint=False)
        freq = 260.0 + 420.0 * np.exp(-18.0 * t)
        phase = 2 * np.pi * np.cumsum(freq) / sample_rate
        sig = 0.32 * np.exp(-14.0 * t) * np.sin(phase)
    elif "pulse" in cue_name:
        dur = 0.85
        t = np.linspace(0.0, dur, int(dur * sample_rate), endpoint=False)
        sig = 0.34 * np.exp(-3.8 * t) * (
            np.sin(2 * np.pi * 220.0 * t) + 0.6 * np.sin(2 * np.pi * 329.63 * t) + 0.35 * np.sin(2 * np.pi * 440.0 * t)
        )
    else:  # default "whoosh_soft"
        dur = 0.55
        t = np.linspace(0.0, dur, int(dur * sample_rate), endpoint=False)
        noise = rng.normal(0.0, 1.0, size=t.shape)
        # Smooth moving-average lowpass + resonant sweep
        kernel = np.hanning(64)
        kernel /= kernel.sum()
        filtered = np.convolve(noise, kernel, mode="same")
        env = np.sin(np.pi * (t / dur)) ** 2
        sweep = np.sin(2 * np.pi * (180.0 + 240.0 * (t / dur)) * t)
        sig = 0.28 * env * (0.65 * filtered * 4.0 + 0.35 * sweep)

    sig = np.clip(sig, -0.85, 0.85)
    stereo = np.stack([sig, sig], axis=-1)
    pcm16 = (stereo * 32767.0).astype(np.int16)
    with wave.open(str(output_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())


class ProceduralSFXProvider(SFXProvider):
    name = "procedural_sfx"
    is_paid = False

    def provide_sfx(self, cue_name: str, output_wav: Path, guard: BudgetGuard) -> AudioAssetResult:
        guard.authorize(self.name, is_paid=False, estimated_cost_usd=0.0)
        synthesize_sfx_cue(cue_name, output_wav)
        dur, sr = wav_duration_and_rate(output_wav)
        return AudioAssetResult(
            provider_name=f"procedural_sfx ({cue_name})",
            modality="sfx",
            is_paid_external_api=False,
            is_local_or_test_asset=True,
            license_note="100% original PaperVideoStudio synthesized UI/math SFX (CC0).",
            output_path=str(output_wav),
            duration_sec=round(dur, 3),
            sample_rate=sr,
            estimated_cost_usd=0.0,
        )


class LocalLibrarySFXProvider(SFXProvider):
    name = "local_library"
    is_paid = False

    def __init__(self, library_dir: Path) -> None:
        self.library_dir = library_dir

    def ensure_seed_library(self) -> None:
        self.library_dir.mkdir(parents=True, exist_ok=True)
        for cue in ("whoosh_soft", "chime_focus", "pop_spawn", "pulse_complete"):
            p = self.library_dir / f"{cue}.wav"
            if not p.exists():
                synthesize_sfx_cue(cue, p)
        lic = self.library_dir / "LICENSE.md"
        if not lic.exists():
            lic.write_text(
                "# Studio Licensed SFX Library\n\n"
                "All built-in `.wav` cues (`whoosh_soft`, `chime_focus`, `pop_spawn`, `pulse_complete`) are synthesized natively by PaperVideoStudio and released under CC0 1.0.\n",
                encoding="utf-8",
            )

    def provide_sfx(self, cue_name: str, output_wav: Path, guard: BudgetGuard) -> AudioAssetResult:
        guard.authorize(self.name, is_paid=False, estimated_cost_usd=0.0)
        self.ensure_seed_library()
        src = self.library_dir / f"{cue_name}.wav"
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        if src.exists():
            shutil.copy2(src, output_wav)
        else:
            synthesize_sfx_cue(cue_name, output_wav)
        dur, sr = wav_duration_and_rate(output_wav)
        return AudioAssetResult(
            provider_name=f"local_library ({cue_name})",
            modality="sfx",
            is_paid_external_api=False,
            is_local_or_test_asset=True,
            license_note="Licensed local studio SFX library asset (CC0).",
            output_path=str(output_wav),
            duration_sec=round(dur, 3),
            sample_rate=sr,
            estimated_cost_usd=0.0,
        )
