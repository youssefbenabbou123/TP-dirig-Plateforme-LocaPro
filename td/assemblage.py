"""Étape 7 · assembler : ce qui est fourni pour le parcours de location sur quatre bases.

    preparer_assemblage()     tables neuves dans votre schéma et votre keyspace, clés Redis et relations du graphe effacées
    remplir_panier(c, art)    le panier Redis du client c (et les fiches qu'il a consultées, gardées en cache)
    panne("neo4j")            le graphe ne répond plus tant que dure le bloc « with »
    controler()               compte ce sur quoi les quatre bases ne sont pas d'accord
"""
import json
from collections import defaultdict
from contextlib import contextmanager

from . import connexions as cx
from .mesure import Mesure

DDL_PG = """
DROP TABLE IF EXISTS a_propager, ligne7, reservation7, parc7 CASCADE;
CREATE TABLE parc7 (equipement_id int PRIMARY KEY, quantite int NOT NULL);
CREATE TABLE reservation7 (id serial PRIMARY KEY, client_id int NOT NULL, cree_le timestamptz NOT NULL DEFAULT now());
CREATE TABLE ligne7 (
    reservation_id int REFERENCES reservation7,
    equipement_id  int REFERENCES parc7,
    quantite    int NOT NULL,
    PRIMARY KEY (reservation_id, equipement_id)
);
CREATE TABLE a_propager (                      -- la boîte d'envoi : un événement par réservation, à propager
    id          bigserial PRIMARY KEY,
    reservation_id int NOT NULL REFERENCES reservation7,
    client_id   int NOT NULL,
    articles    jsonb NOT NULL,                -- [[equipement_id, quantite], ...]
    fait        boolean NOT NULL DEFAULT false,
    cree_le     timestamptz NOT NULL DEFAULT now()
);
INSERT INTO parc7 SELECT id, 1000 FROM locapro.equipement;
"""

DDL_CASSANDRA = """
CREATE TABLE locations_par_client (
    client_id   int,
    reservation_id int,
    equipement_id  int,
    quantite    int,
    loue_le   timestamp,
    PRIMARY KEY ((client_id), reservation_id, equipement_id)
)"""


def preparer_assemblage():
    """Repart d'un état propre : parc7 (1 000 unités par équipement), reservation7, ligne7 et a_propager dans PostgreSQL ;
    la table locations_par_client dans Cassandra ; paniers, fiches en cache et classement des locations effacés dans Redis ;
    les relations A_LOUE écrites par cette étape (source = votre login) effacées dans le graphe."""
    c, r, s = cx.pg(), cx.redis(), cx.cassandra()
    c.execute(DDL_PG)
    s.execute("DROP TABLE IF EXISTS locations_par_client")
    s.execute(DDL_CASSANDRA)
    for motif in ("panier:*", "fiche:*", "locations", "locations:*"):
        for k in r.scan_iter(cx.PREFIXE + motif):
            r.delete(k)
    cx.cypher("MATCH ()-[a:A_LOUE {source: $login}]->() DELETE a", login=cx.LOGIN)
    print(f"✔ état propre · PostgreSQL : parc7, reservation7, ligne7, a_propager · Cassandra : locations_par_client · "
          f"Redis : {cx.PREFIXE}... vidé · graphe : relations de {cx.LOGIN} effacées")


def remplir_panier(client_id, articles):
    """Met articles (liste de (equipement_id, quantite)) dans le panier Redis du client, et garde en cache la fiche de
    chaque équipement, comme si le client venait de la consulter (une copie qui deviendra périmée après la location)."""
    r = cx.redis()
    cle = f"{cx.PREFIXE}panier:{client_id}"
    r.delete(cle)
    for pid, q in articles:
        r.hset(cle, pid, q)
        r.set(f"{cx.PREFIXE}fiche:{pid}", json.dumps({"id": pid, "consultee_par": client_id}), ex=600)
    r.expire(cle, 30 * 60)


class _GrapheEnPanne:
    """Remplace le pilote Neo4j : toute session échoue, comme si le serveur ne répondait plus."""

    def _erreur(self, *args, **kwargs):
        from neo4j.exceptions import ServiceUnavailable
        raise ServiceUnavailable("Neo4j ne répond pas (panne simulée)")

    session = verify_connectivity = execute_query = _erreur

    def close(self):
        pass


@contextmanager
def panne(base="neo4j"):
    """Dans le bloc « with panne("neo4j"): », toute requête au graphe échoue (cypher() comme neo4j().session())."""
    if base != "neo4j":
        raise ValueError("seule la panne du graphe est simulée : panne(\"neo4j\")")
    avant = cx._cache.get("neo4j")
    cx._cache["neo4j"] = _GrapheEnPanne()
    try:
        yield
    finally:
        if avant is None:
            cx._cache.pop("neo4j", None)
        else:
            cx._cache["neo4j"] = avant


def controler():
    """Compare les quatre bases à PostgreSQL, qui fait foi, et compte les désaccords :

    absentes_cassandra  réservations validées dont une ligne manque dans locations_par_client ;
    absentes_graphe     réservations validées dont une relation A_LOUE manque dans le graphe ;
    en_double_graphe    relations écrites plusieurs fois pour la même réservation et le même équipement ;
    locations_fausses      équipements dont le score du classement Redis diffère des quantités louées ;
    fiches_perimees     équipements loués dont la fiche d'avant la location est encore en cache ;
    paniers_restants    clients dont la réservation est validée mais dont le panier existe encore.
    """
    c, r, s = cx.pg(), cx.redis(), cx.cassandra()
    cmds = c.execute("SELECT id, client_id FROM reservation7").fetchall()
    lignes = c.execute("SELECT reservation_id, equipement_id, quantite FROM ligne7").fetchall()

    vues = set()
    lire = s.prepare("SELECT reservation_id, equipement_id FROM locations_par_client WHERE client_id = ?")
    for client in {cl for _, cl in cmds}:
        vues.update((x.reservation_id, x.equipement_id) for x in s.execute(lire, [client]))

    rel = defaultdict(int)
    for x in cx.cypher("MATCH (:LP_Client)-[a:A_LOUE {source: $login}]->(p:LP_Equipement) "
                       "RETURN a.reservation AS reservation, p.id AS equipement", login=cx.LOGIN):
        rel[(x["reservation"], x["equipement"])] += 1

    loues = defaultdict(int)
    for _, pid, q in lignes:
        loues[pid] += q
    scores = {int(m): sc for m, sc in r.zrange(f"{cx.PREFIXE}locations", 0, -1, withscores=True)}

    bilan = Mesure(
        reservations=len(cmds),
        absentes_cassandra=len({cid for cid, pid, _ in lignes if (cid, pid) not in vues}),
        absentes_graphe=len({cid for cid, pid, _ in lignes if rel.get((cid, pid), 0) == 0}),
        en_double_graphe=sum(1 for n in rel.values() if n > 1),
        locations_fausses=sum(1 for pid in set(loues) | set(scores) if abs(scores.get(pid, 0) - loues.get(pid, 0)) > 1e-9),
        fiches_perimees=sum(1 for pid in loues if r.exists(f"{cx.PREFIXE}fiche:{pid}")),
        paniers_restants=sum(1 for _, cl in cmds if r.exists(f"{cx.PREFIXE}panier:{cl}")),
    )
    bilan["incoherences"] = sum(v for k, v in bilan.items() if k != "reservations")
    return bilan
