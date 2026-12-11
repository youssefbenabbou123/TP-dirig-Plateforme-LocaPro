# Rapport · Projet TP dirigé LocaPro

**Étudiant :** Youssef Benabbou

Pour chaque étape : la mesure obtenue (reprise de `results/mesures.json`), la limite constatée, et pourquoi passer à la base suivante. Deux ou trois phrases suffisent ; c'est le raisonnement qui est évalué.

## Les sept étapes

| Étape | Base | Mesure obtenue | Limite constatée | Pourquoi passer à la suivante |
| --- | --- | --- | --- | --- |
| 1 | PostgreSQL | 82,1 % de cases vides dans la table large. | En EAV, il faut une jointure par critère. | Dans MongoDB, chaque fiche peut avoir ses propres champs. |
| 2 | MongoDB | Pour 10 unités, 41 confirmations au départ et 10 après correction. Le p95 des lectures monte de 0,447 à 0,734 ms entre 1 et 16 clients. | Lire le stock puis l'écrire laisse passer des réservations en trop. À plusieurs clients, le catalogue ralentit aussi. | Redis permet de garder les paniers et les fiches les plus lues en mémoire. |
| 3 | Redis | Environ 413 Go pour garder un an de vues. | L'historique prendrait trop de place en RAM. Un prix en cache peut aussi être périmé. | Cassandra stocke les vues sur disque et les répartit sur plusieurs nœuds. |
| 4 | Cassandra | 4 071 écritures/s. Avec un nœud en panne, `ONE` et `QUORUM` répondent. | Une table par client convient mal à une recherche par équipement. | Neo4j permet de suivre les liens entre clients et équipements. |
| 5 | Neo4j | À trois sauts, 27,721 ms en Cypher et 1 220,823 ms en SQL. | La recherche par nom rate 337 équipements utiles pour la terrasse. | La recherche vectorielle peut partir de l'usage décrit par le client. |
| 6 | pgvector | Le rappel@10 monte de 0,492 à 0,846. | HNSW rate des voisins. Sur les références exactes du jeu fourni, le MRR des vecteurs est de 0. | Je garde la recherche par mots et la recherche par sens. |
| 7 | Assemblage | 26,773 ms en direct et 27,657 ms avec la boîte d'envoi. | Une panne peut laisser les autres bases en retard sur PostgreSQL. | La boîte d'envoi permet de reprendre les mises à jour après la panne. |

**Conditions de mesure** (machine, mémoire donnée à Docker, nombre de clients simultanés, autres programmes ouverts) :

Windows 10 sur AMD Ryzen 9 7945HX, avec 7,345 Gio pour Docker Desktop. Les notebooks tournent sous Linux avec Python 3.12 pour utiliser `fork`. D'autres conteneurs tournaient sur le PC et le modèle de recherche se téléchargeait pendant les premiers essais. J'ai utilisé 50 clients pour les réservations, jusqu'à 32 clients pour les lectures MongoDB, 1 puis 16 pour la comparaison avec Redis et 64 écrivains pour Cassandra. Les latences sont mesurées côté client. Pour le rendu, l'identifiant local affiché dans les sorties enregistrées a été remplacé par `youssef_benabbou`.

## Questions de l'étape 4

- Avec N = 3, quels couples (R, W) garantissent de relire la dernière écriture ?

  Avec trois réplicas, il faut `R + W > 3`. Au moins un réplica qui a confirmé l'écriture participe alors à la lecture. Les couples possibles sont **(1, 3), (2, 2), (2, 3), (3, 1), (3, 2) et (3, 3)**. Pour relire la dernière écriture confirmée, les horodatages doivent être cohérents et il ne doit pas y avoir d'écriture concurrente.
- Pourquoi `QUORUM` survit-il à la panne d'un nœud, et pas `ALL` ?

  `QUORUM` attend deux réponses sur trois, ce qui reste possible quand un nœud tombe. `ALL` attend les trois et échoue pendant la panne.

## Questions de l'étape 7

