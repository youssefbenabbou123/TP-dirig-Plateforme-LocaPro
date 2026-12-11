# Rapport · Projet TP dirigé LocaPro

**Étudiant** · josef

**Conditions de mesure** · Windows 10 sur AMD Ryzen 9 7945HX, Docker Desktop avec 7,345 Gio pour le moteur Linux. Les notebooks ont tourné dans un noyau Python 3.12 sous Linux, où le démarrage des processus par `fork` est disponible. Les autres conteneurs du poste étaient actifs. Le modèle d’embeddings a été téléchargé en arrière-plan pendant les premières étapes. Tests à 50 clients pour les réservations, de 1 à 32 pour les lectures MongoDB, à 1 et 16 pour la comparaison du cache, et à 64 écrivains pour le flux Cassandra. Les latences incluent le trajet client–base. Les mesures brutes sont dans [results/mesures.json](results/mesures.json).

## Les sept étapes

| Étape | Base | Mesure obtenue | Limite constatée | Pourquoi passer à la suivante |
| --- | --- | --- | --- | --- |
| 1 | PostgreSQL | 10 locations pour 10 unités avec 50 clients. La table large a 82,1 % de cases vides et la requête EAV à trois critères demande trois jointures. | Le modèle large multiplie les champs vides. En EAV, chaque attribut ajoute une jointure. | MongoDB range les attributs propres à chaque équipement dans une fiche lue d’un bloc. |
| 2 | MongoDB | 41 confirmations naïves pour 10 unités, puis 10 avec la mise à jour atomique. Le p95 de lecture passe de 0,447 à 0,734 ms entre 1 et 16 clients. | Les lectures répétées du catalogue mobilisent le serveur et leur latence augmente sous charge. | Redis traite les paniers expirables et absorbe une part des lectures répétées. |
| 3 | Redis | À 16 clients, p95 de 0,786 ms via le cache et de 0,756 ms via MongoDB. Garder un an de vues demanderait environ 413 Go. | Les deux lectures sont sous la milliseconde sur ce poste. Les vues accumulées consomment de la RAM et le cache peut servir un tarif périmé. | Cassandra répartit les événements durables sur disque et réplique les partitions. |
| 4 | Cassandra | 4 071 événements/s à l’écriture. Pendant la panne, `ONE` et `QUORUM` répondent et `ALL` échoue. | La requête par équipement est refusée hors clé et nécessite un scan avec `ALLOW FILTERING` ou une seconde table. | Neo4j permet de parcourir les liens client–équipement pour construire les recommandations. |
| 5 | Neo4j | À deux sauts, 5,318 ms en Cypher et 38,109 ms en SQL. À trois sauts, 27,721 ms et 1 220,823 ms. | La recherche par nom laisse de côté 337 équipements utiles à la terrasse. | Les vecteurs rapprochent les descriptions de l’intention du client, même avec des mots différents. |
| 6 | pgvector | Le rappel@10 va de 0,492 à 0,846. `ef_search = 320` est le plus grand réglage mesuré et aucun n’atteint 0,95. | HNSW peut manquer un voisin. Le MRR du sens est nul pour les références exactes du jeu fourni. | Combiner plein texte et vecteurs, puis assembler les bases autour de la transaction de réservation. |
| 7 | Assemblage | | | |

## Expériences

### 1 · PostgreSQL

Avec un à quatre critères, les médianes sont 5,458, 2,263, 3,089 et 1,399 ms. Les résultats passent de 1 019 à 120. Le nombre de jointures augmente à chaque critère. La sélectivité et le plan choisi font varier le nombre de lignes traitées, ce qui explique que le temps ne croisse pas dans le même ordre.

### 2 · MongoDB

Le p95 double pour la première fois à 32 clients. Il passe de 0,462 ms avec un client à 1,929 ms. En doublant la concurrence de 16 à 32, le débit ne passe que de 28 379 à 36 392 lectures/s. Le chemin de lecture approche sa capacité sous la concurrence. La mesure combine serveur, connexions et ordonnancement des clients et ne permet pas d’attribuer l’attente à une ressource précise.

### 3 · Redis

Les TTL de 2, 5, 10 et 30 s ont laissé le tarif périmé pendant 2,02, 5,01, 10,03 et 30,10 s. Je retiens un TTL de 5 s pour les tarifs et j’invaliderais la fiche lors d’un changement. L’expiration courte borne le retard si l’invalidation échoue, au prix de relectures MongoDB plus fréquentes.

### 4 · Cassandra

Pour l’équipement 7, la partition dédiée donne les mêmes lignes en 1,603 ms de médiane, contre 38,949 ms pour `ALLOW FILTERING`. Ce schéma duplique 100 000 événements dans une seconde table. Il augmente l’espace répliqué et exige deux écritures pour chaque nouvelle vue.

### 5 · Neo4j

Sur l’équipement 18 180, loué par 27 clients distincts, Cypher prend 3,162 ms et SQL 35,059 ms. Sur l’équipement 4, loué par un seul client, les médianes sont 2,475 et 42,832 ms. Cypher parcourt un voisinage plus étendu lorsque le point de départ est populaire. Le coût des regroupements de la vue SQL reste présent même avec peu de voisins, et l’écart observé est plus grand sur l’équipement le moins loué.

### 6 · pgvector

Pour « broyeur de végétaux », les mots ramènent cinq broyeurs sur cinq. Le sens propose des débroussailleuses et la fusion conserve trois broyeurs. Avec « transformer les branches de taille en copeaux pour pailler », le sens et la fusion retrouvent quatre broyeurs sur cinq, dont le Mastik BD-161 en tête. Les mots seuls ne renvoient aucune fiche. Pour « EB-789 », les mots et la fusion placent la bonne tondeuse en tête, tandis que le sens suggère notamment l’échelle EB-722. Sur le jeu fourni, la fusion atteint un MRR de 0,88 en intention et de 0,88 sur les références. La recherche par mots atteint 1,00 sur ces références. Les temps de la courbe HNSW incluent la lecture du vecteur de requête.

## Questions de l'étape 4

Avec `N = 3`, il faut `R + W > 3` pour faire se recouper les réplicas qui ont confirmé l’écriture et ceux que l’on interroge. Les couples possibles sont **(1, 3), (2, 2), (2, 3), (3, 1), (3, 2), (3, 3)**. La lecture peut voir la dernière écriture confirmée en l’absence d’écritures concurrentes et avec des horodatages cohérents.

`QUORUM` exige deux réponses sur trois, ce qui reste possible après la panne d’un nœud. `ALL` exige les trois réponses et échoue tant que le troisième nœud est absent.
