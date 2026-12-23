"""Sous-titres karaoké mot à mot (format ASS, rendu par libass).

Deux sources de timing, par ordre de préférence :
1. `word_timings` de la scène, quand l'alignement faster-whisper
   (`pipeline/align.py`) a réussi : vrais timestamps de la voix, pauses
   comprises, texte toujours celui du script.
2. Sinon, estimation proportionnelle à la longueur des mots dans la durée
   réelle du segment audio (mesurée au ffprobe) : repli automatique.

Dans les deux cas, le mot en cours de lecture est surligné en orange au
rythme de la voix, comme les formats qui performent (ex. Quest Bdarija),
au lieu d'une phrase figée par écran. Affichage par groupes de 4 mots
pour rester lisible en vertical.
"""
import math
import re

from .templates import SUB_Y, W

GROUP = 4  # mots par ligne de sous-titre


def _ts(seconds: float) -> str:
    cs = int(round(seconds * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _clean(word: str) -> str:
    return word.replace("{", "(").replace("}", ")").replace("\\", "/")


def word_timings(text: str, start: float, duration: float):
    """[(mot, début, fin)] répartis sur [start, start+duration]."""
    words = [w for w in re.split(r"\s+", text.strip()) if w]
    if not words:
        return []
    weights = [math.sqrt(len(w)) + 0.6 for w in words]  # les mots longs durent plus
    total = sum(weights)
    out, t = [], start
    for w, wt in zip(words, weights):
        d = duration * wt / total
        out.append((w, t, t + d))
        t += d
    return out


def build_ass(scenes, template) -> str:
    """scenes: [{voice_text, voice_start, voice_duration,
    word_timings?}] -> contenu .ass."""
    accent = "&H%02X%02X%02X" % (template.accent[2], template.accent[1], template.accent[0])
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Karaoke,DejaVu Sans,58,&H00FFFFFF,{accent},&H00101010,&H96000000,-1,0,0,0,100,100,0,0,1,5,2,2,60,60,215,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for sc in scenes:
        timings = sc.get("word_timings") or word_timings(
            sc["voice_text"], sc["voice_start"], sc["voice_duration"])
        for i in range(0, len(timings), GROUP):
            group = timings[i:i + GROUP]
            parts = []
            for j, (word, t0, t1) in enumerate(group):
                # Durée karaoké jusqu'au mot suivant : les pauses réelles
                # (alignement) retardent le surlignage, comme la voix.
                nxt = group[j + 1][1] if j + 1 < len(group) else t1
                k = max(1, int(round(max(0.05, nxt - t0) * 100)))
                parts.append(r"{\k%d}%s" % (k, _clean(word)))
            lines.append(
                f"Dialogue: 0,{_ts(group[0][1])},{_ts(group[-1][2])},Karaoke,,0,0,0,,"
                + " ".join(parts))
    return "\n".join(lines) + "\n"
