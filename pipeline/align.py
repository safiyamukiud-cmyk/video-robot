"""Alignement mot à mot des sous-titres avec faster-whisper (optionnel).

Principe (validé par le test du 23 décembre 2026, voir
tests-whisper/RAPPORT.md) : le texte affiché reste **toujours** celui du
script du job (`voice_text`), jamais la transcription — celle-ci contient
~10 % d'erreurs. On n'emprunte à faster-whisper que les timestamps de
chaque mot reconnu, appariés aux mots du script par alignement de
séquences (difflib), avec interpolation linéaire en cas d'écart. Les
pauses réelles entre phrases sont ainsi captées, ce que l'estimation
proportionnelle de `subtitles.py` ne sait pas faire.

Repli automatique et silencieux : si faster-whisper ou le modèle est
absent, ou si quoi que ce soit échoue, `align_scenes` renvoie
``{"used": False, ...}`` et le rendu continue avec l'estimation
proportionnelle actuelle. L'alignement ne doit jamais faire échouer une
vidéo.

Activation dans le job JSON :
- absent ou ``"align": true``  -> alignement activé (modèle ``base``,
  langue du gabarit de la page) ;
- ``"align": false``           -> désactivé, estimation proportionnelle ;
- ``"align": {"model": "base", "language": "fr"}`` -> options explicites.

Dépendances épinglées (voir requirements.txt) : faster-whisper==1.2.1,
av==14.2.0 (av 19 est incompatible). Installation recommandée dans le
venv dédié ``.venv-whisper/`` à la racine du dépôt, modèle mis en cache
dans ``modeles-whisper/`` : si faster-whisper n'est pas importable dans
le Python courant, ce module relance automatiquement l'alignement en
sous-processus avec ce venv, donc la commande de rendu habituelle
(``python3 -m pipeline.render job.json``) en bénéficie sans changement.
Variables d'environnement de surcharge : ``VIDEO_ROBOT_WHISPER_PYTHON``
(interpréteur du venv) et ``VIDEO_ROBOT_WHISPER_MODELS`` (cache modèle).
"""
import difflib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_MODEL = "base"
# Ponctuation isolée à fusionner au mot précédent (« ? », « : », « ! »…).
_PUNCT_ONLY = re.compile(r"^[^\w]+$", re.UNICODE)


def script_words(text: str):
    """Mots du script, ponctuation isolée fusionnée au mot précédent."""
    words = []
    for tok in re.split(r"\s+", (text or "").strip()):
        if not tok:
            continue
        if words and _PUNCT_ONLY.match(tok):
            words[-1] += " " + tok  # « fais ? » : espace typographique gardée
        else:
            words.append(tok)
    return words


def _norm(word: str) -> str:
    """Forme comparable : minuscules, sans accents ni ponctuation.

    Conserve les lettres arabes (\\w Unicode) pour Atlas Express ; les
    voyelles brèves arabes (marques combinantes) sont retirées.
    """
    w = unicodedata.normalize("NFKD", word.lower().replace("’", "'"))
    w = "".join(c for c in w if not unicodedata.combining(c))
    return re.sub(r"[^\w']", "", w, flags=re.UNICODE)


def align_words(words, hyp_words):
    """[(mot, début, fin)] relatifs au segment audio.

    `words` : mots du script (texte affiché). `hyp_words` : mots reconnus
    par faster-whisper, dicts {word, start, end}. Appariement difflib,
    trous comblés par interpolation linéaire entre voisins connus.
    """
    a = [_norm(w) for w in words]
    b = [_norm(h["word"]) for h in hyp_words]
    out = [None] * len(a)
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("equal", "replace"):
            for k in range(min(i2 - i1, j2 - j1)):
                h = hyp_words[j1 + k]
                out[i1 + k] = (float(h["start"]), float(h["end"]))
    known = [i for i, v in enumerate(out) if v]
    if not known:
        return None
    for i in range(len(out)):
        if out[i]:
            continue
        prev = max([k for k in known if k < i], default=None)
        nxt = min([k for k in known if k > i], default=None)
        if prev is not None and nxt is not None:
            t0, t1 = out[prev][1], out[nxt][0]
            step = (t1 - t0) / (nxt - prev)
            out[i] = (t0 + step * (i - prev - 1), t0 + step * (i - prev))
        elif prev is not None:
            out[i] = (out[prev][1], out[prev][1] + 0.25)
        else:
            out[i] = (max(0.0, out[nxt][0] - 0.25), out[nxt][0])
    return [(w, s, e) for w, (s, e) in zip(words, out)]


