"""Provoquer les situations à mesurer : clients simultanés, flux d'événements, état d'un cluster."""
import threading
import time
from concurrent.futures import ThreadPoolExecutor


def clients_simultanes(louer, n_clients=50, preparer=None):
    """Lance n clients en même temps ; chacun appelle louer() (ou louer(ctx) avec ctx = preparer()).

    louer rend True si la location est confirmée, False si elle est refusée. Rend le nombre de locations confirmées.
    Les clients partent ensemble (barrière) pour maximiser les accès simultanés.
    """
    barriere = threading.Barrier(n_clients)

    def un():
        ctx = preparer() if preparer else None
        barriere.wait()
        try:
            return bool(louer(ctx) if preparer else louer())
        except Exception:
            return False

    with ThreadPoolExecutor(n_clients) as ex:
        res = [f.result() for f in [ex.submit(un) for _ in range(n_clients)]]
    return {"clients": n_clients, "locations_confirmees": sum(res), "refus": n_clients - sum(res)}


def ecrire_flux(ecrire, evenements, concurrence=32):
    """Écrit un flux d'événements avec `concurrence` écrivains ; rend le nombre d'événements et le débit."""
    evenements = list(evenements)
    t = time.perf_counter()
    morceaux = [evenements[i::concurrence] for i in range(concurrence)]
    with ThreadPoolExecutor(concurrence) as ex:
        for f in [ex.submit(lambda m: [ecrire(*e) for e in m], m) for m in morceaux]:
            f.result()
    duree = time.perf_counter() - t
    return {"evenements": len(evenements), "duree_s": round(duree, 2), "debit_par_s": round(len(evenements) / duree)}


def ecrire_flux_cassandra(session, requete_preparee, evenements, concurrence=64):
    """Version Cassandra de ecrire_flux, avec les écritures asynchrones du pilote."""
    from cassandra.concurrent import execute_concurrent_with_args
    evenements = list(evenements)
    t = time.perf_counter()
    execute_concurrent_with_args(session, requete_preparee, evenements, concurrency=concurrence)
    duree = time.perf_counter() - t
    return {"evenements": len(evenements), "duree_s": round(duree, 2), "debit_par_s": round(len(evenements) / duree)}


def _adresse(hote):
    """L'adresse du nœud dans le cluster (et non 127.0.0.1, l'adresse publiée du nœud 1 sur le poste)."""
    return str(hote.broadcast_rpc_address or hote.address)


def etat_cluster(session):
    """Les nœuds Cassandra et leur état, vus par le cluster lui-même (table system_views.gossip_info).

    Sur un poste Windows ou macOS, le pilote ne joint que le nœud 1 : il croirait les autres arrêtés.
    Le cluster, lui, sait quels nœuds tournent : un nœud est en service si son statut est NORMAL et que
    son battement de cœur avance (un nœud arrêté passe à « shutdown » ou ne bat plus)."""
    import time
    q = "SELECT address, heartbeat, status_with_port FROM system_views.gossip_info"
    try:
        avant = {str(r.address): r.heartbeat for r in session.execute(q)}
        time.sleep(1.2)
        apres = list(session.execute(q))
    except Exception:                    # Cassandra sans cette table : la vue du pilote
        hotes = sorted(session.cluster.metadata.all_hosts(), key=_adresse)
        return [{"noeud": _adresse(h), "en_service": bool(h.is_up)} for h in hotes]
    return [{"noeud": str(r.address),
             "en_service": (r.status_with_port or "").startswith("NORMAL") and r.heartbeat > avant.get(str(r.address), -1)}
            for r in sorted(apres, key=lambda r: str(r.address))]


def noeuds_de(session, keyspace, table, cle):
    """Les nœuds qui gardent la partition `cle` (une copie par nœud)."""
    k = session.cluster.metadata.keyspaces[keyspace].tables[table]
    col = k.partition_key[0].name
    prep = session.prepare(f"SELECT token({col}) FROM {table} WHERE {col} = ? LIMIT 1")
    ligne = session.execute(prep, [cle]).one()
    copies = session.cluster.metadata.get_replicas(keyspace, prep.bind([cle]).routing_key)
    return {"cle": cle, "jeton": ligne[0] if ligne else None, "copies_sur": sorted(_adresse(h) for h in copies)}


def memoire_redis(r, cle):
    """Octets occupés par une clé Redis (MEMORY USAGE)."""
    return r.memory_usage(cle, samples=0) or 0
