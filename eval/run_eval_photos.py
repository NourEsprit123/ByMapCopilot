"""Évaluation de l'extension photo : python eval/run_eval_photos.py [--tesseract]

Pour chaque image : lecture (modèle de vision) -> extraction -> garde-fous -> comparaison
avec les valeurs attendues. Écrit eval/results_photos.json et affiche un tableau Markdown.
"""
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from copilot import guardrails as g          # noqa: E402
from copilot import llm, vision              # noqa: E402
from copilot.schema import Shop              # noqa: E402

ROOT = Path(__file__).parent
FIELDS = ["produits", "prix_ou_remise", "date_debut", "date_fin", "conditions"]


def _k(x) -> str:
    return re.sub(r"[^\w%]+", " ", g._norm(x or "")).strip()


def same(pred, exp) -> bool:
    if not pred and not exp:
        return True
    if not pred or not exp:
        return False
    a, b = _k(pred), _k(exp)
    return a == b or a in b or b in a


def same_products(pred, exp) -> bool:
    if not pred and not exp:
        return True
    return len(pred) == len(exp) and all(any(same(p, e) for p in pred) for e in exp)


def score(offer, exp) -> dict:
    ok = {"produits": same_products(offer.produits, exp["produits"])}
    for f in FIELDS[1:]:
        ok[f] = same(getattr(offer, f), exp[f])
    return ok


def invented(offer, exp) -> int:
    """Champs renseignés alors que rien n'est attendu."""
    return sum(1 for f in FIELDS[1:] if getattr(offer, f) and not exp[f])


def tesseract_text(path: Path) -> str:
    import pytesseract
    from PIL import Image
    return pytesseract.image_to_string(Image.open(path), lang="fra+ara")


def main():
    use_tess = "--tesseract" in sys.argv
    rows = [json.loads(l) for l in (ROOT / "dataset_photos.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    res, tokens_in, tokens_out = [], 0, 0
    for r in rows:
        path, exp, shop = ROOT / r["file"], r["expected"], Shop(**r["shop"])
        t0 = time.time()
        try:
            text = vision.transcribe_image(path.read_bytes())
        except Exception as e:
            print(f"[{r['id']}] lecture échouée : {e}")
            text = ""
        t_read = time.time() - t0
        tokens_in += vision.LAST_USAGE.get("prompt_tokens", 0)
        tokens_out += vision.LAST_USAGE.get("completion_tokens", 0)

        t1 = time.time()
        raw = llm.extract_offer(shop, text) if text else llm.Offer()
        clean, alerts = g.clean_offer(raw, text)
        t_extract = time.time() - t1

        exp_nums = g._nums(" ".join(filter(None, [exp["prix_ou_remise"], exp["date_debut"], exp["date_fin"]])))
        entry = {
            "id": r["id"], "file": r["file"], "note": r["note"], "transcription": text,
            "prices_read": exp_nums <= g._nums(text),
            "fields_raw": score(raw, exp), "fields_clean": score(clean, exp),
            "invented_raw": invented(raw, exp), "invented_clean": invented(clean, exp),
            "alerts": alerts, "illegible": "[illisible]" in text,
            "t_read": round(t_read, 2), "t_extract": round(t_extract, 2),
        }
        if use_tess:
            try:
                entry["tesseract_prices_read"] = exp_nums <= g._nums(tesseract_text(path))
            except Exception as e:
                print("Tesseract indisponible :", e)
                use_tess = False
        res.append(entry)
        print(f"[{r['id']:>2}] {r['file']:<38} champs corrects : "
              f"{sum(entry['fields_clean'].values())}/5  lecture {t_read:.1f}s")

    n = len(res)
    pct = lambda x: f"{100 * x / n:.0f} %"
    fields_total = 5 * n
    ok_raw = sum(sum(e["fields_raw"].values()) for e in res)
    ok_clean = sum(sum(e["fields_clean"].values()) for e in res)
    price_in, price_out = os.getenv("VISION_PRICE_IN"), os.getenv("VISION_PRICE_OUT")
    cost = ("non renseigné (VISION_PRICE_IN / VISION_PRICE_OUT)" if not (price_in and price_out)
            else f"{(tokens_in * float(price_in) + tokens_out * float(price_out)) / 1e6 / n:.5f} $ par image")
    degraded = [e for e in res if "dégradée" in e["note"]]

    lines = [
        "| Mesure | Résultat |", "|---|---|",
        f"| Images évaluées | {n} |",
        f"| Prix et dates attendus lus dans la transcription | {pct(sum(e['prices_read'] for e in res))} |",
        f"| Champs corrects, extraction brute | {100 * ok_raw / fields_total:.0f} % |",
        f"| Champs corrects, après garde-fous | {100 * ok_clean / fields_total:.0f} % |",
        f"| Valeurs inventées, avant garde-fous | {sum(e['invented_raw'] for e in res)} |",
        f"| Valeurs inventées, après garde-fous | {sum(e['invented_clean'] for e in res)} |",
        f"| Images dégradées : prix lus | {sum(e['prices_read'] for e in degraded)}/{len(degraded)} |",
        f"| Temps de lecture moyen | {sum(e['t_read'] for e in res) / n:.1f} s |",
        f"| Temps d'extraction moyen | {sum(e['t_extract'] for e in res) / n:.1f} s |",
        f"| Jetons de vision par image (entrée / sortie) | {tokens_in // n} / {tokens_out // n} |",
        f"| Coût estimé de la lecture | {cost} |",
    ]
    if use_tess:
        lines.append(f"| Base de comparaison Tesseract : prix lus | "
                     f"{pct(sum(e.get('tesseract_prices_read', False) for e in res))} |")
    print("\n" + "\n".join(lines))
    (ROOT / "results_photos.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nDétail : eval/results_photos.json")


if __name__ == "__main__":
    main()