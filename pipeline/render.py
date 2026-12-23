"""Pipeline vidéo professionnel v2 — un seul moteur pour les 3 pages.

Entrée : un fichier job JSON décrivant les scènes (image, audio voix, texte
exact de la voix, carte titre). Sorties systématiques : MP4 1080x1920
(transitions fondues, zoom lent alterné, carte texte du gabarit de la page,
sous-titres karaoké mot à mot, musique libre de droits baissée sous la voix,
audio normalisé -14 LUFS), couverture JPG, légende TXT, script archivé MD et
rapport QC JSON. Rien n'est publié : la validation reste humaine.

Usage : python3 -m pipeline.render examples/mon-job.json
"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

from . import align, music, qc, subtitles, templates
from .templates import CARD, FPS, H, W

BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
LEAD, PAUSE, HOLD, XFADE = 0.45, 0.35, 2.2, 0.35


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"{cmd[0]} a échoué:\n{r.stderr[-2500:]}")
    return r


def font(size, bold=True):
    return ImageFont.truetype(BOLD if bold else REG, size)


def wrap(draw, text, f, maxw):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if draw.textlength(trial, font=f) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def overlay_png(tpl, title, body, path):
    title = title.replace("✅", "✓").replace("❌", "✗")
    body = body.replace("✅", "✓").replace("❌", "✗")
    """Badge de page + carte texte dans les zones sûres du gabarit."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = font(34)
    tw = d.textlength(tpl.badge, font=f)
    d.rounded_rectangle([(W - tw) / 2 - 34, 56, (W + tw) / 2 + 34, 136],
                        radius=40, fill=tpl.navy + (228,))
    d.text(((W - tw) / 2, 76), tpl.badge, font=f, fill=(255, 255, 255, 255))
    d.rounded_rectangle([CARD["x0"] + 8, CARD["y0"] + 12, CARD["x1"] + 8, CARD["y1"] + 12],
                        radius=48, fill=(0, 0, 0, 90))
    d.rounded_rectangle([CARD["x0"], CARD["y0"], CARD["x1"], CARD["y1"]],
                        radius=48, fill=(255, 255, 255, 244))
    d.rounded_rectangle([CARD["x0"], CARD["y0"], CARD["x1"], CARD["y0"] + 32],
                        radius=16, fill=tpl.accent + (255,))
    d.rectangle([CARD["x0"], CARD["y0"] + 16, CARD["x1"], CARD["y0"] + 32],
                fill=tpl.accent + (255,))
    y = CARD["y0"] + 62
    for size in (84, 72, 62, 54):  # titre : plus grande taille qui tient
        lines = wrap(d, title, font(size), CARD["x1"] - CARD["x0"] - 110)
        if len(lines) <= 2:
            break
    for line in lines:
        tw = d.textlength(line, font=font(size))
        d.text(((W - tw) / 2, y), line, font=font(size), fill=tpl.navy + (255,))
        y += int(size * 1.18)
    y += 22
    for bsize in (50, 45, 40, 36):  # corps : réduire jusqu'à tenir dans la carte
        blines = wrap(d, body, font(bsize, bold=False), CARD["x1"] - CARD["x0"] - 110)
        if y + len(blines) * int(bsize * 1.2) <= CARD["y1"] - 24:
            break
    for line in blines:
        tw = d.textlength(line, font=font(bsize, bold=False))
        d.text(((W - tw) / 2, y), line, font=font(bsize, bold=False),
               fill=(51, 65, 85, 255))
        y += int(bsize * 1.2)
    img.save(path)
    return path


