"""Frame-accurate Bilingual (English top + Simplified Chinese bottom) subtitle segmentation and SRT export."""
from __future__ import annotations

import re
from pathlib import Path


def split_english_clauses(text: str, max_words: int = 13) -> list[str]:
    text = " ".join(text.strip().split())
    words = text.split(" ")
    if len(words) <= max_words:
        return [text]
    # Split on clause punctuation first if present
    parts = [p.strip() for p in re.split(r"(?<=[,;:.!?])\s+", text) if p.strip()]
    if len(parts) > 1 and all(len(p.split()) <= max_words + 3 for p in parts):
        return parts
    chunks: list[str] = []
    for i in range(0, len(words), max_words):
        chunks.append(" ".join(words[i : i + max_words]))
    return chunks


def split_chinese_matching_count(text_zh: str, count: int) -> list[str]:
    text_zh = text_zh.strip()
    if not text_zh:
        return [""] * count
    if count <= 1:
        return [text_zh]
    clauses = [p.strip("，、 ") for p in re.split(r"[，。；！？、,.;!?]+", text_zh) if p.strip("，、 ")]
    if len(clauses) == count:
        return clauses
    # Proportional character slice fallback so English and Chinese stay paired
    step = max(1, len(text_zh) // count)
    out = []
    for i in range(count):
        if i == count - 1:
            out.append(text_zh[i * step :])
        else:
            out.append(text_zh[i * step : (i + 1) * step])
    return out


def build_cues_for_shot(
    narration_en: str,
    tts_duration_sec: float,
    narration_zh: str = "",
    fps: int = 30,
    lead_in_frames: int = 3,
) -> list[dict]:
    en_clauses = split_english_clauses(narration_en, max_words=14)
    zh_clauses = split_chinese_matching_count(narration_zh, len(en_clauses))
    total_chars = max(1, sum(len(c) for c in en_clauses))
    speech_frames = max(12, int(round(tts_duration_sec * fps)))

    cues: list[dict] = []
    cur = lead_in_frames
    for idx, en_c in enumerate(en_clauses):
        if idx == len(en_clauses) - 1:
            end = lead_in_frames + speech_frames + 3
        else:
            share = max(12, int(round(speech_frames * (len(en_c) / float(total_chars)))))
            end = cur + share
        cues.append(
            {
                "startOffsetFrame": cur,
                "endOffsetFrame": end,
                "text": en_c,
                "textZh": zh_clauses[idx] if idx < len(zh_clauses) else "",
            }
        )
        cur = end + 1
    return cues


def _fmt_srt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def write_srt(shot_timings: list[dict], fps: int, output_srt: Path) -> None:
    output_srt.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    idx = 1
    for st in shot_timings:
        shot_start_frame = int(st["start_frame"])
        cues = st.get("cues") or [
            {
                "startOffsetFrame": 0,
                "endOffsetFrame": int(st["duration_in_frames"]),
                "text": st["narration"],
                "textZh": st.get("narration_zh", ""),
            }
        ]
        for cue in cues:
            t0 = (shot_start_frame + int(cue["startOffsetFrame"])) / float(fps)
            t1 = (shot_start_frame + int(cue["endOffsetFrame"])) / float(fps)
            lines.append(f"{idx}")
            lines.append(f"{_fmt_srt_time(t0)} --> {_fmt_srt_time(t1)}")
            lines.append(cue["text"])
            if cue.get("textZh"):
                lines.append(cue["textZh"])
            lines.append("")
            idx += 1
    output_srt.write_text("\n".join(lines), encoding="utf-8")
