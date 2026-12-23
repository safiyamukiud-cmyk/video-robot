"""Musique de fond 100 % libre de droits : nappe synthétisée localement.

Aucun fichier externe, aucun droit à vérifier : des accords doux générés par
ffmpeg (sinusoïdes + harmoniques, filtre passe-bas). Le niveau est ensuite
baissé automatiquement sous la voix (ducking, voir render.py).
"""
import subprocess

# Progression douce La mineur - Fa - Do - Sol (fréquences fondamentales, Hz)
CHORDS = [(110.0, 164.81, 261.63), (87.31, 174.61, 261.63),
          (130.81, 196.0, 329.63), (98.0, 196.0, 293.66)]
CHORD_SECONDS = 4.0


def make_bed(path: str, duration: float) -> str:
    """Génère une nappe d'ambiance de `duration` secondes (WAV stéréo 48 kHz)."""
    n_chords = int(duration // CHORD_SECONDS) + 2
    inputs, parts, idx = [], [], 0
    for i in range(n_chords):
        chord = CHORDS[i % len(CHORDS)]
        for freq in chord:
            inputs += ["-f", "lavfi", "-t", str(CHORD_SECONDS + 1.0),
                       "-i", f"sine=frequency={freq}:sample_rate=48000"]
            delay = int(i * CHORD_SECONDS * 1000)
            parts.append(
                f"[{idx}:a]volume=0.16,afade=t=in:st=0:d=1.2,"
                f"afade=t=out:st={CHORD_SECONDS - 0.2}:d=1.2,"
                f"adelay={delay}|{delay}[c{idx}]")
            idx += 1
    labels = "".join(f"[c{i}]" for i in range(len(parts)))
    fc = (";".join(parts) + f";{labels}amix=inputs={len(parts)}:normalize=0,"
          f"lowpass=f=900,atrim=0:{duration:.3f},"
          f"afade=t=in:st=0:d=0.8,afade=t=out:st={max(0, duration - 1.5):.3f}:d=1.5,"
          "aformat=channel_layouts=stereo[out]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs,
                    "-filter_complex", fc, "-map", "[out]", path],
                   check=True)
    return path
