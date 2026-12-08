# Rapport · Projet TP dirigé LocaPro

**Étudiant** · josef

**Conditions de mesure** · Windows 10 sur AMD Ryzen 9 7945HX, Docker Desktop avec 7,345 Gio pour le moteur Linux. Les notebooks ont tourné dans un noyau Python 3.12 sous Linux, où le démarrage des processus par `fork` est disponible. Les autres conteneurs du poste étaient actifs. Le modèle d’embeddings a été téléchargé en arrière-plan pendant les premières étapes. Tests à 50 clients pour les réservations, de 1 à 32 pour les lectures MongoDB, à 1 et 16 pour la comparaison du cache, et à 64 écrivains pour le flux Cassandra. Les latences incluent le trajet client–base. Les mesures brutes sont dans [results/mesures.json](results/mesures.json).

## Les sept étapes

| Étape | Base | Mesure obtenue | Limite constatée | Pourquoi passer à la suivante |
| --- | --- | --- | --- | --- |
| 1 | PostgreSQL | 10 locations pour 10 unités avec 50 clients. La table large a 82,1 % de cases vides et la requête EAV à trois critères demande trois jointures. | Le modèle large multiplie les champs vides. En EAV, chaque attribut ajoute une jointure. | MongoDB range les attributs propres à chaque équipement dans une fiche lue d’un bloc. |
| 2 | MongoDB | | | |
| 3 | Redis | | | |
| 4 | Cassandra | | | |
| 5 | Neo4j | | | |
| 6 | pgvector | | | |
| 7 | Assemblage | | | |

## Expériences

### 1 · PostgreSQL

Avec un à quatre critères, les médianes sont 5,458, 2,263, 3,089 et 1,399 ms. Les résultats passent de 1 019 à 120. Le nombre de jointures augmente à chaque critère. La sélectivité et le plan choisi font varier le nombre de lignes traitées, ce qui explique que le temps ne croisse pas dans le même ordre.