def _model_dir():
    env = os.environ.get("VIDEO_ROBOT_WHISPER_MODELS")
    if env:
        return env
    return os.path.join(ROOT, "modeles-whisper")


def _transcribe(request):
    """Cœur faster-whisper. Lève ImportError si l'outil est absent."""
    from faster_whisper import WhisperModel

    t0 = time.time()
    model = WhisperModel(request.get("model") or DEFAULT_MODEL,
                         device="cpu", compute_type="int8",
                         download_root=_model_dir())
    scenes_out = []
    for sc in request["scenes"]:
        segments, _info = model.transcribe(
            sc["audio"], language=request.get("language") or None,
            word_timestamps=True, beam_size=5)
        hyp = []
        for seg in segments:
            for w in seg.words or []:
                hyp.append({"word": w.word.strip(),
                            "start": float(w.start), "end": float(w.end)})
        words = script_words(sc["voice_text"])
        timings = align_words(words, hyp) if words and hyp else None
        if timings is None:
            scenes_out.append(None)
            continue
        # Temps absolus, monotones, bornés à la fenêtre de la voix.
        lo = sc["voice_start"]
        hi = sc["voice_start"] + sc["voice_duration"] + 0.2
        absolute, last = [], lo
        for word, s, e in timings:
            s = min(max(lo + s, last), hi)
            e = min(max(lo + e, s + 0.05), hi + 0.05)
            absolute.append([word, round(s, 3), round(e, 3)])
            last = s
        scenes_out.append(absolute)
    return {"ok": True, "model": request.get("model") or DEFAULT_MODEL,
            "seconds": round(time.time() - t0, 2), "scenes": scenes_out}


def _venv_python():
    env = os.environ.get("VIDEO_ROBOT_WHISPER_PYTHON")
    candidates = [env] if env else []
    candidates += [os.path.join(ROOT, ".venv-whisper", "bin", "python"),
                   os.path.join(ROOT, "tests-whisper", "venv", "bin", "python")]
    for cand in candidates:
        if cand and os.path.isfile(cand) and os.path.abspath(cand) != os.path.abspath(sys.executable):
            return cand
    return None


def _transcribe_via_venv(request):
    """Relance l'alignement avec le venv dédié (sous-processus)."""
    python = _venv_python()
    if not python:
        raise ImportError("faster-whisper absent et venv .venv-whisper introuvable")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                     encoding="utf-8") as fh:
        json.dump(request, fh, ensure_ascii=False)
        req_path = fh.name
    try:
        env = dict(os.environ, PYTHONPATH=ROOT)
        r = subprocess.run([python, "-m", "pipeline.align", req_path],
                           capture_output=True, text=True, env=env, timeout=900)
        if r.returncode:
            raise RuntimeError((r.stderr or r.stdout)[-500:])
        return json.loads(r.stdout.strip().splitlines()[-1])
    finally:
        os.unlink(req_path)


def align_scenes(scenes, base_dir, language=None, model=DEFAULT_MODEL):
    """Ajoute `word_timings` à chaque scène si l'alignement réussit.

    Renvoie un dict d'info pour le rapport QC ; ne lève jamais.
    """
    request = {
        "model": model, "language": language,
        "scenes": [{"audio": os.path.join(base_dir, sc["audio"]),
                    "voice_text": sc["voice_text"],
                    "voice_start": sc["voice_start"],
                    "voice_duration": sc["voice_duration"]}
                   for sc in scenes],
    }
    try:
        try:
            result = _transcribe(request)
        except ImportError:
            result = _transcribe_via_venv(request)
        if not result.get("ok"):
            raise RuntimeError(result.get("error", "alignement refusé"))
        aligned = 0
        for sc, timings in zip(scenes, result["scenes"]):
            if timings:
                sc["word_timings"] = [tuple(t) for t in timings]
                aligned += 1
        if not aligned:
            return {"used": False, "model": model,
                    "reason": "aucun mot reconnu, repli estimation"}
        return {"used": True, "model": result.get("model", model),
                "language": language, "seconds": result.get("seconds"),
                "scenes_aligned": aligned, "scenes_total": len(scenes)}
    except Exception as exc:  # repli silencieux : jamais bloquer un rendu
        return {"used": False, "model": model,
                "reason": f"{type(exc).__name__}: {exc}"[:300]}


if __name__ == "__main__":  # mode worker, appelé par _transcribe_via_venv
    with open(sys.argv[1], encoding="utf-8") as fh:
        req = json.load(fh)
    try:
        print(json.dumps(_transcribe(req), ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({"ok": False,
                          "error": f"{type(exc).__name__}: {exc}"[:500]},
                         ensure_ascii=False))
        sys.exit(1)
