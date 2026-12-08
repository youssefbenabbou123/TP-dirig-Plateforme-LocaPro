"""Garder ses mesures dans results/mesures.json : elles sont poussées avec le dépôt et reprises dans le rapport."""
import json
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOSSIER = RACINE / "results"
FICHIER = DOSSIER / "mesures.json"


def _lire(f):
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def noter(etape, nom, valeur):
    """Enregistre une mesure : noter(3, "fiche depuis le cache (ms)", m["mediane_ms"])."""
    DOSSIER.mkdir(exist_ok=True)
    d = _lire(FICHIER)
    d.setdefault(f"etape {etape}", {})[nom] = valeur
    FICHIER.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✔ noté · étape {etape} · {nom} : {valeur}")


def mesures(etape=None):
    """Rend les mesures notées (toutes, ou celles d'une étape)."""
    d = _lire(FICHIER)
    return d if etape is None else d.get(f"etape {etape}", {})


def journaliser(fichier, entree):
    DOSSIER.mkdir(exist_ok=True)
    f = DOSSIER / fichier
    d = _lire(f) or []
    d.append({**entree, "horodatage": time.strftime("%Y-%m-%d %H:%M:%S")})
    f.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
