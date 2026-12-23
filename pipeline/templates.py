"""Gabarits visuels par page : couleurs, badge, zones sûres, voix de référence.

Une seule source de vérité pour les 3 pages, afin que chaque vidéo ait la
même identité sans recopier des constantes dans des scripts jetables.
"""
from dataclasses import dataclass

W, H, FPS = 1080, 1920, 30
# Zones sûres (px) : rien d'important sous l'UI de Facebook/TikTok/Shorts.
SAFE = {"top": 150, "bottom": 340, "left": 56, "right": 56}
CARD = {"x0": 48, "x1": W - 48, "y0": 1150, "y1": 1560}   # carte texte
SUB_Y = 1620  # sous-titres karaoké : au-dessus de la zone d'UI basse


@dataclass(frozen=True)
class Template:
    key: str
    badge: str
    navy: tuple
    accent: tuple
    voice: str          # voix de référence verrouillée pour la page
    voice_speed: str
    lang: str
    rtl: bool = False


TEMPLATES = {
    "francais-facile": Template(
        key="francais-facile",
        badge="Français Facile avec Torki  •  DELF • TCF • B1–B2",
        navy=(16, 42, 86), accent=(245, 124, 0),
        voice="Welcoming Courtyard", voice_speed="92%", lang="fr"),
    "essentiel-du-jour": Template(
        key="essentiel-du-jour",
        badge="L'essentiel du jour  •  L'actualité en français simple",
        navy=(11, 42, 91), accent=(249, 115, 22),
        voice="Balanced Fountain", voice_speed="100%", lang="fr"),
    "atlas-express": Template(
        key="atlas-express",
        badge="ATLAS EXPRESS  •  أطلس إكسبريس",
        navy=(11, 42, 91), accent=(249, 115, 22),
        voice="Helio", voice_speed="108%", lang="ar", rtl=True),
}


def get(key: str) -> Template:
    if key not in TEMPLATES:
        raise ValueError(f"Page inconnue: {key!r}. Choix: {sorted(TEMPLATES)}")
    return TEMPLATES[key]
