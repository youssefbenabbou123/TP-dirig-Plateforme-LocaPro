# Lancer les bases sur son poste avec Docker

Chaque étudiant fait tourner les bases sur son ordinateur. Préparez votre poste **avant la séance** : le téléchargement des images (environ 2 Go) ne doit pas se faire sur le réseau de la salle.

## Ce qu'il faut

- **Docker Desktop** (Windows, macOS) ou **Docker Engine** avec le greffon `docker compose` (Linux) ;
- **Python 3.10 ou plus**, puis, à la racine du dépôt : `pip install -r requirements.txt` ;
- de la mémoire libre : environ 2 Go pour les étapes 1, 2, 3, 5 et 6 ; **environ 3 Go de plus** pour Cassandra (étape 4) ; environ 3,5 Go pour l'étape 7.

Avant la séance, téléchargez les images une fois pour toutes, sans rien lancer : `./bases.sh preparer` (Windows : `.\bases.ps1 preparer`).

## Lancer les bases d'une étape

Ne lancez que ce dont l'étape a besoin :

| Étape | Bases lancées | Commande (Linux, macOS) | Commande (Windows) |
| --- | --- | --- | --- |
| 1 | PostgreSQL | `./bases.sh demarrer 1` | `.\bases.ps1 demarrer 1` |
| 2 | PostgreSQL, MongoDB | `./bases.sh demarrer 2` | `.\bases.ps1 demarrer 2` |
| 3 | PostgreSQL, MongoDB, Redis | `./bases.sh demarrer 3` | `.\bases.ps1 demarrer 3` |
| 4 | Cassandra (trois nœuds) | `./bases.sh demarrer 4` | `.\bases.ps1 demarrer 4` |
| 5 | PostgreSQL, Neo4j | `./bases.sh demarrer 5` | `.\bases.ps1 demarrer 5` |
| 6 | PostgreSQL (avec pgvector) | `./bases.sh demarrer 6` | `.\bases.ps1 demarrer 6` |
| 7 | PostgreSQL, Redis, Neo4j, Cassandra (un nœud) | `./bases.sh demarrer 7` | `.\bases.ps1 demarrer 7` |
| toutes | les six | `./bases.sh demarrer tout` | `.\bases.ps1 demarrer tout` |

La commande attend que les bases soient prêtes, charge les données partagées (environ 10 secondes), puis lance `python -m td.verifier N`, qui ne vérifie que les bases de l'étape N. Cassandra est plus lente : ses trois nœuds démarrent l'un après l'autre, comptez 3 à 5 minutes. À l'étape 7, un seul nœud suffit (1 à 2 minutes) ; si les nœuds 2 et 3 sont restés arrêtés depuis l'étape 4, c'est normal.

Sous Windows, si PowerShell refuse d'exécuter le script : `powershell -ExecutionPolicy Bypass -File .\bases.ps1 demarrer 1`.

## Voir ce qui tourne

```bash
./bases.sh etat           # Windows : .\bases.ps1 etat
```

Pour Cassandra, la commande affiche aussi l'état de chaque nœud (`UN` : en service, `DN` : arrêté).

## Arrêter les bases

```bash
./bases.sh arreter        # Windows : .\bases.ps1 arreter
```

Les bases s'arrêtent et libèrent la mémoire ; **les données sont gardées** pour la prochaine fois. Arrêtez-les à la fin de chaque séance de travail, en particulier Cassandra.

Pour **tout effacer** et repartir de zéro (les données, pas les images) :

```bash
./bases.sh supprimer      # Windows : .\bases.ps1 supprimer
```

## La panne de l'étape 4

Vous la provoquez vous-même, quand le notebook vous le demande :

```bash
./bases.sh panne          # arrête le nœud 3 ; relancez la cellule « panne » du notebook
./bases.sh reparer        # relance le nœud 3
```

## Sans les scripts

Les scripts ne font qu'appeler `docker compose` :

```bash
docker compose up -d --wait postgres mongo redis    # lancer des bases précises
python -m td.charger pg                             # charger les données (pg, neo4j ou tout)
docker compose stop                                 # arrêter, en gardant les données
docker compose down -v                              # arrêter et effacer les données
```

## Les adresses

Les valeurs par défaut de `td/connexions.py` correspondent à ce `docker-compose.yml` : rien à configurer.

| Base | Adresse | Identifiants |
| --- | --- | --- |
| PostgreSQL | `127.0.0.1:5432`, base `locapro` | `bda` / `bda` |
| MongoDB | `127.0.0.1:27017` | aucun |
| Redis | `127.0.0.1:6379` | aucun |
| Neo4j | `bolt://127.0.0.1:7687` (navigateur : http://127.0.0.1:7474) | `neo4j` / `locapro2027` |
| Cassandra | `127.0.0.1:9042` | aucun |

**Cassandra :** sous Windows et macOS, le pilote ne joint que le nœud 1, qui coordonne les lectures ; les lectures `ONE`, `QUORUM` et `ALL` se comportent comme attendu pendant la panne, et le nombre de nœuds en service affiché par le notebook vient du cluster lui-même : il est juste sur tous les systèmes.

## En cas de problème

| Symptôme | Cause probable | Solution |
| --- | --- | --- |
| PostgreSQL : `password authentication failed for user "bda"` | un autre PostgreSQL (installé sur le poste, ou un autre conteneur) répond déjà sur le port 5432 | arrêter cet autre PostgreSQL, ou changer le port : `"127.0.0.1:5433:5432"` dans `docker-compose.yml`, puis `export BDA_PG_DSN="host=127.0.0.1 port=5433 user=bda password=bda dbname=locapro"` (Windows : `$env:BDA_PG_DSN="..."`) avant de lancer Jupyter |
| `port is already allocated` | une autre base utilise déjà ce port (un PostgreSQL installé sur le poste, par exemple) | arrêter l'autre base, ou changer le port de gauche dans `docker-compose.yml` |
| Cassandra ne devient jamais prête | mémoire insuffisante | dans Docker Desktop, donner au moins 6 Go (Settings → Resources) ; arrêter les autres bases |
| `td.verifier` signale une base absente | elle n'est pas lancée pour cette étape | `./bases.sh demarrer N` pour l'étape N |
| Notebook : `ModuleNotFoundError`, ou `⚠ Le paquet Python pgvector manque dans ce noyau` | Jupyter utilise un autre Python que celui où vous avez fait `pip install` | lancer Jupyter depuis le même environnement : `python -m jupyter lab`, après `python -m pip install -r requirements.txt` |
| `extension "vector" is not available` | une autre image PostgreSQL tourne sur le port 5432 | arrêter cette autre base |
