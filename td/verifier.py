"""python -m td.verifier [N] : vérifie que les bases de l'étape N (1 à 7) répondent et que les données sont chargées.

Sans N (ou avec « tout ») : les six bases et les vecteurs fournis."""
import sys

from . import connexions as cx


def _essai(nom, f):
    try:
        info = f()
        print(f"✔ {nom:11} {info or ''}")
        return True
    except Exception as e:
        print(f"✘ {nom:11} {type(e).__name__} : {str(e).splitlines()[0][:110] if str(e) else ''}")
        return False


def _pg():
    c = cx.pg()
    n = c.execute("SELECT count(*) FROM locapro.equipement").fetchone()[0]
    v = c.execute("SELECT count(*) FROM pg_extension WHERE extname = 'vector'").fetchone()[0]
    return f"{n} équipements · pgvector {'présent' if v else 'ABSENT'} · schéma {cx.LOGIN}"


def _mongo():
    db = cx.mongo()
    db.client.admin.command("ping")
    return f"base {db.name}"


def _redis():
    r = cx.redis()
    r.ping()
    return f"préfixe {cx.PREFIXE}"


def _cassandra():
    from .situations import etat_cluster
    s = cx.cassandra()
    noeuds = etat_cluster(s)
    return f"{sum(n['en_service'] for n in noeuds)}/{len(noeuds)} nœuds en service · keyspace {cx.LOGIN}"


def _neo4j():
    n = cx.cypher("MATCH (p:LP_Equipement) RETURN count(p) AS n")[0]["n"]
    return f"{n} équipements dans le graphe"


def _fournis():
    from .recherche import info_vecteurs, vecteurs_equipements
    v = vecteurs_equipements()
    return f"vecteurs {v.shape[0]} × {v.shape[1]} · {info_vecteurs().get('modele', '?')}"


ESSAIS = {"PostgreSQL": _pg, "MongoDB": _mongo, "Redis": _redis, "Cassandra": _cassandra, "Neo4j": _neo4j,
          "Vecteurs": _fournis}
PAR_ETAPE = {"1": ["PostgreSQL"], "2": ["PostgreSQL", "MongoDB"], "3": ["PostgreSQL", "MongoDB", "Redis"],
             "4": ["Cassandra"], "5": ["PostgreSQL", "Neo4j"], "6": ["PostgreSQL", "Vecteurs"],
             "7": ["PostgreSQL", "Redis", "Cassandra", "Neo4j"], "tout": list(ESSAIS)}


def main(etape="tout"):
    if etape not in PAR_ETAPE:
        print(f"Étape inconnue : {etape} (1 à 7, ou tout)")
        return 2
    print(f"Étudiant : {cx.LOGIN}" + ("" if etape == "tout" else f" · bases de l'étape {etape}"))
    ok = [_essai(n, ESSAIS[n]) for n in PAR_ETAPE[etape]]
    if all(ok):
        print("Tout est prêt.")
    else:
        lancer = "tout" if etape == "tout" else etape
        print(f"Une base ne répond pas : lancez-la avec ./bases.sh demarrer {lancer} (Windows : .\\bases.ps1 demarrer {lancer}),"
              " puis voyez « En cas de problème » dans DOCKER.md.")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "tout"))
