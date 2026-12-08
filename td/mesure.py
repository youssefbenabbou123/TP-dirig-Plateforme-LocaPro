"""Mesurer de la même façon pour tout le monde : plusieurs exécutions, médiane et 95e centile."""
import statistics
import multiprocessing
import time


class Mesure(dict):
    def __repr__(self):
        return " · ".join(f"{k} {v}" for k, v in self.items())


def _ms(t):
    return round(t * 1000, 3)


def _centile(valeurs, p):
    v = sorted(valeurs)
    return v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))]


def mesurer(operation, n=200, echauffement=10):
    """Exécute `operation()` n fois après un échauffement ; rend la médiane et le p95, en millisecondes."""
    for _ in range(echauffement):
        operation()
    temps = []
    for _ in range(n):
        t = time.perf_counter()
        operation()
        temps.append(time.perf_counter() - t)
    return Mesure(mediane_ms=_ms(statistics.median(temps)), p95_ms=_ms(_centile(temps, 95)), n=n)


def _client(operation, preparer, debut, fin, file):
    """Un client de charge, dans son propre processus : il boucle jusqu'à `fin` et renvoie ses temps."""
    ctx = preparer() if preparer else None
    while time.perf_counter() < debut:            # tous les clients partent ensemble
        time.sleep(0.005)
    temps = []
    while time.perf_counter() < fin:
        t = time.perf_counter()
        operation(ctx) if preparer else operation()
        temps.append(time.perf_counter() - t)
    file.put(temps)


def charge(operation, concurrences=(1, 4, 16), duree_s=3.0, preparer=None):
    """Fait monter la charge : pour chaque niveau, `c` clients appellent `operation` en boucle pendant `duree_s`.

    Chaque client est un **processus séparé** : les clients ne se gênent pas dans Python, la latence mesurée
    est bien celle de la base. `preparer()`, s'il est donné, est appelé une fois dans chaque processus et son
    résultat passé à `operation` (par exemple une connexion propre au client). Rend une ligne par niveau.
    """
    mp = multiprocessing.get_context("fork")     # les fonctions du notebook sont héritées, sans être copiées
    lignes = []
    for c in concurrences:
        file = mp.Queue()
        debut = time.perf_counter() + 1.0 + 0.05 * c   # le temps que tous les processus démarrent
        fin = debut + duree_s
        procs = [mp.Process(target=_client, args=(operation, preparer, debut, fin, file)) for _ in range(c)]
        for p in procs:
            p.start()
        temps = [t for _ in procs for t in file.get()]
        for p in procs:
            p.join()
        lignes.append(Mesure(clients=c, debit_par_s=round(len(temps) / duree_s),
                             mediane_ms=_ms(statistics.median(temps)), p95_ms=_ms(_centile(temps, 95))))
    return lignes


def afficher(lignes):
    """Affiche une liste de mesures sous forme de tableau."""
    if isinstance(lignes, dict):
        lignes = [lignes]
    cols = list(lignes[0].keys())
    larg = {c: max(len(str(c)), *(len(str(l[c])) for l in lignes)) for c in cols}
    print("  ".join(str(c).rjust(larg[c]) for c in cols))
    for l in lignes:
        print("  ".join(str(l[c]).rjust(larg[c]) for c in cols))
