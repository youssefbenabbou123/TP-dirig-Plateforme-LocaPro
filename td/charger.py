"""Chargement des données partagées, une fois pour toute la classe (enseignant) :

    python -m td.charger pg       # schéma « locapro » de PostgreSQL, en lecture pour tous
    python -m td.charger neo4j    # graphe des locations (étiquettes LP_...)
    python -m td.charger tout

Les étudiants n'ont rien à charger : chaque étape copie ce dont elle a besoin dans leur propre espace.
"""
import json
import sys
import time

from . import connexions as cx
from . import donnees as dn

DDL = """
DROP SCHEMA IF EXISTS locapro CASCADE;
CREATE SCHEMA locapro;
CREATE TABLE locapro.agence (id int PRIMARY KEY, nom text NOT NULL, ville text NOT NULL);
CREATE TABLE locapro.client  (id int PRIMARY KEY, ville text NOT NULL, pays text NOT NULL);
CREATE TABLE locapro.equipement (
  id int PRIMARY KEY, reference text UNIQUE NOT NULL, nom text NOT NULL, categorie text NOT NULL,
  marque text NOT NULL, tarif_jour numeric(10,2) NOT NULL, note numeric(2,1), parc int NOT NULL,
  agence_id int REFERENCES locapro.agence, description text NOT NULL,
  attributs jsonb NOT NULL, themes text[] NOT NULL,
  doc tsvector GENERATED ALWAYS AS (setweight(to_tsvector('french', nom), 'A') ||
                                    setweight(to_tsvector('french', description), 'B')) STORED);
CREATE TABLE locapro.reservation (id int PRIMARY KEY, client_id int REFERENCES locapro.client, cree_le timestamp NOT NULL);
CREATE TABLE locapro.ligne (reservation_id int REFERENCES locapro.reservation, equipement_id int REFERENCES locapro.equipement,
  quantite int NOT NULL, tarif_jour numeric(10,2) NOT NULL, PRIMARY KEY (reservation_id, equipement_id));
CREATE TABLE locapro.avis (id int PRIMARY KEY, equipement_id int REFERENCES locapro.equipement,
  client_id int REFERENCES locapro.client, note int NOT NULL, texte text, cree_le timestamp NOT NULL);
"""
INDEX = """
CREATE INDEX ON locapro.equipement USING gin (doc);
CREATE INDEX ON locapro.ligne (equipement_id);
CREATE INDEX ON locapro.reservation (client_id);
CREATE INDEX ON locapro.avis (equipement_id, cree_le DESC);
CREATE VIEW locapro.location_client AS
  SELECT c.client_id, l.equipement_id, sum(l.quantite) AS quantite
  FROM locapro.ligne l JOIN locapro.reservation c ON c.id = l.reservation_id GROUP BY 1, 2;
GRANT USAGE ON SCHEMA locapro TO PUBLIC;
GRANT SELECT ON ALL TABLES IN SCHEMA locapro TO PUBLIC;
ANALYZE;
"""


def _copier(conn, table, colonnes, lignes):
    with conn.cursor().copy(f"COPY locapro.{table} ({', '.join(colonnes)}) FROM STDIN") as cp:
        for l in lignes:
            cp.write_row([l[c] if not isinstance(l[c], (dict, list)) or c == "themes" else json.dumps(l[c], ensure_ascii=False)
                          for c in colonnes])


def generer():
    t = time.perf_counter()
    prods = dn.equipements()
    clis = dn.clients()
    vends = dn.agences()
    cmds, lignes = dn.reservations(prods, clis)
    avs = dn.avis(prods, clis)
    print(f"  données générées en {time.perf_counter() - t:.1f} s")
    return prods, clis, vends, cmds, lignes, avs


def charger_pg(donnees=None):
    prods, clis, vends, cmds, lignes, avs = donnees or generer()
    import psycopg
    with psycopg.connect(cx.PG_DSN, autocommit=True) as c:
        try:
            c.execute("CREATE EXTENSION IF NOT EXISTS vector")      # pgvector, pour l'étape 6
        except Exception as e:
            print("  pgvector indisponible :", str(e).splitlines()[0])
        c.execute(DDL)
        _copier(c, "agence", ["id", "nom", "ville"], vends)
        _copier(c, "client", ["id", "ville", "pays"], clis)
        _copier(c, "equipement", ["id", "reference", "nom", "categorie", "marque", "tarif_jour", "note", "parc", "agence_id",
                               "description", "attributs", "themes"], prods)
        _copier(c, "reservation", ["id", "client_id", "cree_le"], cmds)
        _copier(c, "ligne", ["reservation_id", "equipement_id", "quantite", "tarif_jour"], lignes)
        _copier(c, "avis", ["id", "equipement_id", "client_id", "note", "texte", "cree_le"], avs)
        c.execute(INDEX)
    print(f"✔ PostgreSQL : {len(prods)} équipements, {len(clis)} clients, {len(cmds)} réservations, {len(lignes)} lignes, {len(avs)} avis")


def charger_neo4j(donnees=None):
    prods, clis, _, cmds, lignes, _ = donnees or generer()
    client_de = {c["id"]: c["client_id"] for c in cmds}
    locations = {}
    for l in lignes:
        k = (client_de[l["reservation_id"]], l["equipement_id"])
        locations[k] = locations.get(k, 0) + l["quantite"]
    d = cx.neo4j()

    def lots(seq, n=5000):
        seq = list(seq)
        for i in range(0, len(seq), n):
            yield seq[i:i + n]

    with d.session() as s:
        s.run("MATCH (n) WHERE n:LP_Client OR n:LP_Equipement DETACH DELETE n")
        s.run("CREATE CONSTRAINT lp_client IF NOT EXISTS FOR (c:LP_Client) REQUIRE c.id IS UNIQUE")
        s.run("CREATE CONSTRAINT lp_equipement IF NOT EXISTS FOR (p:LP_Equipement) REQUIRE p.id IS UNIQUE")
        for lot in lots({"id": c["id"], "ville": c["ville"]} for c in clis):
            s.run("UNWIND $l AS x CREATE (:LP_Client {id: x.id, ville: x.ville})", l=lot)
        for lot in lots({"id": p["id"], "nom": p["nom"], "categorie": p["categorie"], "reference": p["reference"]} for p in prods):
            s.run("UNWIND $l AS x CREATE (:LP_Equipement {id: x.id, nom: x.nom, categorie: x.categorie, reference: x.reference})", l=lot)
        for lot in lots({"c": c, "p": p, "q": q} for (c, p), q in locations.items()):
            s.run("UNWIND $l AS x MATCH (c:LP_Client {id: x.c}), (p:LP_Equipement {id: x.p}) "
                  "CREATE (c)-[:A_LOUE {quantite: x.q}]->(p)", l=lot)
    print(f"✔ Neo4j : {len(clis)} clients, {len(prods)} équipements, {len(locations)} relations A_LOUE")


def main(args):
    quoi = args[0] if args else "tout"
    data = generer()
    if quoi in ("pg", "tout"):
        charger_pg(data)
    if quoi in ("neo4j", "tout"):
        charger_neo4j(data)


if __name__ == "__main__":
    main(sys.argv[1:])