def cover_jpg(tpl, image, title, path):
    bg = Image.open(image).convert("RGB")
    scale = max(W / bg.width, H / bg.height)
    bg = bg.resize((int(bg.width * scale), int(bg.height * scale)))
    x, y = (bg.width - W) // 2, (bg.height - H) // 2
    bg = bg.crop((x, y, x + W, y + H))
    d = ImageDraw.Draw(bg, "RGBA")
    d.rectangle([0, H - 640, W, H], fill=tpl.navy + (215,))
    d.rectangle([0, H - 640, W, H - 616], fill=tpl.accent + (255,))
    yy = H - 560
    for line in wrap(d, title, font(92), W - 140):
        tw = d.textlength(line, font=font(92))
        d.text(((W - tw) / 2, yy), line, font=font(92), fill=(255, 255, 255))
        yy += 112
    f = font(38)
    tw = d.textlength(tpl.badge, font=f)
    d.text(((W - tw) / 2, yy + 26), tpl.badge, font=f, fill=(255, 220, 180))
    bg.save(path, quality=90)
    return path


def render(job_path: str) -> dict:
    with open(job_path, encoding="utf-8") as fh:
        job = json.load(fh)
    tpl = templates.get(job["page"])
    base = os.path.dirname(os.path.abspath(job_path))
    out_dir = os.path.join(base, job.get("output_dir", "out"))
    work = os.path.join(out_dir, "work-" + job["slug"])
    os.makedirs(work, exist_ok=True)
    scenes = job["scenes"]

    # --- timings : la voix commande, tout le reste suit ---
    t = 0.0
    for i, sc in enumerate(scenes):
        gap = LEAD if i == 0 else PAUSE
        sc["voice_duration"] = qc.duration(os.path.join(base, sc["audio"]))
        sc["voice_start"] = t + gap
        sc["scene_duration"] = gap + sc["voice_duration"] + (HOLD if i == len(scenes) - 1 else 0)
        t += sc["scene_duration"]
    total = t

    # --- alignement mot à mot (optionnel, repli silencieux) ---
    # Job : "align": false pour désactiver, {"model":..., "language":...}
    # pour régler ; absent/true = activé (modèle base, langue de la page).
    align_opt = job.get("align", True)
    if align_opt:
        opts = align_opt if isinstance(align_opt, dict) else {}
        alignment = align.align_scenes(
            scenes, base,
            language=opts.get("language", tpl.lang),
            model=opts.get("model", align.DEFAULT_MODEL))
    else:
        alignment = {"used": False, "reason": "désactivé dans le job"}

    # --- segments vidéo : zoom lent alterné + carte qui apparaît en fondu ---
    seg_files = []
    for i, sc in enumerate(scenes):
        extra = XFADE if i < len(scenes) - 1 else 0
        frames = int(round((sc["scene_duration"] + extra) * FPS))
        zoom = (f"1+0.09*on/{frames}" if i % 2 == 0 else f"1.09-0.09*on/{frames}")
        ov = overlay_png(tpl, sc["card_title"], sc.get("card_body", ""),
                         os.path.join(work, f"overlay-{i}.png"))
        seg = os.path.join(work, f"segment-{i}.mp4")
        fc = (f"[0:v]scale=2160:3840:flags=lanczos,"
              f"zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
              f":d={frames}:s={W}x{H}:fps={FPS}[bg];"
              f"[1:v]format=rgba,fade=t=in:st=0.15:d=0.35:alpha=1[ov];"
              f"[bg][ov]overlay=0:0,format=yuv420p[v]")
        run(["ffmpeg", "-y", "-v", "error", "-loop", "1",
             "-i", os.path.join(base, sc["image"]), "-loop", "1", "-i", ov,
             "-filter_complex", fc, "-map", "[v]", "-frames:v", str(frames),
             "-r", str(FPS), "-c:v", "libx264", "-crf", "18",
             "-preset", "medium", "-pix_fmt", "yuv420p", "-profile:v", "high", seg])
        seg_files.append(seg)

    # --- transitions fondues entre scènes (xfade) ---
    inputs = []
    for seg in seg_files:
        inputs += ["-i", seg]
    if len(seg_files) > 1:
        parts, prev, offset = [], "[0:v]", 0.0
        for i in range(1, len(seg_files)):
            offset += scenes[i - 1]["scene_duration"]
            label = "[vout]" if i == len(seg_files) - 1 else f"[x{i}]"
            parts.append(f"{prev}[{i}:v]xfade=transition=fade:duration={XFADE}"
                         f":offset={offset:.3f}{label}")
            prev = label
        vfilter = ";".join(parts)
    else:
        vfilter = "[0:v]null[vout]"

    # --- audio : voix placée au timing exact + musique duckée + loudnorm ---
    ass_path = os.path.join(work, "subtitles.ass")
    with open(ass_path, "w", encoding="utf-8") as fh:
        fh.write(subtitles.build_ass(scenes, tpl))
    audio_inputs, voice_parts, voice_labels = [], [], []
    for i, sc in enumerate(scenes):
        idx = len(seg_files) + i
        audio_inputs += ["-i", os.path.join(base, sc["audio"])]
        delay = int(sc["voice_start"] * 1000)
        voice_parts.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                           f"adelay={delay}|{delay}[vo{i}]")
        voice_labels.append(f"[vo{i}]")
    afilter = ";".join(voice_parts)
    afilter += (f";{''.join(voice_labels)}amix=inputs={len(scenes)}:normalize=0,"
                f"apad,atrim=0:{total:.3f},asplit=2[voice][key]")
    if job.get("music", True):
        bed = music.make_bed(os.path.join(work, "music-bed.wav"), total)
        audio_inputs += ["-i", bed]
        midx = len(seg_files) + len(scenes)
        afilter += (f";[{midx}:a]aresample=48000,volume=0.5[mus];"
                    "[mus][key]sidechaincompress=threshold=0.02:ratio=12:"
                    "attack=80:release=600[ducked];"
                    "[voice][ducked]amix=inputs=2:normalize=0[mix]")
    else:
        afilter += ";[voice]anull[mix]"
    afilter += ";[mix]loudnorm=I=-14:TP=-1.5:LRA=11[aout]"

    out_mp4 = os.path.join(out_dir, job["slug"] + ".mp4")
    run(["ffmpeg", "-y", "-v", "error", *inputs, *audio_inputs,
         "-filter_complex",
         vfilter.replace("[vout]", "[vpre]") + f";[vpre]ass={ass_path}[vout];" + afilter,
         "-map", "[vout]", "-map", "[aout]", "-t", f"{total:.3f}",
         "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-profile:v", "high", "-movflags", "+faststart",
         "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out_mp4])

    # --- livrables systématiques : couverture, légende, script, QC ---
    cover = cover_jpg(tpl, os.path.join(base, scenes[0]["image"]), job["title"],
                      os.path.join(out_dir, job["slug"] + "-couverture.jpg"))
    caption = os.path.join(out_dir, job["slug"] + "-legende.txt")
    with open(caption, "w", encoding="utf-8") as fh:
        fh.write(job["caption"].rstrip() + "\n")
    script = os.path.join(out_dir, job["slug"] + "-script.md")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(f"# {job['title']}\n\nPage : {tpl.badge}\n"
                 f"Voix de référence : {tpl.voice} à {tpl.voice_speed}\n\n")
        for i, sc in enumerate(scenes, 1):
            fh.write(f"## Scène {i} — {sc['card_title']}\n{sc['voice_text']}\n\n")
    report = qc.check(out_mp4, scenes)
    report.update({"page": tpl.key, "voice": tpl.voice,
                   "voice_speed": tpl.voice_speed, "music_ducking": bool(job.get("music", True)),
                   "subtitle_alignment": alignment})
    with open(os.path.join(out_dir, job["slug"] + "-qc.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    return {"video": out_mp4, "cover": cover, "caption": caption,
            "script": script, "qc": report}


if __name__ == "__main__":
    result = render(sys.argv[1])
    print(json.dumps(result, ensure_ascii=False, indent=2))
