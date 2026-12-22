"""Extension « photo vers offre » : image (affiche, menu, étiquette de prix) -> texte transcrit.

Le texte lu est ensuite relu par le commerçant, puis passe par l'extraction et les garde-fous
habituels : on ne demande jamais au modèle de vision de produire directement l'offre.
"""
import base64
import io
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv
from PIL import Image, ImageOps
import json
from io import BytesIO

load_dotenv()

PROMPTS_DIR = Path(__file__).parent.parent / "prompts"
VISION_PROMPT = "vision_v1.txt"
MAX_SIDE = 1500          # pixels : réduit le temps et le coût sans perdre la lisibilité
LAST_USAGE: dict = {}    # jetons de la dernière requête (pour l'évaluation du coût)


def _is_mock() -> bool:
    return os.getenv("LLM_PROVIDER", "mock") == "mock"


def prepare_image(data: bytes) -> bytes:
    """Redresse (EXIF des photos de téléphone), réduit et convertit en JPEG."""
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=85)
    return out.getvalue()


def _clean(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`").strip()
    return text


def transcribe_image(data: bytes) -> str:
    """Image -> texte visible, tel qu'écrit. Lève une erreur claire si la config est incomplète."""
    if _is_mock():
        return "Pizza Roma\nPizza thon : 2 achetées, 1 offerte\nCe week-end"

    model = os.environ.get("VISION_MODEL")
    if not model:
        raise RuntimeError("VISION_MODEL manquant dans .env (modèle capable de lire les images)")
    base = (os.getenv("VISION_BASE_URL") or os.environ["LLM_BASE_URL"]).rstrip("/")
    key = os.getenv("VISION_API_KEY") or os.environ["LLM_API_KEY"]
    prompt = (PROMPTS_DIR / VISION_PROMPT).read_text(encoding="utf-8")
    b64 = base64.b64encode(prepare_image(data)).decode()

    payload = {
        "model": model,
        "temperature": 0,
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
        ]}],
    }
    for attempt in range(3):
        r = requests.post(base + "/chat/completions",
                          headers={"Authorization": f"Bearer {key}"}, json=payload, timeout=90)
        if r.status_code == 429 and attempt < 2:   # limite de requêtes de l'offre gratuite
            time.sleep(3 * (attempt + 1))
            continue
        r.raise_for_status()
        break
    js = r.json()
    LAST_USAGE.clear()
    LAST_USAGE.update(js.get("usage") or {})
    return _clean(js["choices"][0]["message"]["content"])


def analyze_image(data: bytes) -> dict:
    """
    Analyse une image : reconnaissance des produits et lecture du texte.
    Retourne les informations structurées pour créer une offre.
    """

    image = Image.open(BytesIO(data)).convert("RGB")
    image.thumbnail((1500, 1500))

    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    image_b64 = base64.b64encode(buffer.getvalue()).decode("utf-8")

    api_key = os.getenv("VISION_API_KEY") or os.getenv("LLM_API_KEY")
    base_url = (
        os.getenv("VISION_BASE_URL")
        or os.getenv("LLM_BASE_URL")
    )
    model = os.getenv("VISION_MODEL")

    if not model:
        raise ValueError("VISION_MODEL doit être défini dans le fichier .env")

    if not api_key or not base_url:
        raise ValueError("Configuration API Vision manquante.")

    prompt = """
    Tu es un assistant marketing pour les commerçants tunisiens.

    Analyse cette image et prépare une proposition commerciale.

    Identifie :
    - Le produit, plat ou boisson visible.
    - Le texte réellement présent dans l'image.
    - Le prix et la remise uniquement s'ils sont visibles.
    - Les dates et conditions uniquement si elles sont visibles.

    Génère aussi un titre commercial attractif et une courte description
    du produit, sans inventer de caractéristiques.

    Retourne uniquement un JSON valide avec ces champs :
    {
      "titre": "titre commercial",
      "produits": ["produit identifié"],
      "description": "description basée sur l'image",
      "prix_ou_remise": null,
      "date_debut": null,
      "date_fin": null,
      "conditions": null,
      "texte_visible": "",
      "confiance": "high"
    }

    Règles :
    - Ne jamais inventer un prix, une remise ou une date.
    - Ne pas inventer des ingrédients non identifiables.
    - Si tu ne reconnais pas le produit, indique-le clairement.
    - Les idées marketing ne sont pas des promotions confirmées.
    """

    url = base_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        url += "/chat/completions"

    response = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "temperature": 0.2,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{image_b64}"
                            },
                        },
                    ],
                }
            ],
        },
        timeout=90,
    )

    response.raise_for_status()
    result = response.json()["choices"][0]["message"]["content"]

    # Nettoyage éventuel des balises Markdown JSON
    result = result.strip()
    if result.startswith("```"):
        result = result.split("\n", 1)[1].rsplit("```", 1)[0].strip()

    return json.loads(result)