- Pourquoi PostgreSQL passe-t-il en premier, et pourquoi l'événement est-il écrit dans la même transaction que la réservation ?

  PostgreSQL passe en premier parce que c'est lui qui tient le stock et décide si la réservation peut être acceptée. Le stock, la réservation, ses lignes et l'événement sont enregistrés dans la même transaction. Si elle échoue, tout est annulé. Quand elle réussit, l'événement est déjà enregistré et peut être repris plus tard.
- Pendant la panne du graphe, que voit le client avec la location directe, et avec la location fiable ? Combien de désaccords restent dans chaque cas ?

  En direct, 7 clients voient une erreur alors que leur réservation existe dans PostgreSQL. Le contrôle trouve 7 écarts. Avec la boîte d'envoi, 0 erreur côté client. Avant la reprise, 7 événements sont en attente et le contrôle trouve 35 écarts. Un appel à `propager()` ramène les écarts à 0 en 85,0 ms. Le contrôle reste à zéro quand je rejoue tous les événements.
- Qu'est-ce qui rend chaque effet de `propager()` rejouable ? Que se passerait-il sans cela ?

  Redis peut supprimer la même fiche plusieurs fois. Pour le classement, le script note l'identifiant de l'événement dans la même opération que l'ajout, ce qui évite de compter deux fois. Cassandra réécrit les mêmes valeurs sous la même clé client, réservation et équipement. Dans Neo4j, `MERGE` retrouve la relation pour la même réservation, le même équipement et la même source. Sans ces protections, un nouvel essai pourrait compter la même location plusieurs fois ou ajouter des doublons.
- Que garantit la boîte d'envoi, et que ne garantit-elle pas ? Pourquoi ne pas faire une seule transaction sur les quatre bases ?

  On peut retenter le traitement jusqu'à ce qu'il passe. Les bases se remettent d'accord si elles redeviennent disponibles et que la reprise est lancée. Pendant ce temps, le graphe peut être en retard. Le délai dépend de la panne et du temps de reprise. Une transaction unique exigerait un protocole de validation à deux phases commun aux quatre bases. Une panne de l'une d'elles bloquerait alors la confirmation de la location.

## Architecture finale

Une ligne par donnée de LocaPro.

| Donnée | Base | Copies | Niveau de garantie | Mesure qui justifie ce choix |
| --- | --- | --- | --- | --- |
| Réservations et parc | PostgreSQL | Une source de référence, avec des copies partielles dans les autres bases. | Stock, réservation et événement validés ensemble. | 10 locations pour 10 unités. |
| Catalogue des équipements | MongoDB | Fiche source et copie temporaire dans Redis. | Mise à jour atomique par fiche. | 82,1 % de cases vides dans la table large. |
| Panier | Redis | Un panier temporaire par client. | Ajout atomique et expiration après inactivité. | Les quantités s'ajoutent et le panier expire après 1 800 s. |
| Cache des fiches, équipements les plus loués | Redis | Copie des fiches et classement tiré des réservations. | TTL de 5 s pour les prix, suppression au changement, rejeu sans double ajout. | Ancien prix visible 5,01 s. P95 de 0,786 ms à 16 clients. |
| Historique de navigation | Cassandra | Trois réplicas, une table par recherche. | `QUORUM` en lecture et en écriture. | Lecture possible avec un nœud arrêté. Recherche par équipement en 1,603 ms. |
| Recommandations | Neo4j | Graphe construit à partir des locations. | Mise à jour après traitement des événements. | 27,721 ms à trois sauts en Cypher. |
| Recherche (mots et sens) | PostgreSQL avec pgvector | Données du catalogue pour la recherche, index de texte et HNSW. | Les références exactes passent en premier. La recherche vectorielle est approchée. | MRR de 1,00 sur les références par mots et de 0,88 en intention avec la fusion. |

**Ce qui casserait d'abord avec cent fois plus d'utilisateurs, et pourquoi :**

Je surveillerais d'abord la file d'événements. La reprise traite une réservation à la fois et attend les écritures distantes avant de passer à la suivante. Si les réservations arrivent plus vite que le traitement, le classement, l'historique des locations et les recommandations prennent du retard.

## Expériences

### 1 · PostgreSQL

