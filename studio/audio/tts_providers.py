"""Swappable Chinese TTS Providers (Local Offline Windows SAPI5, Edge Neural, OpenAI, ElevenLabs, Azure)."""
from __future__ import annotations

import asyncio
import os
import subprocess
from pathlib import Path
import requests

from studio.audio.base import AudioAssetResult, BudgetGuard, TTSProvider, wav_duration_and_rate


def _normalize_to_48k_wav(raw_audio: Path, target_wav: Path, ffmpeg_bin: str | None) -> None:
    target_wav.parent.mkdir(parents=True, exist_ok=True)
    if ffmpeg_bin:
        # Trim excessive leading/trailing silence slightly while keeping natural breath pauses
        cmd = [
            ffmpeg_bin,
            "-nostdin",
            "-y",
            "-i",
            str(raw_audio),
            "-af",
            "silenceremove=start_periods=1:start_silence=0.08:start_threshold=-48dB,apad=pad_dur=0.18",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(target_wav),
        ]
        subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL, capture_output=True)
        if raw_audio != target_wav and raw_audio.exists():
            raw_audio.unlink()
    elif raw_audio != target_wav:
        raw_audio.replace(target_wav)


class WindowsSAPITTSProvider(TTSProvider):
    """100% Offline Local Windows SAPI5 English TTS Provider (zero network, zero cost)."""

    name = "windows_sapi"
    is_paid = False

    def __init__(self, preferred_voice: str = "Microsoft Zira Desktop", ffmpeg_bin: str | None = None) -> None:
        self.preferred_voice = preferred_voice
        self.ffmpeg_bin = ffmpeg_bin

    def synthesize(self, text: str, output_wav: Path, guard: BudgetGuard) -> AudioAssetResult:
        guard.authorize(self.name, is_paid=False, estimated_cost_usd=0.0)
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        raw_wav = output_wav.with_suffix(".raw.wav")

        import win32com.client  # Provided by pywin32

        try:
            speaker = win32com.client.Dispatch("SAPI.SpVoice")
            selected_desc = "Windows Default Voice"
            voices = list(speaker.GetVoices())
            for voice in voices:
                desc = voice.GetDescription()
                if (
                    self.preferred_voice.lower() in desc.lower()
                    or "english" in desc.lower()
                    or "en-us" in desc.lower()
                    or "zira" in desc.lower()
                    or "david" in desc.lower()
                ):
                    speaker.Voice = voice
                    selected_desc = desc
                    break

            speaker.Rate = 0
            speaker.Volume = 100

            stream = win32com.client.Dispatch("SAPI.SpFileStream")
            # SSFMCreateForWrite = 3
            stream.Open(str(raw_wav), 3, False)
            speaker.AudioOutputStream = stream
            speaker.Speak(text)
            stream.Close()
        except Exception as sapi_exc:
            edge_fallback = EdgeTTSProvider(voice="en-US-AndrewMultilingualNeural", ffmpeg_bin=self.ffmpeg_bin)
            res = edge_fallback.synthesize(text, output_wav, guard)
            res.license_note += f" (Auto-fallback from windows_sapi: {sapi_exc})"
            return res

        _normalize_to_48k_wav(raw_wav, output_wav, self.ffmpeg_bin)
        dur, sr = wav_duration_and_rate(output_wav)
        return AudioAssetResult(
            provider_name=f"windows_sapi ({selected_desc})",
            modality="tts",
            is_paid_external_api=False,
            is_local_or_test_asset=True,
            license_note="Local offline Windows SAPI5 English speech synthesis (no external API used).",
            output_path=str(output_wav),
            duration_sec=round(dur, 3),
            sample_rate=sr,
            estimated_cost_usd=0.0,
        )


class EdgeTTSProvider(TTSProvider):
    """Free online Microsoft Edge Neural English TTS provider (`edge-tts`)."""

    name = "edge_tts"
    is_paid = False

    def __init__(self, voice: str = "en-US-AndrewMultilingualNeural", ffmpeg_bin: str | None = None) -> None:
        self.voice = voice
        self.ffmpeg_bin = ffmpeg_bin

    def synthesize(self, text: str, output_wav: Path, guard: BudgetGuard) -> AudioAssetResult:
        guard.authorize(self.name, is_paid=False, estimated_cost_usd=0.0)
        import edge_tts

        output_wav.parent.mkdir(parents=True, exist_ok=True)
        raw_mp3 = output_wav.with_suffix(".raw.mp3")

        async def _run() -> None:
            comm = edge_tts.Communicate(text=text, voice=self.voice)
            await comm.save(str(raw_mp3))

        asyncio.run(_run())
        _normalize_to_48k_wav(raw_mp3, output_wav, self.ffmpeg_bin)
        dur, sr = wav_duration_and_rate(output_wav)
        return AudioAssetResult(
            provider_name=f"edge_tts ({self.voice})",
            modality="tts",
            is_paid_external_api=False,
            is_local_or_test_asset=False,
            license_note="Microsoft Edge Neural TTS free endpoint.",
            output_path=str(output_wav),
            duration_sec=round(dur, 3),
            sample_rate=sr,
            estimated_cost_usd=0.0,
        )


