"""Recherche : le jeu d'évaluation (requêtes et bonnes réponses), la recherche par mots fournie,
la fusion RRF et les mesures de qualité (P@10, R@10, MRR)."""
import json
from pathlib import Path

import numpy as np

from . import donnees

FOURNIS = Path(__file__).resolve().parent.parent / "fournis"

# (type, requête, règle qui définit les bonnes réponses)
_REQUETES = [
    ("mots-clés", "perceuse sans fil", lambda p: p["attributs"].get("type") == "perceuse" and p["attributs"].get("sans_fil")),
    ("mots-clés", "nettoyeur haute pression", lambda p: "haute-pression" in p["themes"]),
    ("mots-clés", "taille-haie", lambda p: p["attributs"].get("type") == "taille-haie"),
    ("mots-clés", "tente de réception", lambda p: p["attributs"].get("type") == "tente de réception"),
    ("mots-clés", "vélo électrique", lambda p: "velo" in p["themes"]),
    ("mots-clés", "bétonnière", lambda p: p["attributs"].get("type") == "bétonnière"),
    ("mots-clés", "échafaudage roulant", lambda p: p["attributs"].get("type") == "échafaudage roulant"),
    ("mots-clés", "monte-meubles", lambda p: p["attributs"].get("type") == "monte-meubles"),
    ("intention", "ponceuse pour la terrasse", lambda p: "terrasse" in p["themes"]),
    ("intention", "percer un mur en béton", lambda p: "percage-beton" in p["themes"]),
    ("intention", "sonoriser une soirée", lambda p: "sono" in p["themes"]),
    ("intention", "abattre un arbre", lambda p: "elagage" in p["themes"]),
    ("intention", "descendre les pistes cet hiver", lambda p: "neige" in p["themes"]),
    ("intention", "déplacer une armoire très lourde", lambda p: "charge-lourde" in p["themes"]),
    ("intention", "recevoir des invités dans le jardin", lambda p: "fete-exterieur" in p["themes"]),
    ("intention", "préparer la terre du potager", lambda p: "potager" in p["themes"]),
]
N_REFERENCES = 8


def jeu_evaluation(prods=None):
    """Rend la liste des requêtes : {"type", "requete", "pertinents": set d'identifiants}."""
    prods = prods or donnees.equipements()
    jeu = [{"type": t, "requete": q, "pertinents": {p["id"] for p in prods if regle(p)}} for t, q, regle in _REQUETES]
    pas = len(prods) // N_REFERENCES
    for k in range(N_REFERENCES):
        p = prods[k * pas + 7]
        jeu.append({"type": "référence", "requete": p["reference"], "pertinents": {p["id"]}})
    return jeu


# ---------------------------------------------------------------- recherche par mots (fournie)
def recherche_mots(conn, requete, k=10):
    """Recherche plein texte de PostgreSQL sur le nom et la description (fournie, toute prête).
    Une référence exacte (« KT-218 ») est reconnue en priorité."""
    lignes = conn.execute(
        """SELECT id FROM locapro.equipement
           WHERE reference = upper(%(q)s)
              OR doc @@ websearch_to_tsquery('french', %(q)s)
           ORDER BY (reference = upper(%(q)s)) DESC,
                    ts_rank_cd(doc, websearch_to_tsquery('french', %(q)s)) DESC, id
           LIMIT %(k)s""", {"q": requete, "k": k}).fetchall()
    return [l[0] for l in lignes]


# ---------------------------------------------------------------- vecteurs de sens (fournis)
def vecteurs_equipements():
    """Matrice (n_equipements × d) des vecteurs de sens, ligne i = équipement i+1, de longueur 1."""
    return np.load(FOURNIS / "vecteurs_equipements.npy")


def vecteur_requete(requete):
    """Vecteur de sens d'une requête du jeu d'évaluation (précalculé dans fournis/)."""
    d = json.loads((FOURNIS / "vecteurs_requetes.json").read_text(encoding="utf-8"))
    if requete not in d:
        raise KeyError(f"« {requete} » n'est pas dans le jeu d'évaluation : seules ses requêtes ont un vecteur précalculé.")
    return np.array(d[requete], dtype=np.float32)


def info_vecteurs():
    f = FOURNIS / "vecteurs_info.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


# ---------------------------------------------------------------- fusion et qualité
def rrf(*classements, k=60, n=10):
    """Reciprocal Rank Fusion : score = somme de 1 / (k + rang) sur les classements."""
    score = {}
    for cl in classements:
        for rang, pid in enumerate(cl, 1):
            score[pid] = score.get(pid, 0) + 1 / (k + rang)
    return [pid for pid, _ in sorted(score.items(), key=lambda x: (-x[1], x[0]))[:n]]


def qualite(resultats, pertinents, k=10):
    """P@k, R@k (part des bonnes réponses retrouvées, plafonnée à k) et rang réciproque."""
    top = resultats[:k]
    bons = [pid for pid in top if pid in pertinents]
    rr = next((1 / i for i, pid in enumerate(top, 1) if pid in pertinents), 0.0)
    return {"P@10": len(bons) / k, "R@10": len(bons) / min(k, len(pertinents)), "MRR": rr}


def evaluer(chercher, jeu=None):
    """Applique chercher(requete) -> liste d'identifiants à tout le jeu ; moyenne par type de requête."""
    jeu = jeu or jeu_evaluation()
    par_type = {}
    for q in jeu:
        par_type.setdefault(q["type"], []).append(qualite(chercher(q["requete"]), q["pertinents"]))
    return {t: {m: round(sum(x[m] for x in l) / len(l), 2) for m in ("P@10", "R@10", "MRR")}
            for t, l in par_type.items()}
