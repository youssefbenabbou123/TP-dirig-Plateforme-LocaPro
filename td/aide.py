"""L'aide graduée : indice(trou) → une question ; indice(trou, 2) → la forme attendue ;
secours(trou, code) → la solution, avec le code que donne l'enseignant (qui le note) : elle débloque la mesure,
mais les points de construction de l'étape sont perdus (ceux de la mesure et du rapport restent).

Les solutions sont chiffrées dans td/aides.json : sans le code de l'enseignant, elles ne sont pas lisibles."""
import base64
import hashlib
import hmac
import json
import zlib
from pathlib import Path

from .resultats import journaliser

_F = Path(__file__).resolve().parent / "aides.json"
ITERATIONS = 200_000


def _aides():
    return json.loads(_F.read_text(encoding="utf-8"))


def normaliser(code):
    return "".join(ch for ch in str(code).upper() if ch.isalnum())


def cles(code, sel):
    k = hashlib.pbkdf2_hmac("sha256", normaliser(code).encode(), sel, ITERATIONS, dklen=64)
    return k[:32], k[32:]


def flux(cle, donnees):
    """XOR avec un flux SHA-256 en mode compteur : chiffre et déchiffre."""
    sortie = bytearray()
    for i in range(0, len(donnees), 32):
        bloc = hashlib.sha256(cle + i.to_bytes(8, "big")).digest()
        sortie.extend(a ^ b for a, b in zip(donnees[i:i + 32], bloc))
    return bytes(sortie)


def ouvrir(entree, code):
    """Rend la solution en clair, ou None si le code est faux."""
    sel, chiffre = base64.b64decode(entree["sel"]), base64.b64decode(entree["secours"])
    k_chiffre, k_mac = cles(code, sel)
    if not hmac.compare_digest(hmac.new(k_mac, chiffre, "sha256").digest(), base64.b64decode(entree["mac"])):
        return None
    return zlib.decompress(flux(k_chiffre, chiffre)).decode("utf-8")


def indice(trou, niveau=1):
    a = _aides().get(str(trou))
    if a is None:
        print(f"Pas d'aide pour « {trou} ».")
        return
    if niveau <= 1:
        print(f"Indice 1 · {a['question']}\n\n(Toujours bloqué ? indice(\"{trou}\", 2))")
    else:
        print(f"Indice 2 · la forme attendue :\n\n{a['forme']}\n\n"
              f"(En dernier recours : demandez le code à l'enseignant, puis secours(\"{trou}\", \"CODE\") ; c'est noté)")


def secours(trou, code=None):
    a = _aides().get(str(trou))
    if a is None:
        print(f"Pas de solution de secours pour « {trou} ».")
        return
    if not code:
        print(f"La solution de secours de {trou} est chiffrée. Demandez son code à l'enseignant (il note la demande : "
              f"les points de construction de l'étape sont perdus), puis : secours(\"{trou}\", \"CODE\")")
        return
    solution = ouvrir(a, code)
    if solution is None:
        print(f"Code incorrect pour {trou}. Vérifiez le code donné par l'enseignant (les tirets sont facultatifs).")
        return
    journaliser("aides.json", {"trou": str(trou)})
    print(f"Solution de secours pour {trou} (notée) : remplacez le trou par\n\n{solution}")
