# Lancer et arrêter les bases du projet TP dirigé LocaPro avec Docker (Windows, PowerShell).
#
#   .\bases.ps1 demarrer N      les bases de l'étape N (1 à 7), puis le chargement des données
#   .\bases.ps1 demarrer tout   les six bases (≈ 6 Go de mémoire)
#   .\bases.ps1 preparer        avant la séance : télécharger les images (≈ 2 Go), sans rien lancer
#   .\bases.ps1 etat            ce qui tourne
#   .\bases.ps1 arreter         tout arrêter ; les données sont gardées pour la prochaine fois
#   .\bases.ps1 supprimer       tout arrêter et effacer les données (repartir de zéro)
#   .\bases.ps1 panne           étape 4 : arrêter le nœud Cassandra 3
#   .\bases.ps1 reparer         étape 4 : relancer le nœud Cassandra 3
param([string]$Action = "aide", [string]$Etape = "tout")
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Services-De($e) {
    switch ($e) {
        { $_ -in "1", "6" } { return @("postgres") }
        "2" { return @("postgres", "mongo") }
        "3" { return @("postgres", "mongo", "redis") }
        "4" { return @("cassandra1", "cassandra2", "cassandra3") }
        "5" { return @("postgres", "neo4j") }
        "7" { return @("postgres", "redis", "neo4j", "cassandra1") }
        "tout" { return @("postgres", "mongo", "redis", "neo4j", "cassandra1", "cassandra2", "cassandra3") }
        default { throw "Étape inconnue : $e (1 à 7, ou tout)" }
    }
}

switch ($Action) {
    "demarrer" {
        $services = Services-De $Etape
        if ($services -contains "cassandra3") { Write-Host "Cassandra : les trois nœuds démarrent l'un après l'autre (3 à 5 minutes)." }
        if ($Etape -eq "7") { Write-Host "Étape 7 : Cassandra tourne sur un seul nœud (1 à 2 minutes), pour ménager la mémoire." }
        docker compose up -d --wait @services
        if ($Etape -ne "4") {
            $quoi = if ($Etape -in "5", "7", "tout") { "tout" } else { "pg" }
            Write-Host "Chargement des données partagées ($quoi)..."
            python -m td.charger $quoi
        }
        python -m td.verifier $Etape
    }
    "preparer"  { docker compose pull; Write-Host "Images téléchargées : le jour de la séance, .\bases.ps1 demarrer 1." }
    "etat"      { docker compose ps }
    "arreter"   { docker compose stop; Write-Host "Bases arrêtées ; les données sont gardées." }
    "supprimer" { docker compose down -v; Write-Host "Bases arrêtées et données effacées." }
    "panne"     { docker compose stop cassandra3; Write-Host "Nœud Cassandra 3 arrêté : relancez la cellule « panne »." }
    "reparer"   { docker compose start cassandra3; Write-Host "Nœud Cassandra 3 relancé (une minute pour revenir en service)." }
    default     { Get-Content $PSCommandPath | Select-Object -Skip 1 -First 10 }
}
