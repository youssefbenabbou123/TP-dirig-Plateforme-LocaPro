"""Connexions aux six bases.

Chaque étudiant travaille dans son propre espace :
  PostgreSQL : le schéma <login> (les données partagées sont dans le schéma « locapro », en lecture) ;
  MongoDB    : la base lp_<login> ;
  Redis      : les clés <login>:... ;
  Cassandra  : le keyspace <login> ;
  Neo4j      : le graphe partagé (étiquettes LP_...), en lecture ; l'étape 7 y ajoute des relations marquées source = <login>.

Les adresses viennent, dans l'ordre : du module bda_conn du serveur s'il existe, des variables
d'environnement BDA_*, puis des valeurs locales du docker compose du dépôt.
"""
import getpass
import os
import re

try:                                    # serveur du module
    import bda_conn as _bda
except ImportError:
    _bda = None


def _depuis_bda(nom):
    f = getattr(_bda, nom, None) if _bda else None
    try:
        return f() if callable(f) else None
    except Exception:
        return None


def _login():
    brut = os.environ.get("BDA_LOGIN") or getpass.getuser()
    login = re.sub(r"[^a-z0-9_]", "_", brut.lower())
    return login if login[0].isalpha() else "e_" + login


LOGIN = _login()
PREFIXE = f"{LOGIN}:"                   # préfixe des clés Redis

PG_DSN = _depuis_bda("pg_dsn") or os.environ.get(
    "BDA_PG_DSN", "host=127.0.0.1 port=5432 user=bda password=bda dbname=locapro")
MONGO_URI = _depuis_bda("mongo_uri") or os.environ.get("BDA_MONGO_URI", "mongodb://127.0.0.1:27017")
REDIS_URL = _depuis_bda("redis_url") or os.environ.get("BDA_REDIS_URL", "redis://127.0.0.1:6379/0")
CASSANDRA_HOTES = (os.environ.get("BDA_CASSANDRA_HOTES", "127.0.0.1")).split(",")
CASSANDRA_PORT = int(os.environ.get("BDA_CASSANDRA_PORT", "9042"))
NEO4J_URI = _depuis_bda("neo4j_uri") or os.environ.get("BDA_NEO4J_URI", "bolt://127.0.0.1:7687")
NEO4J_AUTH = (os.environ.get("BDA_NEO4J_USER", "neo4j"), os.environ.get("BDA_NEO4J_PASSWORD", "locapro2027"))

_cache = {}


def pg():
    """Connexion PostgreSQL, en mode autocommit, avec le schéma de l'étudiant en tête du chemin."""
    if "pg" not in _cache or _cache["pg"].closed:
        import psycopg
        c = psycopg.connect(PG_DSN, autocommit=True)
        c.execute(f'CREATE SCHEMA IF NOT EXISTS "{LOGIN}"')
        c.execute(f'SET search_path = "{LOGIN}", locapro, public')
        try:
            from pgvector.psycopg import register_vector
        except ImportError:
            import sys
            print(f"⚠ Le paquet Python pgvector manque dans ce noyau ({sys.executable}) : l'étape 6 ne marchera pas. "
                  "Installez les paquets dans l'environnement du noyau : pip install -r requirements.txt")
        else:
            try:
                register_vector(c)
            except Exception:
                pass                    # extension vector absente de la base : seule l'étape 6 en a besoin
        _cache["pg"] = c
    return _cache["pg"]


def nouvelle_pg():
    """Une connexion PostgreSQL de plus (une par client, pour les mesures concurrentes)."""
    import psycopg
    c = psycopg.connect(PG_DSN, autocommit=True)
    c.execute(f'SET search_path = "{LOGIN}", locapro, public')
    return c


def mongo():
    """La base MongoDB de l'étudiant."""
    if "mongo" not in _cache:
        if MONGO_URI == "mongomock://":           # tests sans serveur (mongomock) : pas pour la séance
            import mongomock
            client = mongomock.MongoClient()
        else:
            import pymongo
            client = pymongo.MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000, maxPoolSize=100)
        _cache["mongo"] = client[f"lp_{LOGIN}"]
    return _cache["mongo"]


def nouvelle_mongo():
    """Une base MongoDB sur une connexion neuve (une par processus, pour les mesures de charge)."""
    if MONGO_URI == "mongomock://":
        return mongo()
    import pymongo
    return pymongo.MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)[f"lp_{LOGIN}"]


def redis():
    """Client Redis ; toutes les clés de l'étudiant commencent par PREFIXE."""
    if "redis" not in _cache:
        import redis as _r
        _cache["redis"] = _r.Redis.from_url(REDIS_URL, decode_responses=True)
    return _cache["redis"]


def cassandra():
    """Session Cassandra dans le keyspace de l'étudiant (facteur de copie 3, ou moins s'il y a moins de nœuds)."""
    if "cassandra" not in _cache:
        import threading
        from cassandra.cluster import Cluster
        import time
        cluster = Cluster(CASSANDRA_HOTES, port=CASSANDRA_PORT, connect_timeout=15)
        s = cluster.connect()
        s.default_timeout = 30          # un nœud qui vient de démarrer répond lentement à ses premières requêtes
        # fermer le pilote avant que Python n'arrête ses fils d'exécution (sinon : erreur affichée à la sortie)
        getattr(threading, "_register_atexit", __import__("atexit").register)(cluster.shutdown)
        rf = min(3, max(1, len(cluster.metadata.all_hosts())))
        for essai in range(3):
            try:
                s.execute(f"CREATE KEYSPACE IF NOT EXISTS {LOGIN} WITH replication = "
                          f"{{'class': 'SimpleStrategy', 'replication_factor': {rf}}}")
                break
            except Exception:
                if essai == 2:
                    raise
                time.sleep(5)
        s.set_keyspace(LOGIN)
        _cache["cassandra"] = s
    return _cache["cassandra"]


def neo4j():
    """Pilote Neo4j (le graphe des locations est partagé, en lecture)."""
    if "neo4j" not in _cache:
        from neo4j import GraphDatabase
        _cache["neo4j"] = GraphDatabase.driver(NEO4J_URI, auth=NEO4J_AUTH)
    return _cache["neo4j"]


def cypher(requete, **params):
    """Exécute une requête Cypher et rend la liste des lignes (dictionnaires)."""
    with neo4j().session() as s:
        return [dict(r) for r in s.run(requete, **params)]
