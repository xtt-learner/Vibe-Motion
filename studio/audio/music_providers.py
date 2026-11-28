"""Swappable Background Music Providers (Local Licensed Library, Procedural Ambient Score, Custom User File)."""
from __future__ import annotations

from pathlib import Path
import subprocess
import wave
import numpy as np

from studio.audio.base import AudioAssetResult, BudgetGuard, MusicProvider, wav_duration_and_rate


def synthesize_cosmos_ambient_wav(output_wav: Path, duration_sec: float, sample_rate: int = 48000) -> None:
    """Generate a warm, contemplative 3b1b-inspired polyphonic ambient stereo score (CC0 studio original)."""
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    n_samples = max(sample_rate, int(round(duration_sec * sample_rate)))
    t = np.linspace(0.0, duration_sec, n_samples, endpoint=False, dtype=np.float64)

    # Chord progression in C Lydian / A minor9 (warm mathematical wonder):
    # Bars of 6.0 seconds each
    chords = [
        (130.81, 196.00, 246.94, 293.66),  # Cmaj9 (C3, G3, B3, D4)
        (110.00, 164.81, 220.00, 261.63),  # Am7   (A2, E3, A3, C4)
        (174.61, 220.00, 261.63, 329.63),  # Fmaj7 (F3, A3, C4, E4)
        (146.83, 220.00, 246.94, 392.00),  # G6/D  (D3, A3, B3, G4)
    ]

    left = np.zeros(n_samples, dtype=np.float64)
    right = np.zeros(n_samples, dtype=np.float64)

    bar_len = 6.0
    n_bars = int(np.ceil(duration_sec / bar_len))
    for bar_idx in range(n_bars):
        t0 = bar_idx * bar_len
        t1 = min(duration_sec, (bar_idx + 1) * bar_len + 1.2)  # cross-overlap release
        i0 = int(t0 * sample_rate)
        i1 = min(n_samples, int(t1 * sample_rate))
        if i1 <= i0:
            continue
        seg_t = t[i0:i1] - t0
        seg_dur = (i1 - i0) / float(sample_rate)

        # Smooth attack/release envelope for lush pad
        attack = np.clip(seg_t / 1.1, 0.0, 1.0)
        release = np.clip((seg_dur - seg_t) / 1.4, 0.0, 1.0)
        env = np.sin(0.5 * np.pi * attack) * np.sin(0.5 * np.pi * release)

        freqs = chords[bar_idx % len(chords)]
        pad_l = np.zeros_like(seg_t)
        pad_r = np.zeros_like(seg_t)
        for k, f in enumerate(freqs):
            detune = 1.0 + (k - 1.5) * 0.0014
            lfo = 0.88 + 0.12 * np.sin(2.0 * np.pi * (0.18 + 0.05 * k) * seg_t)
            # Soft fundamental + gentle 2nd harmonic
            tone_l = np.sin(2.0 * np.pi * f * seg_t) + 0.22 * np.sin(2.0 * np.pi * (2.0 * f) * seg_t)
            tone_r = np.sin(2.0 * np.pi * (f * detune) * seg_t + 0.35 * k) + 0.22 * np.sin(
                2.0 * np.pi * (2.0 * f * detune) * seg_t
            )
            pad_l += (0.22 / (1.0 + 0.18 * k)) * lfo * tone_l
            pad_r += (0.22 / (1.0 + 0.18 * k)) * lfo * tone_r

        # Delicate Rhodes/glass bell arpeggio notes inside the bar
        arp_notes = [freqs[1] * 2.0, freqs[2] * 2.0, freqs[3] * 2.0, freqs[2] * 2.0]
        for step_idx, arp_f in enumerate(arp_notes):
            nt0 = step_idx * 1.45 + 0.25
            mask = seg_t >= nt0
            if not np.any(mask):
                continue
            nt = seg_t[mask] - nt0
            bell_env = np.exp(-2.4 * nt) * np.clip(nt / 0.015, 0.0, 1.0)
            bell = 0.09 * bell_env * (
                np.sin(2.0 * np.pi * arp_f * nt) + 0.18 * np.sin(2.0 * np.pi * 3.0 * arp_f * nt)
            )
            if step_idx % 2 == 0:
                pad_l[mask] += bell
                pad_r[mask] += 0.65 * bell
            else:
                pad_l[mask] += 0.65 * bell
                pad_r[mask] += bell

        left[i0:i1] += env * pad_l
        right[i0:i1] += env * pad_r

    # Global gentle fade-in and fade-out
    fade_in = np.clip(t / 1.2, 0.0, 1.0)
    fade_out = np.clip((duration_sec - t) / 1.8, 0.0, 1.0)
    master_env = fade_in * fade_out
    left *= master_env
    right *= master_env

    peak = max(1e-6, float(max(np.max(np.abs(left)), np.max(np.abs(right)))))
    scale = 0.42 / peak
    stereo = np.stack([left * scale, right * scale], axis=-1)
    pcm16 = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)

    with wave.open(str(output_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())


class ProceduralAmbientMusicProvider(MusicProvider):
    """Synthesizes an original royalty-free Studio Ambient score tailored to episode duration."""

    name = "procedural_ambient"
    is_paid = False

    def provide_bgm(self, duration_sec: float, output_wav: Path, guard: BudgetGuard) -> AudioAssetResult:
        guard.authorize(self.name, is_paid=False, estimated_cost_usd=0.0)
        synthesize_cosmos_ambient_wav(output_wav, duration_sec=duration_sec)
        dur, sr = wav_duration_and_rate(output_wav)
        return AudioAssetResult(
            provider_name="procedural_ambient (Studio Cosmos Lydian Score)",
            modality="music",
            is_paid_external_api=False,
            is_local_or_test_asset=True,
            license_note="100% original PaperVideoStudio procedural synthesis (CC0 / royalty-free).",
            output_path=str(output_wav),
            duration_sec=round(dur, 3),
            sample_rate=sr,
            estimated_cost_usd=0.0,
        )


class LocalLibraryMusicProvider(MusicProvider):
    """Selects a licensed track from `assets/music_library/` and loops/trims cleanly via FFmpeg."""

    name = "local_library"
    is_paid = False

    def __init__(self, library_dir: Path, ffmpeg_bin: str | None = None) -> None:
        self.library_dir = library_dir
        self.ffmpeg_bin = ffmpeg_bin

    def ensure_seed_library(self) -> Path:
        self.library_dir.mkdir(parents=True, exist_ok=True)
        seed_track = self.library_dir / "cosmos_lydian_theme.wav"
        license_doc = self.library_dir / "LICENSE.md"
        if not seed_track.exists():
            synthesize_cosmos_ambient_wav(seed_track, duration_sec=48.0)
        if not license_doc.exists():
            license_doc.write_text(
                "# Studio Licensed Music Library\n\n"
                "- `cosmos_lydian_theme.wav`: 100% original PaperVideoStudio procedural composition, released under CC0 1.0 Universal (cleared for commercial & public distribution).\n"
                "- Drop any additional royalty-free / licensed `.wav` or `.mp3` tracks here to include them in rotation.\n",
                encoding="utf-8",
            )
        return seed_track

    def provide_bgm(self, duration_sec: float, output_wav: Path, guard: BudgetGuard) -> AudioAssetResult:
        guard.authorize(self.name, is_paid=False, estimated_cost_usd=0.0)
        tracks = sorted(list(self.library_dir.glob("*.wav")) + list(self.library_dir.glob("*.mp3")))
        chosen = tracks[0] if tracks else self.ensure_seed_library()

        output_wav.parent.mkdir(parents=True, exist_ok=True)
        if self.ffmpeg_bin:
            fade_out_start = max(0.5, duration_sec - 2.0)
            cmd = [
                self.ffmpeg_bin,
                "-nostdin",
                "-y",
                "-stream_loop",
                "-1",
                "-i",
                str(chosen),
                "-t",
                f"{duration_sec:.3f}",
                "-af",
                f"afade=t=in:st=0:d=1.2,afade=t=out:st={fade_out_start:.3f}:d=2.0",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                str(output_wav),
            ]
            subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL, capture_output=True)
        else:
            synthesize_cosmos_ambient_wav(output_wav, duration_sec=duration_sec)

        dur, sr = wav_duration_and_rate(output_wav)
        return AudioAssetResult(
            provider_name=f"local_library ({chosen.name})",
            modality="music",
            is_paid_external_api=False,
            is_local_or_test_asset=True,
            license_note=f"Licensed local studio library asset ({chosen.name}, CC0 cleared).",
            output_path=str(output_wav),
            duration_sec=round(dur, 3),
            sample_rate=sr,
            estimated_cost_usd=0.0,
        )


