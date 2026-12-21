"""Appel au LLM. Mode 'mock' pour développer sans clé, 'openai_compat' pour de vrai."""
import json
import os
import re
import time
from pathlib import Path


import requests
from dotenv import load_dotenv

from .schema import Offer, Texts, Shop

load_dotenv()

PROMPTS_DIR = Path(__file__).parent.parent / "prompts"
EXTRACT_PROMPT = "extract_v2.txt"
WRITE_PROMPT = "write_v1.txt"


def _is_mock() -> bool:
    return os.getenv("LLM_PROVIDER", "mock") == "mock"


def _load_prompt(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


def _chat(system: str, user: str) -> str:
    """Appel à une API compatible OpenAI (Groq, Gemini, Mistral, Ollama...)."""
    url = os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions"
    response = requests.post(
        url,
        headers={"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"},
        json={
            "model": os.environ["LLM_MODEL"],
            "temperature": 0.2,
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
    for attempt in range(3):  # une relance si le JSON est invalide
        try:
            return Offer(**_parse_json(_chat(_load_prompt(EXTRACT_PROMPT), user)))
        except Exception as e:
            print(f"[LLM] extraction, essai {attempt + 1} échoué : {e}")
            time.sleep(2 * (attempt + 1))
    return Offer()  # tout « à compléter » plutôt que d'inventer

def write_texts(shop: Shop, offer: Offer) -> Texts:
    """Offre validée -> textes de publication FR / AR / derja."""
    if _is_mock():
        return Texts(
            fr=f"{shop.nom} : {offer.titre} !",
            ar=f"{shop.nom}: عرض خاص!",
            derja=f"{shop.nom}: عرض يجنن، ما تفوتوش!",
        )
    user = f"Commerce : {shop.model_dump_json()}\nOffre : {offer.model_dump_json()}"
    try:
        return Texts(**_parse_json(_chat(_load_prompt(WRITE_PROMPT), user)))
    except Exception:
        return Texts()  # textes vides, le commerçant les écrira