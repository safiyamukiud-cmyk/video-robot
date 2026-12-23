# Pipeline vidéo professionnel v2

Moteur unique de production des vidéos verticales (1080×1920, 30 fps) des
trois pages : **Français Facile avec Torki**, **L'essentiel du jour** et
**Atlas Express**. Il remplace les scripts jetables écrits vidéo par vidéo.

## Ce que le pipeline fait

| Étape | Avant (v1) | Maintenant (v2) |
|---|---|---|
| Gabarit | constantes recopiées par script | `pipeline/templates.py` : couleurs, badge, zones sûres et voix verrouillée par page |
| Sous-titres | phrase figée par écran | **karaoké mot à mot** (ASS/libass), mot en cours surligné orange, groupes de 4 mots, **timing réel de la voix** par alignement faster-whisper (pauses comprises), repli automatique sur l'estimation proportionnelle |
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

## Alignement mot à mot (faster-whisper)

Depuis le 23 décembre 2026, les sous-titres karaoké peuvent être calés
sur les **vrais timestamps de la voix** grâce à
[faster-whisper](https://github.com/SYSTRAN/faster-whisper) (gratuit,
local, CPU). Principe : le texte affiché reste **toujours** celui du
script du job (`voice_text`) — la transcription contient ~10 % d'erreurs
et n'est jamais affichée ; on ne lui emprunte que les timestamps de
chaque mot, appariés aux mots du script (difflib + interpolation,
ponctuation isolée fusionnée au mot précédent). Les pauses réelles entre
phrases sont captées. Test de référence : `tests-whisper/RAPPORT.md`
(modèle `base` : ~12 s de transcription pour 29 s d'audio, négligeable
face au rendu ; arabe testé brièvement, affichage RTL à vérifier
visuellement sur la première vidéo Atlas Express).

**Activation dans le job JSON** :

- absent ou `"align": true` : alignement activé (modèle `base`, langue
  du gabarit de la page) — c'est le défaut ;
- `"align": false` : désactivé, estimation proportionnelle ;
- `"align": {"model": "base", "language": "fr"}` : options explicites.

**Repli automatique et silencieux** : si faster-whisper ou le modèle est
absent, ou si l'alignement échoue pour quelque raison que ce soit, le
rendu continue avec l'estimation proportionnelle actuelle. L'alignement
ne fait jamais échouer une vidéo ; le rapport QC indique le mode utilisé
(champ `subtitle_alignment`).

**Installation** (une fois, dans le venv dédié à la racine du dépôt ;
dépendances épinglées dans `requirements.txt` — `av` 19 est incompatible
avec faster-whisper 1.2.1) :

```bash
python3 -m venv .venv-whisper
.venv-whisper/bin/pip install faster-whisper==1.2.1 av==14.2.0
```

Le modèle `base` (~140 Mo) se télécharge au premier usage dans
`modeles-whisper/`. Si faster-whisper n'est pas importable dans le
Python qui lance le rendu, `pipeline/align.py` relance automatiquement
l'alignement en sous-processus avec `.venv-whisper/` : la commande de
rendu habituelle n'a pas à changer. Surcharges possibles :
`VIDEO_ROBOT_WHISPER_PYTHON` (interpréteur) et
`VIDEO_ROBOT_WHISPER_MODELS` (cache modèle). Le venv et les modèles sont
ignorés par git (`.gitignore`).

## Limites honnêtes

- Le timing karaoké aligné par faster-whisper est précis à ~0,1 s : ce
  n'est pas un alignement phonémique forcé, mais c'est le rythme réel de
  la voix, pauses comprises. Sans faster-whisper (ou avec
  `"align": false`), le repli estime le timing proportionnellement à la
  longueur des mots ; des segments audio courts (une phrase) donnent
  alors le meilleur résultat.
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
  align.py       alignement mot à mot faster-whisper (optionnel, repli auto)
  subtitles.py   sous-titres karaoké mot à mot (ASS)
  music.py       nappe musicale libre de droits synthétisée
  qc.py          contrôle qualité automatique
  render.py      moteur de rendu (CLI)
examples/
  job-exemple.json
docs/
  PIPELINE-PRO.md  (ce fichier)
requirements.txt dépendances épinglées (Pillow, faster-whisper, av)
tests-whisper/   rapport et démo du test d'alignement du 23 décembre 2026
.venv-whisper/   venv dédié faster-whisper (ignoré par git)
modeles-whisper/ cache du modèle base (ignoré par git)
```

Les fichiers historiques du dépôt (`PROMPT.md`, `index.html`) sont conservés
tels quels.
