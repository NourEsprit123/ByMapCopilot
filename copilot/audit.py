"""Journal d'audit : trace de ce qui a été généré et de ce qui a été validé."""
import datetime
import json
from pathlib import Path

LOG_FILE = Path(__file__).parent.parent / "data" / "audit.jsonl"


def log(entry: dict) -> None:
    """Ajoute un événement horodaté au journal (une ligne JSON)."""
    entry = {"timestamp": datetime.datetime.now().isoformat(timespec="seconds"), **entry}
    LOG_FILE.parent.mkdir(exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def read_all() -> list[dict]:
    """Relit tous les événements du journal."""
    if not LOG_FILE.exists():
        return []
    lines = LOG_FILE.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]