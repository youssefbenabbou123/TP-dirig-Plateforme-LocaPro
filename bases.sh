#!/usr/bin/env bash
# Lancer et arrêter les bases du projet TP dirigé LocaPro avec Docker (Linux, macOS).
#
#   ./bases.sh demarrer N      les bases de l'étape N (1 à 7), puis le chargement des données
#   ./bases.sh demarrer tout   les six bases (≈ 6 Go de mémoire)
#   ./bases.sh preparer        avant la séance : télécharger les images (≈ 2 Go), sans rien lancer
#   ./bases.sh etat            ce qui tourne
#   ./bases.sh arreter         tout arrêter ; les données sont gardées pour la prochaine fois
#   ./bases.sh supprimer       tout arrêter et effacer les données (repartir de zéro)
#   ./bases.sh panne           étape 4 : arrêter le nœud Cassandra 3
#   ./bases.sh reparer         étape 4 : relancer le nœud Cassandra 3
set -euo pipefail
cd "$(dirname "$0")"

services_de() {
  case "$1" in
    1|6) echo "postgres" ;;
    2)   echo "postgres mongo" ;;
    3)   echo "postgres mongo redis" ;;
    4)   echo "cassandra1 cassandra2 cassandra3" ;;
    5)   echo "postgres neo4j" ;;
    7)   echo "postgres redis neo4j cassandra1" ;;
    tout) echo "postgres mongo redis neo4j cassandra1 cassandra2 cassandra3" ;;
    *)   echo "Étape inconnue : $1 (1 à 7, ou tout)" >&2; exit 1 ;;
  esac
}

charger() {
  local quoi=""
  case "$1" in 4) return ;; 5|7|tout) quoi="tout" ;; *) quoi="pg" ;; esac
  echo "Chargement des données partagées ($quoi)..."
  python3 -m td.charger "$quoi"
}

case "${1:-aide}" in
  demarrer)
    etape="${2:-tout}"
    services=$(services_de "$etape")
    [[ "$services" == *cassandra3* ]] && echo "Cassandra : les trois nœuds démarrent l'un après l'autre (3 à 5 minutes)."
    [[ "$etape" == 7 ]] && echo "Étape 7 : Cassandra tourne sur un seul nœud (1 à 2 minutes), pour ménager la mémoire."
    docker compose up -d --wait $services
    charger "$etape"
    python3 -m td.verifier "$etape" || true
    ;;
  preparer)  docker compose pull && echo "Images téléchargées : le jour de la séance, ./bases.sh demarrer 1." ;;
  etat)
    docker compose ps
    if docker compose ps --status running --services | grep -q cassandra1; then
      docker compose exec cassandra1 nodetool status
    fi
    ;;
  arreter)   docker compose stop && echo "Bases arrêtées ; les données sont gardées." ;;
  supprimer) docker compose down -v && echo "Bases arrêtées et données effacées." ;;
  panne)     docker compose stop cassandra3 && echo "Nœud Cassandra 3 arrêté : relancez la cellule « panne »." ;;
  reparer)   docker compose start cassandra3 && echo "Nœud Cassandra 3 relancé (une minute pour revenir en service)." ;;
  *)         sed -n '2,13p' "$0" ;;
esac
