# video-robot

Robot de production des vidéos verticales des pages **Français Facile avec
Torki**, **L'essentiel du jour** et **Atlas Express**.

## Pipeline professionnel v2 (décembre 2026)

Le moteur de rendu est dans `pipeline/` : gabarits par page, sous-titres
karaoké mot à mot calés sur la voix par alignement faster-whisper
(optionnel, repli automatique), transitions fondues, musique libre de
droits avec baisse automatique sous la voix, normalisation audio
-14 LUFS, couverture, légende, script archivé et contrôle qualité
automatique à chaque vidéo.

Documentation complète : [`docs/PIPELINE-PRO.md`](docs/PIPELINE-PRO.md)
Exemple de job : [`examples/job-exemple.json`](examples/job-exemple.json)

```bash
PYTHONPATH=. python3 -m pipeline.render chemin/vers/job.json
```

Rien n'est publié sans validation préalable de l'utilisateur.

## Historique

- `PROMPT.md` : premier prompt vidéo (Darija, style vintage) — conservé.
- `index.html` : ancienne page de présentation TCF Canada — conservée.
