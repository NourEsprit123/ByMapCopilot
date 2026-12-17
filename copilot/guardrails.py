"""Garde-fous déterministes : le LLM propose, le code vérifie."""
import re
from .schema import Offer

FIELDS = ["titre", "produits", "prix_ou_remise", "date_debut", "date_fin", "conditions"]

# (expression régulière, message d'alerte). À enrichir et à mesurer dans l'évaluation.
MISLEADING_RULES = [
    (r"\bgratuit(e|s)?\b|مجاني|مجانا|بلاش|ببلاش",
     "« gratuit » : vérifier qu'aucun achat n'est exigé (sinon écrire « offert »)."),
    (r"le moins cher|الأرخص|أرخص",
     "Superlatif non prouvable (« le moins cher »)."),
    (r"\b(meilleur|meilleure|n\s?°?\s?1|numéro 1|unique)\b|الأفضل|رقم 1",
     "Superlatif ou revendication non prouvable."),
    (r"garanti|100\s?%|مضمون",
     "Promesse absolue (« garanti », « 100 % ») à justifier."),
    (r"dernière chance|stock limité|plus que \d+",
     "Pression artificielle possible : vérifier que c'est exact."),
]


def missing_fields(offer: Offer) -> list[str]:
    """Liste des champs absents (None, chaîne vide ou liste vide)."""
    out = []
    for f in FIELDS:
        v = getattr(offer, f)
        if v is None or v == "" or v == []:
            out.append(f)
    return out


def _numbers(s: str) -> set[str]:
    return set(re.findall(r"\d+(?:[.,]\d+)?", s or ""))


def remove_invented_values(offer: Offer, source_text: str) -> tuple[Offer, list[str]]:
    """Si un champ contient un nombre absent de la demande, on le vide et on alerte."""
    allowed = _numbers(source_text)
    alerts = []
    data = offer.model_copy()
    for f in ["prix_ou_remise", "date_debut", "date_fin", "conditions"]:
        val = getattr(data, f)
        if val and not _numbers(val).issubset(allowed):
            alerts.append(f"Valeur inventée supprimée dans « {f} » : {val}")
            setattr(data, f, None)
    return data, alerts


def detect_misleading(*texts: str) -> list[str]:
    """Retourne les alertes de formulation trompeuse trouvées dans les textes."""
    found = []
    for rule, msg in MISLEADING_RULES:
        if any(re.search(rule, t or "", re.IGNORECASE) for t in texts):
            found.append(msg)
    return found