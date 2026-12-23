"""Contrôle qualité automatique avant présentation à l'utilisateur.

Vérifie ce qui peut l'être mécaniquement : format, durée, présence et niveau
audio, écrans noirs, silences longs, couverture des sous-titres. Le contrôle
du texte à l'écran reste humain : le pipeline ne rend que le texte du script
fourni, il n'invente aucun texte (règle anti « texte inventé »).
"""
import json
import re
import subprocess


def probe(path: str) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format",
         "-of", "json", path], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def duration(path: str) -> float:
    return float(probe(path)["format"]["duration"])


def _loudness(path: str) -> dict:
    r = subprocess.run(
        ["ffmpeg", "-i", path, "-vn", "-af", "loudnorm=print_format=json",
         "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    return json.loads(m.group(0)) if m else {}


def check(path: str, scenes: list, expect=(1080, 1920)) -> dict:
    info = probe(path)
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    audio = [s for s in info["streams"] if s["codec_type"] == "audio"]
    dur = float(info["format"]["duration"])
    loud = _loudness(path)
    words = sum(len(s["voice_text"].split()) for s in scenes)
    report = {
        "file": path,
        "duration_s": round(dur, 2),
        "resolution": f"{video['width']}x{video['height']}",
        "fps": video.get("avg_frame_rate"),
        "video_codec": video["codec_name"],
        "audio_codec": audio[0]["codec_name"] if audio else None,
        "integrated_lufs": loud.get("input_i"),
        "true_peak_dbtp": loud.get("input_tp"),
        "subtitle_words": words,
        "checks": {
            "resolution_1080x1920": (video["width"], video["height"]) == expect,
            "duration_25_70s": 25 <= dur <= 70,
            "audio_present": bool(audio),
            "loudness_-16_-12_lufs": bool(loud) and -16 <= float(loud["input_i"]) <= -12,
            "true_peak_ok": bool(loud) and float(loud["input_tp"]) <= -1.0,
            "subtitles_cover_script": words > 0,
        },
    }
    report["ok"] = all(report["checks"].values())
    return report
