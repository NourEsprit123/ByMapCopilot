"""Appel au LLM. Mode 'mock' pour développer sans clé, 'openai_compat' pour de vrai."""
import json
import os
import re
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

from . import guardrails
from .schema import Offer, Texts, Shop

load_dotenv()

PROMPTS_DIR = Path(__file__).parent.parent / "prompts"
EXTRACT_PROMPT = "extract_v4.txt"
WRITE_PROMPT = "write_v5"  # préfixe : write_v5_fr.txt, write_v5_ar.txt, write_v5_derja.txt


def _is_mock() -> bool:
    return os.getenv("LLM_PROVIDER", "mock") == "mock"


def _load_prompt(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


def _chat(system: str, user: str, temperature: float = 0.2) -> str:
    """Appel à une API compatible OpenAI (Groq, Gemini, Mistral, Ollama...)."""
    url = os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions"
    response = requests.post(
        url,
        headers={"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"},
        json={
            "model": os.environ["LLM_MODEL"],
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        },
        timeout=60,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]


def _parse_json(text: str) -> dict:
    """Retire d'éventuelles balises ```json avant de lire le JSON."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    return json.loads(text)


def _coerce_offer(data: dict) -> Offer:
    """Rend la sortie du LLM conforme au schéma : « null » texte, nombres, produits en chaîne."""
    if not isinstance(data, dict):
        raise ValueError("le JSON n'est pas un objet")

    def clean(v):
        if v is None:
            return None
        v = str(v).strip()
        return None if v.lower() in ("", "null", "none", "n/a", "-") else v

    produits = data.get("produits") or []
    if isinstance(produits, str):
        produits = re.split(r"[,;]", produits)
    return Offer(
        titre=clean(data.get("titre")),
        produits=[c for c in (clean(p) for p in produits) if c],
        prix_ou_remise=clean(data.get("prix_ou_remise")),
        date_debut=clean(data.get("date_debut")),
        date_fin=clean(data.get("date_fin")),
        conditions=clean(data.get("conditions")),
    )


def extract_offer(shop: Shop, request_text: str) -> Offer:
    """Texte libre -> Offer validée par Pydantic."""
    if _is_mock():
        return Offer(
            titre="Offre pizza thon",
            produits=["pizza thon"],
            prix_ou_remise="2 achetées = 1 offerte",
            date_debut=None,
            date_fin="ce week-end",
            conditions=None,
        )
    user = f"Commerce : {shop.model_dump_json()}\nDemande : {request_text}"
    for attempt in range(3):  # relances si le JSON est invalide
        try:
            return _coerce_offer(_parse_json(_chat(_load_prompt(EXTRACT_PROMPT), user, temperature=0)))
        except Exception as e:
            print(f"[LLM] extraction, essai {attempt + 1} échoué : {e}")
            time.sleep(2 * (attempt + 1))
    return Offer()  # tout « à compléter » plutôt que d'inventer


def _sentence(s) -> str:
    """Nettoie une phrase : espaces propres, majuscule initiale, ponctuation finale."""
    s = re.sub(r"\s+", " ", str(s or "")).strip().strip('"«» ')
    if not s:
        return ""
    s = s[0].upper() + s[1:]
    if s[-1] not in ".!?…؟" and (s[-1].isalnum() or s[-1] in ")%"):
        s += "."
    return s


def _assemble(data: dict, offer: Offer) -> str:
    """Ordre fixe : accroche, offre, dates, conditions, invitation. Rien ne doit manquer."""
    parts = [_sentence(data.get("accroche")), _sentence(data.get("offre"))]
    if offer.date_debut or offer.date_fin:
        parts.append(_sentence(data.get("dates")))
    if offer.conditions:
        parts.append(_sentence(data.get("conditions")))
    parts.append(_sentence(data.get("invitation")))
    if not all(parts):
        raise ValueError("segment manquant (accroche, offre, dates, conditions ou invitation)")
    return " ".join(parts)


def _write_one(lang: str, shop: Shop, offer: Offer, feedback: list[str] | None = None) -> str:
    system = _load_prompt(f"{WRITE_PROMPT}_{lang}.txt")
    ville_ar = guardrails.VILLES_AR.get(guardrails._norm(shop.ville), shop.ville)
    if offer.date_debut and offer.date_debut == offer.date_fin:
        dates = f"Période : {offer.date_debut} (une seule expression, ne dis pas « du … au … »)"
    else:
        dates = (f"Date de début : {offer.date_debut or 'null'}\n"
                 f"Date de fin : {offer.date_fin or 'null'}")
    user = (
        f"Nom du commerce (à recopier tel quel) : {shop.nom}\n"
        f"Catégorie : {shop.categorie}\n"
        f"Ville : {shop.ville} (en arabe : {ville_ar})\n"
        f"Produits : {', '.join(offer.produits) or 'null'}\n"
        f"Prix ou remise : {offer.prix_ou_remise or 'null'}\n"
        f"{dates}\n"
        f"Conditions : {offer.conditions or 'null'}"
    )
    if feedback:
        user += "\n\nTa version précédente était fausse. Corrige : " + " ; ".join(feedback)
    return _assemble(_parse_json(_chat(system, user, temperature=0.3)), offer)


def write_texts(shop: Shop, offer: Offer) -> tuple[Texts, dict[str, list[str]]]:
    """Offre -> textes FR / AR / derja (une langue par appel) + problèmes restants."""
    if _is_mock():
        return Texts(
            fr=f"{shop.nom} : {offer.titre} !",
            ar=f"{shop.nom}: عرض خاص!",
            derja=f"{shop.nom}: عرض يجنن!",
        ), {}
    out, problems = {}, {}
    for lang in ("fr", "ar", "derja"):
        feedback, text, pb = None, "", []
        for _ in range(3):
            try:
                text = _write_one(lang, shop, offer, feedback)
            except Exception as e:
                print(f"[LLM] {lang} : {e}")
                pb = [f"erreur LLM : {e}"]
                feedback = [f"réponse invalide ({e}) : renvoie le JSON demandé avec toutes les clés"]
                time.sleep(2)
                continue
            pb = guardrails.check_text(lang, text, shop, offer)
            if not pb:
                break
            feedback = pb
        out[lang], problems[lang] = text, pb  # problèmes restants -> alertes à l'écran
    return Texts(**out), problems