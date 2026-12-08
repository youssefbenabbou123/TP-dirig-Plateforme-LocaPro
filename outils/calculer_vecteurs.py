"""Calcule une fois les vecteurs de sens fournis aux étudiants (enseignant, avant la séance).

    python outils/calculer_vecteurs.py            # modèle de phrases (à faire sur une machine qui y a accès)
    python outils/calculer_vecteurs.py --repli    # sans modèle : TF-IDF compressé, NE CAPTE PAS LE SENS (tests seulement)

Écrit fournis/vecteurs_equipements.npy (une ligne par équipement, de longueur 1), fournis/vecteurs_requetes.json
(les requêtes du jeu d'évaluation) et fournis/vecteurs_info.json.
"""
import json
import sys
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
from td import donnees, recherche  # noqa: E402

MODELE = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"   # 384 dimensions, multilingue


def main(repli):
    prods = donnees.equipements()
    textes = [f"{p['nom']}. {p['description']}" for p in prods]
    requetes = [q["requete"] for q in recherche.jeu_evaluation(prods)]
    if repli:
        from sklearn.decomposition import TruncatedSVD
        from sklearn.feature_extraction.text import TfidfVectorizer
        tf = TfidfVectorizer().fit(textes)
        svd = TruncatedSVD(n_components=384, random_state=0).fit(tf.transform(textes))
        P, Q = svd.transform(tf.transform(textes)), svd.transform(tf.transform(requetes))
        info = {"modele": "repli TF-IDF + SVD (ne capte pas le sens : pour tester le code seulement)", "dimensions": 384}
    else:
        from sentence_transformers import SentenceTransformer
        m = SentenceTransformer(MODELE)
        P = m.encode(textes, batch_size=128, show_progress_bar=True)
        Q = m.encode(requetes)
        info = {"modele": MODELE, "dimensions": int(P.shape[1])}
    P = (P / np.linalg.norm(P, axis=1, keepdims=True)).astype(np.float32)
    Q = (Q / np.linalg.norm(Q, axis=1, keepdims=True)).astype(np.float32)
    f = RACINE / "fournis"
    f.mkdir(exist_ok=True)
    np.save(f / "vecteurs_equipements.npy", P)
    (f / "vecteurs_requetes.json").write_text(json.dumps({q: v.round(6).tolist() for q, v in zip(requetes, Q)}), encoding="utf-8")
    (f / "vecteurs_info.json").write_text(json.dumps({**info, "equipements": len(prods)}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✔ {P.shape[0]} vecteurs de {P.shape[1]} dimensions · {info['modele']}")


if __name__ == "__main__":
    main("--repli" in sys.argv)