class CustomFileMusicProvider(MusicProvider):
    """Uses a user-supplied licensed audio file from `CUSTOM_BGM_PATH`."""

    name = "custom_file"
    is_paid = False

    def __init__(self, custom_path: str, ffmpeg_bin: str | None = None) -> None:
        self.custom_path = Path(custom_path) if custom_path else None
        self.ffmpeg_bin = ffmpeg_bin

    def provide_bgm(self, duration_sec: float, output_wav: Path, guard: BudgetGuard) -> AudioAssetResult:
        guard.authorize(self.name, is_paid=False, estimated_cost_usd=0.0)
        if not self.custom_path or not self.custom_path.exists():
            raise FileNotFoundError("CUSTOM_BGM_PATH is empty or does not exist.")
        if not self.ffmpeg_bin:
            raise RuntimeError("FFmpeg required to conform custom_file audio.")
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        fade_out_start = max(0.5, duration_sec - 2.0)
        cmd = [
            self.ffmpeg_bin,
            "-y",
            "-stream_loop",
            "-1",
            "-i",
            str(self.custom_path),
            "-t",
            f"{duration_sec:.3f}",
            "-af",
            f"afade=t=in:st=0:d=1.2,afade=t=out:st={fade_out_start:.3f}:d=2.0",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(output_wav),
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        dur, sr = wav_duration_and_rate(output_wav)
        return AudioAssetResult(
            provider_name=f"custom_file ({self.custom_path.name})",
            modality="music",
            is_paid_external_api=False,
            is_local_or_test_asset=True,
            license_note="User-provided licensed audio file.",
            output_path=str(output_wav),
            duration_sec=round(dur, 3),
            sample_rate=sr,
            estimated_cost_usd=0.0,
        )
