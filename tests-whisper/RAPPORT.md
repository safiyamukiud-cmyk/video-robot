# Test faster-whisper — alignement mot à mot des sous-titres

Date : 23 décembre 2026. Outil gratuit et local, aucun service payant, rien publié.

> **Intégré le 23 décembre 2026** dans `pipeline/align.py` (voir
> `docs/PIPELINE-PRO.md`, section « Alignement mot à mot »). Le venv et le
> modèle base ont été déplacés à la racine du dépôt (`.venv-whisper/`,
> `modeles-whisper/`, ignorés par git) ; les fichiers de test intermédiaires
> ont été supprimés, seuls ce rapport et la démo sont conservés ici.

## Verdict
**Concluant : à intégrer au pipeline.** faster-whisper fournit de vrais timestamps mot à mot, pauses comprises, en quelques secondes par vidéo. Principe retenu : **le texte affiché reste celui du script connu** (jamais la transcription, qui contient ~10 % d'erreurs) ; on n'emprunte que les timestamps, appariés aux mots du script par alignement de séquences, avec interpolation en cas d'écart.

## Installation
- Environnement isolé : `tests-whisper/venv/` (Python 3.12), faster-whisper 1.2.1, ctranslate2 4.9.4, CPU int8.
- Temps : venv 4 s + pip 80 s. Piège rencontré : `av` 19 incompatible avec faster-whisper 1.2.1 (`metadata_errors`) ; corrigé en épinglant `av==14.2.0` (+23 s). À épingler dans les dépendances du pipeline.
- Disque : venv 407 Mo ; modèles téléchargés 211 Mo au total (tiny ≈ 73 Mo, base ≈ 138 Mo).

## Test français (audio réel)
6 segments voix de la démo pipeline v2 « Il faut que » (voix Welcoming Courtyard 92 %), 29,1 s d'audio au total, `word_timestamps=True`, langue fr, beam 5.

| Modèle | Transcription 29,1 s | WER vs script | RAM max | Chargement |
|---|---|---|---|---|
| tiny | 5,8 s | 9/86 mots (10,5 %) | 266 Mo | 1,9 s (après téléchargement) |
| base | 12,3 s | 9/86 mots (10,5 %) | 367 Mo | ~2 s (1er lancement 93 s = téléchargement) |

Exemples d'erreurs de transcription (sans conséquence, texte du script conservé) :
- tiny : « en utilisant » pour « on utilise », « agitions » pour « agissions », « critterait pense » pour « Écris ta réponse ».
- base : « tu fêtes et devoir » pour « tu fais tes devoirs », « France niveau B2 » pour « Phrase niveau bé deux », « Écrite à réponse » pour « Écris ta réponse ».
- Les deux modèles reconnaissent correctement les formes clés du cours : « il faut que tu fasses », « tu viennes » (base : « vienne »), « subjonctif », « indicatif ».
- Qualité des timestamps : débuts de mots cohérents, **pauses entre phrases captées** (ex. segment 2 : « que, » finit à 1,12 s, « on » commence à 1,56 s) — c'est exactement ce que l'estimation proportionnelle ne sait pas faire.

## Test arabe rapide (Atlas Express)
20 premières secondes du reel du 23 décembre, modèle base, langue ar : transcription en ~6 s, timestamps mot à mot présents et plausibles. Erreurs de texte du même ordre (« سباح الخير » pour « صباح الخير », « مدلة » pour « ميدلت ») : même principe, script connu + timestamps empruntés. L'affichage RTL des sous-titres ASS reste à vérifier visuellement sur une première vidéo Atlas.

## Prototype produit
- `prototype_align.py` : apparie les mots du script aux timestamps (difflib), génère l'ASS karaoké dans le style existant de `pipeline/subtitles.py` (groupes de 4 mots, surlignage orange).
- `sous-titres-alignes-whisper.ass` : 26 lignes, mêmes timings de scènes que le pipeline (LEAD 0,45 s, PAUSE 0,35 s).
- `alignement-mots.json` : timestamps absolus de chaque mot du script.
- `demo-sous-titres-whisper.mp4` : démo complète rendue avec ces sous-titres (segments et musique réutilisés), 33,5 s, 1080×1920, H.264 High **yuvj420p**, AAC, faststart, 18,4 Mo. Rendu ffmpeg : 1 min 56 s. Contrôle visuel sur images extraites : sous-titres lisibles, surlignage en cours visible (`controle-frames.jpg`).
- `test_whisper.py`, `resultats-tiny.json`, `resultats-base.json` : script et résultats bruts.

## Limites
- ~10 % d'erreurs de transcription sur voix de synthèse : ne jamais afficher le texte reconnu.
- Ponctuation isolée du script (« ? », « : ») traitée comme mot : à fusionner avec le mot précédent lors de l'intégration.
- Timestamps estimés par le modèle (pas un alignement phonémique forcé) : précision de l'ordre de 0,1 s, suffisante pour le karaoké.
- Accent/voix réels non testés (voix de synthèse seulement) ; arabe testé brièvement.
- ~620 Mo sur le disque (venv + modèles) ; supprimable sans risque, réinstallable en ~2 min.

## Recommandation d'intégration
1. Ajouter au pipeline une étape optionnelle `align.py` : pour chaque segment voix, transcrire avec le modèle **base** (12 s par vidéo de 30 s, négligeable face aux 4–5 min de rendu), apparier au `voice_text`, produire les timings réels ; repli automatique sur l'estimation proportionnelle actuelle si faster-whisper est absent ou échoue.
2. Épingler `faster-whisper==1.2.1` et `av==14.2.0` ; télécharger le modèle base une seule fois et le mettre en cache.
3. Fusionner la ponctuation isolée, garder groupes de 4 mots et style ASS actuels.
4. Tester ensuite sur une vidéo Atlas Express pour valider le RTL avec vrais timestamps.