Avec 50 clients pour 10 unités, PostgreSQL a accepté 10 locations. Pour tester la recherche EAV, j'ai gardé la même requête et ajouté des critères un par un. Pour un à quatre critères, les médianes sont 5,458, 2,263, 3,089 et 1,399 ms. Avec quatre critères, il ne reste que 120 résultats sur les 1 019 du premier essai. Un filtre de plus ajoute une jointure et peut faire baisser le nombre de lignes à traiter.

### 2 · MongoDB

La mise à jour atomique vérifie le stock et le décrémente en une seule opération. Sur le premier test de lecture, le p95 passe de 0,447 à 0,734 ms entre 1 et 16 clients. Sur le test qui monte jusqu'à 32 clients, il passe de 0,462 à 1,929 ms. C'est à 32 qu'il dépasse pour la première fois le double du temps à un client. Entre 16 et 32 clients, le débit passe de 28 379 à 36 392 lectures/s. Doubler les clients apporte donc moins de lectures supplémentaires que sur les premiers paliers. Avec ces chiffres, il est difficile de dire quelle part de l'attente vient du serveur.

### 3 · Redis

Les lectures ont été testées avec 1 puis 16 clients. À 16, MongoDB a même le meilleur p95 sur cet essai, avec 0,756 ms contre 0,786 ms pour le cache. Pour le test des tarifs, j'ai changé le prix d'une fiche déjà en cache. Avec des durées de 2, 5, 10 et 30 s, l'ancien prix est resté visible pendant 2,02, 5,01, 10,03 et 30,10 s. Je garderais 5 s pour les prix et je viderais la fiche du cache à chaque modification. Avec un délai court, il faut aller chercher la fiche dans MongoDB plus souvent.

### 4 · Cassandra

Les écritures ont été lancées avec 64 écrivains. Pour retrouver les vues de l'équipement 7, la table par équipement renvoie les mêmes lignes en 1,603 ms de médiane. Avec `ALLOW FILTERING`, il faut 38,949 ms. Pour obtenir ce gain, il faut copier les 100 000 événements et écrire chaque nouvelle vue dans les deux tables.

### 5 · Neo4j

Sur l'exemple fourni, à deux sauts, Cypher prend 5,318 ms et SQL 38,109 ms. Ensuite, j'ai pris deux équipements avec des nombres de clients très différents.

| Équipement | Clients distincts | Cypher | SQL |
| --- | --- | --- | --- |
| 18 180 | 27 | 3,162 ms | 35,059 ms |
| 4 | 1 | 2,475 ms | 42,832 ms |

Cypher ralentit un peu avec l'équipement populaire, qui a plus de voisins. La requête SQL paie aussi le coût des regroupements de la vue. L'écart entre les deux est plus grand sur l'équipement le moins loué.

### 6 · pgvector

Le rappel ne monte pas à 0,95. J'ai donc retenu le plus grand `ef_search` testé, 320. Les temps de cet essai incluent la lecture du vecteur associé à la requête.

- **« broyeur de végétaux »** donne cinq broyeurs sur cinq avec les mots. Les vecteurs proposent des débroussailleuses et la fusion garde trois broyeurs.
- **« transformer les branches de taille en copeaux pour pailler »** ne donne aucune fiche avec les mots. Les vecteurs et la fusion retrouvent quatre broyeurs sur cinq, dont le Mastik BD-161 en premier.
- **« EB-789 »** donne la bonne tondeuse en premier avec les mots et la fusion. Parmi les résultats vectoriels, il y a l'échelle EB-722.

Sur le jeu fourni, la fusion a un MRR de 0,88 en intention et de 0,88 sur les références. Pour les références exactes, la recherche par mots atteint 1,00.

### 7 · Assemblage

| Locations pendant la panne | Événements en attente | Temps de rattrapage |
| --- | --- | --- |
| 3 | 3 | 53,5 ms |
| 7 | 7 | 121,1 ms |
| 15 | 15 | 178,3 ms |

Une fois la file traitée, le contrôle revient à zéro écart dans chaque essai. Le temps de reprise augmente avec le nombre d'événements à appliquer dans les trois autres bases.
