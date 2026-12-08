# Projet TP dirigé LocaPro · dépôt de départ

Six bases, six étapes : PostgreSQL, MongoDB, Redis, Cassandra, Neo4j, pgvector. Pour chacune, vous **construisez** ce qui porte la notion du cours, vous **poussez** la base jusqu'à sa limite, vous **mesurez**, et cette limite justifie le passage à la suivante. Une septième étape fait travailler quatre de ces bases sur une même location, et le rend fiable face à une panne.

## Démarrer

Les bases tournent sur votre ordinateur, dans Docker. Tout est expliqué dans `DOCKER.md`.

**Avant la séance (une fois) :** Docker Desktop avec au moins 6 Go de mémoire (Settings → Resources), puis à la racine du dépôt :

```bash
python -m pip install -r requirements.txt
./bases.sh preparer            # Windows : .\bases.ps1 preparer — télécharge les images (≈ 2 Go)
```

**Votre dépôt Git (une fois, avant la séance) :** c'est lui que vous rendez. Créez un dépôt **privé** vide sur GitHub ou GitLab, donnez-y accès à l'enseignant, puis à la racine de ce dossier :

```bash
git init && git add -A && git commit -m "départ"
git remote add origin <adresse de votre dépôt>
git push -u origin HEAD
```

**Pour chaque étape N :** lancez ses bases, puis ouvrez son notebook. La commande charge les données et vérifie que tout répond (« Tout est prêt. ») :

```bash
./bases.sh demarrer N          # Windows : .\bases.ps1 demarrer N
python -m jupyter lab          # depuis le même Python que le pip install
```

À la fin : `./bases.sh arreter` (les données sont gardées).

Ouvrez les notebooks de `etapes/`, dans l'ordre :

| Notebook | Base | Besoin de LocaPro |
| --- | --- | --- |
| `etape1_postgresql.ipynb` | PostgreSQL | réservations et parc |
| `etape2_mongodb.ipynb` | MongoDB | catalogue des équipements |
| `etape3_redis.ipynb` | Redis | panier, cache, équipements les plus loués |
| `etape4_cassandra.ipynb` | Cassandra | historique de navigation |
| `etape5_neo4j.ipynb` | Neo4j | recommandations |
| `etape6_vectoriel.ipynb` | pgvector | recherche par le sens |
| `etape7_assemblage.ipynb` | PostgreSQL, Redis, Cassandra, Neo4j | une location sur quatre bases, fiable face à une panne |

Chaque étape repart d'un état fourni : un retard sur une étape ne bloque pas la suivante.

## Ce qui est fourni, ce que vous écrivez

Tout ce qui sert à **faire la mesure** est dans `td/` : connexions, `mesurer(...)` et `charge(...)` (médiane et 95ᵉ centile), clients simultanés, flux d'événements, jeu d'évaluation des recherches, recherche par mots, vecteurs de sens précalculés (`fournis/`). Vous n'écrivez que les cellules marquées **À compléter** : chaque `____` est un trou, souvent une table, une fonction ou une requête entière, décrite par sa docstring ou par le texte qui la précède.

Les cellules **Vérification** disent si votre code fonctionne, pas quel chiffre trouver. Certaines versions fournies échouent volontairement : c'est la limite à constater.

## Si vous êtes bloqué

1. `indice("4.1")` : une question qui renvoie au cours ;
2. `indice("4.1", 2)` : la forme attendue, sans les valeurs ;
3. `secours("4.1", "CODE")` : la solution, chiffrée. Demandez son code à l'enseignant, qui **note** la demande : la solution débloque la mesure, mais les points de construction de l'étape sont perdus ; ceux de la mesure et du rapport restent.

## Vos espaces

Vous travaillez dans votre propre espace de chaque base : schéma PostgreSQL et keyspace Cassandra à votre nom, base MongoDB `lp_<nom>`, clés Redis `<nom>:...`. Les données partagées (schéma `locapro`, graphe Neo4j) servent à toutes les étapes : ne les modifiez pas (l'étape 7 n'ajoute au graphe que des relations marquées à votre nom).

## Rendre

À la fin de chaque étape : `noter(...)` a rangé vos mesures dans `results/mesures.json` ; complétez la ligne de l'étape dans `RAPPORT.md`, puis

```bash
git add -A && git commit -m "étape N" && git tag jalon-N && git push --tags
```

**Au plus tard le 13 décembre 2026 :** l'architecture finale dans `RAPPORT.md`, puis `git commit`, `git tag final` et `git push --tags`.