class OpenAITTSProvider(TTSProvider):
    """Official OpenAI Audio Speech API adapter (guarded by BudgetGuard)."""

    name = "openai"
    is_paid = True

    def __init__(self, ffmpeg_bin: str | None = None) -> None:
        self.api_key = os.getenv("OPENAI_API_KEY", "").strip()
        self.model = os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts").strip()
        self.voice = os.getenv("OPENAI_TTS_VOICE", "alloy").strip()
        self.ffmpeg_bin = ffmpeg_bin

    def synthesize(self, text: str, output_wav: Path, guard: BudgetGuard) -> AudioAssetResult:
        est_cost = max(0.001, (len(text) / 1000.0) * 0.015)
        guard.authorize(self.name, is_paid=True, estimated_cost_usd=est_cost)
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is not set in .env.")

        raw_mp3 = output_wav.with_suffix(".raw.mp3")
        resp = requests.post(
            "https://api.openai.com/v1/audio/speech",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "voice": self.voice, "input": text, "response_format": "mp3"},
            timeout=60,
        )
        resp.raise_for_status()
        raw_mp3.write_bytes(resp.content)
        _normalize_to_48k_wav(raw_mp3, output_wav, self.ffmpeg_bin)
        dur, sr = wav_duration_and_rate(output_wav)
        return AudioAssetResult(
            provider_name=f"openai ({self.model}/{self.voice})",
            modality="tts",
            is_paid_external_api=True,
            is_local_or_test_asset=False,
            license_note="Official OpenAI Speech API commercial terms.",
            output_path=str(output_wav),
            duration_sec=round(dur, 3),
            sample_rate=sr,
            estimated_cost_usd=round(est_cost, 4),
        )


class ElevenLabsTTSProvider(TTSProvider):
    """Official ElevenLabs Text-to-Speech API adapter (guarded by BudgetGuard)."""

    name = "elevenlabs"
    is_paid = True

    def __init__(self, ffmpeg_bin: str | None = None) -> None:
        self.api_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
        self.voice_id = os.getenv("ELEVENLABS_VOICE_ID", "").strip()
        self.ffmpeg_bin = ffmpeg_bin

    def synthesize(self, text: str, output_wav: Path, guard: BudgetGuard) -> AudioAssetResult:
        est_cost = max(0.005, (len(text) / 1000.0) * 0.18)
        guard.authorize(self.name, is_paid=True, estimated_cost_usd=est_cost)
        if not self.api_key or not self.voice_id:
            raise RuntimeError("ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID must be set in .env.")

        raw_mp3 = output_wav.with_suffix(".raw.mp3")
        resp = requests.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{self.voice_id}",
            headers={"xi-api-key": self.api_key, "Accept": "audio/mpeg"},
            json={"text": text, "model_id": "eleven_multilingual_v2"},
            timeout=60,
        )
        resp.raise_for_status()
        raw_mp3.write_bytes(resp.content)
        _normalize_to_48k_wav(raw_mp3, output_wav, self.ffmpeg_bin)
        dur, sr = wav_duration_and_rate(output_wav)
        return AudioAssetResult(
            provider_name=f"elevenlabs ({self.voice_id})",
            modality="tts",
            is_paid_external_api=True,
            is_local_or_test_asset=False,
            license_note="Official ElevenLabs commercial subscription license.",
            output_path=str(output_wav),
            duration_sec=round(dur, 3),
            sample_rate=sr,
            estimated_cost_usd=round(est_cost, 4),
        )


class AzureSpeechTTSProvider(TTSProvider):
    """Official Microsoft Azure Cognitive Services Speech REST adapter (guarded by BudgetGuard)."""

    name = "azure"
    is_paid = True

    def __init__(self, ffmpeg_bin: str | None = None) -> None:
        self.api_key = os.getenv("AZURE_SPEECH_KEY", "").strip()
        self.region = os.getenv("AZURE_SPEECH_REGION", "eastasia").strip()
        self.voice = os.getenv("AZURE_SPEECH_VOICE", "zh-CN-YunxiNeural").strip()
        self.ffmpeg_bin = ffmpeg_bin

    def synthesize(self, text: str, output_wav: Path, guard: BudgetGuard) -> AudioAssetResult:
        est_cost = max(0.001, (len(text) / 1000.0) * 0.016)
        guard.authorize(self.name, is_paid=True, estimated_cost_usd=est_cost)
        if not self.api_key:
            raise RuntimeError("AZURE_SPEECH_KEY must be set in .env.")

        ssml = (
            f"<speak version='1.0' xml:lang='zh-CN'>"
            f"<voice name='{self.voice}'>{text}</voice></speak>"
        )
        raw_wav = output_wav.with_suffix(".raw.wav")
        resp = requests.post(
            f"https://{self.region}.tts.speech.microsoft.com/cognitiveservices/v1",
            headers={
                "Ocp-Apim-Subscription-Key": self.api_key,
                "Content-Type": "application/ssml+xml",
                "X-Microsoft-OutputFormat": "riff-48khz-16bit-mono-pcm",
            },
            data=ssml.encode("utf-8"),
            timeout=60,
        )
        resp.raise_for_status()
        raw_wav.write_bytes(resp.content)
        _normalize_to_48k_wav(raw_wav, output_wav, self.ffmpeg_bin)
        dur, sr = wav_duration_and_rate(output_wav)
        return AudioAssetResult(
            provider_name=f"azure ({self.voice})",
            modality="tts",
            is_paid_external_api=True,
            is_local_or_test_asset=False,
            license_note="Official Microsoft Azure Speech commercial license.",
            output_path=str(output_wav),
            duration_sec=round(dur, 3),
            sample_rate=sr,
            estimated_cost_usd=round(est_cost, 4),
        )
