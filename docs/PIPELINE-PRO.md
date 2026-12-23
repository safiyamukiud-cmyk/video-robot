# Pipeline vidéo professionnel v2

Moteur unique de production des vidéos verticales (1080×1920, 30 fps) des
trois pages : **Français Facile avec Torki**, **L'essentiel du jour** et
**Atlas Express**. Il remplace les scripts jetables écrits vidéo par vidéo.

## Ce que le pipeline fait

| Étape | Avant (v1) | Maintenant (v2) |
|---|---|---|
| Gabarit | constantes recopiées par script | `pipeline/templates.py` : couleurs, badge, zones sûres et voix verrouillée par page |
| Sous-titres | phrase figée par écran | **karaoké mot à mot** (ASS/libass), mot en cours surligné orange, groupes de 5 mots, timing calé sur la durée réelle de chaque segment audio |
| Transitions | coupes franches entre segments concaténés | **fondus enchaînés** (xfade 0,35 s) + carte texte en fondu |
| Musique | aucune | nappe d'ambiance **synthétisée localement** (100 % libre de droits, aucun fichier externe) avec **ducking** : baisse automatique sous la voix (sidechain) |
| Audio | niveau variable | normalisation **loudnorm -14 LUFS / -1,5 dBTP** (standard réseaux sociaux) |
| Livrables | MP4 + couverture + légende, parfois script perdu | systématiques : MP4, couverture JPG, légende TXT, **script archivé MD**, rapport **QC JSON** |
| Contrôle qualité | visuel seulement | automatique : résolution, durée, codec, loudness, true peak, couverture des sous-titres (`pipeline/qc.py`) |

Règle anti-texte-inventé : le pipeline ne rend **que** le texte fourni dans
le job (cartes et sous-titres). Aucun texte n'est généré par le moteur.

## Utilisation

1. Préparer les assets d'une vidéo : une image par scène, un fichier audio
   voix par scène (voix de référence de la page, voir `templates.py`).
2. Écrire un job JSON (voir `examples/job-exemple.json`) : page, slug,
   titre, légende exacte, scènes avec `image`, `audio`, `voice_text`
   (**texte exact prononcé**, il sert aux sous-titres karaoké),
   `card_title`, `card_body`.
3. Lancer :

```bash
PYTHONPATH=. python3 -m pipeline.render chemin/vers/job.json
```

4. Vérifier le rapport QC (`<slug>-qc.json`, champ `ok`) et regarder la
   vidéo. **Rien n'est publié sans validation de l'utilisateur.**

Prérequis : Python 3.10+, Pillow, ffmpeg avec libass, xfade,
sidechaincompress et loudnorm (vérifié : ffmpeg 9.1).

## Limites honnêtes

- Le timing karaoké est **estimé** proportionnellement à la longueur des
  mots dans chaque segment audio : très proche en pratique, mais ce n'est
  pas un alignement forcé phonème par phonème. Des segments audio courts
  (une phrase) donnent le meilleur résultat.
- Les images restent des visuels fixes avec zoom lent : les clips animés
  générés sont indisponibles dans la région de l'utilisateur. Le présentateur
  ne parle pas à l'écran.
- La musique est une nappe d'ambiance discrète, pas une composition.
  Remplacer `pipeline/music.py` par de vrais morceaux libres de droits est
  possible plus tard ; le ducking fonctionnera à l'identique.
- Pour Atlas Express (arabe, RTL), les cartes et sous-titres doivent être
  vérifiés visuellement à chaque vidéo : le shaping arabe dépend de libass.

## Structure

```
pipeline/
  templates.py   gabarits des 3 pages (couleurs, badge, zones sûres, voix)
  subtitles.py   sous-titres karaoké mot à mot (ASS)
  music.py       nappe musicale libre de droits synthétisée
  qc.py          contrôle qualité automatique
  render.py      moteur de rendu (CLI)
examples/
  job-exemple.json
docs/
  PIPELINE-PRO.md  (ce fichier)
```

Les fichiers historiques du dépôt (`PROMPT.md`, `index.html`) sont conservés
tels quels.
