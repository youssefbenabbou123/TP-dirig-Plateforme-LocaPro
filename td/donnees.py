"""Données de LocaPro, générées avec une graine fixe : tout le monde a exactement les mêmes.

Chaque équipement porte des « thèmes » (par exemple terrasse, percage-beton) : ils ne servent qu'à
construire la vérité de référence des recherches (eval) et les habitudes de location des clients.
"""
import random
from datetime import datetime, timedelta

GRAINE = 2027
N_EQUIPEMENTS, N_CLIENTS, N_AGENCES, N_RESERVATIONS, N_AVIS = 20_000, 5_000, 200, 40_000, 60_000

MARQUES = ["Korvo", "Tellam", "Brivio", "Mastik", "Pragon", "Selvo", "Duramo", "Vexa", "Ostra", "Rimba", "Tolvo", "Gardi"]
VILLES = [("Paris", "France"), ("Lyon", "France"), ("Lille", "France"), ("Nantes", "France"), ("Bordeaux", "France"),
          ("Toulouse", "France"), ("Rennes", "France"), ("Grenoble", "France"), ("Strasbourg", "France"),
          ("Montpellier", "France"), ("Marseille", "France"), ("Nice", "France"), ("Dijon", "France"),
          ("Bruxelles", "Belgique"), ("Liège", "Belgique"), ("Namur", "Belgique"), ("Genève", "Suisse"),
          ("Lausanne", "Suisse"), ("Fribourg", "Suisse"), ("Luxembourg", "Luxembourg"), ("Annecy", "France"),
          ("Chambéry", "France"), ("Angers", "France"), ("Tours", "France"), ("Brest", "France")]


def _ch(r, l):
    return l[r.randrange(len(l))]


# ---------------------------------------------------------------- familles d'équipements
# Chaque famille rend (catégorie, nom, description, attributs, thèmes, tarif de base par jour).

def _outillage(r):
    t = _ch(r, ["perceuse", "perceuse", "visseuse", "ponceuse"])
    usage = {"perceuse": ["béton", "bois", "métal"], "visseuse": ["montage", "bois"],
             "ponceuse": ["terrasse", "murs", "meubles"]}[t]
    usage = _ch(r, usage)
    sans_fil = (t, usage) != ("ponceuse", "terrasse") and r.random() < 0.7
    percussion = t == "perceuse" and usage == "béton" and r.random() < 0.75
    phr = {
        ("perceuse", "béton"): "Perce les murs en béton et la pierre sans effort : mandrin robuste, poignée latérale.",
        ("perceuse", "bois"): "Perçage net dans le bois et les panneaux, idéale pour poser des étagères.",
        ("perceuse", "métal"): "Vitesse lente et couple élevé pour percer l'acier et l'aluminium.",
        ("visseuse", "montage"): "Légère et maniable, parfaite pour monter des meubles en kit.",
        ("visseuse", "bois"): "Couple réglable pour visser dans le bois sans abîmer les têtes de vis.",
        ("ponceuse", "terrasse"): "Large plateau pour poncer les lames d'une terrasse en bois avant de les huiler.",
        ("ponceuse", "murs"): "Ponceuse girafe à long manche pour lisser murs et plafonds avant peinture.",
        ("ponceuse", "meubles"): "Ponceuse orbitale compacte pour décaper un meuble ou une porte.",
    }[(t, usage)]
    if percussion:
        phr += " Fonction percussion : elle traverse aussi le béton armé."
    attrs = {"type": t, "usage": usage, "sans_fil": sans_fil, "percussion": percussion,
             "puissance_w": r.choice([400, 600, 800, 1200]), "poids_kg": round(r.uniform(1.2, 6), 1)}
    if sans_fil:
        attrs["tension_v"] = r.choice([12, 18, 18, 36])
        phr += f" Batterie de {attrs['tension_v']} V et chargeur fournis."
    desc = f"{t.capitalize()} {'sans fil' if sans_fil else 'filaire'}. {phr}"
    themes = ["bricolage", f"{t}-{usage}"] + (["percage-beton"] if (t, usage) == ("perceuse", "béton") else []) \
        + (["terrasse"] if usage == "terrasse" else []) + (["peinture"] if usage == "murs" else []) \
        + (["meuble-kit"] if usage == "montage" else [])
    return "bricolage", t.capitalize(), desc, attrs, themes, {"perceuse": 18, "visseuse": 12, "ponceuse": 25}[t]


def _nettoyage(r):
    t = _ch(r, ["nettoyeur haute pression", "nettoyeur haute pression", "shampouineuse", "aspirateur eau et poussière",
                "monobrosse"])
    attrs = {"type": t, "puissance_w": r.choice([1400, 1800, 2200, 3000])}
    if t == "nettoyeur haute pression":
        usage = _ch(r, ["terrasse", "façade", "véhicule"])
        desc = {"terrasse": "Décrasse les dalles et les lames de terrasse ; livré avec une brosse rotative pour sols extérieurs.",
                "façade": "Pression élevée et lance longue pour nettoyer une façade ou un muret.",
                "véhicule": "Lance douce et brosse pour laver une voiture, un camping-car ou un vélo."}[usage]
        attrs.update({"usage": usage, "pression_bar": r.choice([110, 130, 150, 180])})
        desc += f" Pression de {attrs['pression_bar']} bars."
        themes = ["nettoyage", "haute-pression"] + {"terrasse": ["terrasse"], "façade": ["facade"], "véhicule": []}[usage]
    else:
        desc, themes = {"shampouineuse": ("Nettoie en profondeur moquettes, tapis et canapés en tissu.", ["nettoyage", "textile"]),
                        "aspirateur eau et poussière": ("Aspire l'eau, les gravats et la poussière de chantier.",
                                                        ["nettoyage", "chantier"]),
                        "monobrosse": ("Récure et lustre les grandes surfaces de carrelage ou de parquet.",
                                       ["nettoyage", "sol"])}[t]
        if t != "monobrosse":
            attrs["cuve_l"] = r.choice([20, 30, 50])
            desc += f" Cuve de {attrs['cuve_l']} litres."
    return "nettoyage", t.capitalize(), desc, attrs, themes, 30


def _jardin(r):
    t = _ch(r, ["tondeuse", "tondeuse", "taille-haie", "débroussailleuse", "tronçonneuse", "motobineuse",
                "broyeur de végétaux", "scarificateur"])
    moteur = _ch(r, ["thermique", "électrique", "batterie"])
    largeur = r.choice([40, 46, 53])
    desc, themes = {
        "tondeuse": (f"Tondeuse {moteur}, coupe de {largeur} cm et bac de ramassage, pour une pelouse nette.", ["gazon"]),
        "taille-haie": ("Lame double action de 60 cm pour tailler haies et arbustes.", ["haie"]),
        "débroussailleuse": ("Fil et lame pour venir à bout des ronces et des herbes hautes.", ["friche"]),
        "tronçonneuse": ("Guide de 40 cm pour abattre un arbre, élaguer ou débiter du bois de chauffage.", ["elagage"]),
        "motobineuse": ("Fraises robustes pour retourner la terre et préparer un potager.", ["potager"]),
        "broyeur de végétaux": ("Réduit les branches et les tailles de haie en copeaux pour le paillage.", ["haie"]),
        "scarificateur": ("Aère le gazon et arrache la mousse au printemps.", ["gazon"]),
    }[t]
    if t != "tondeuse":
        desc = f"{desc} Moteur {moteur}."
    attrs = {"type": t, "moteur": moteur, "poids_kg": round(r.uniform(4, 45), 1)}
    if t == "tondeuse":
        attrs["largeur_cm"] = largeur
    return "jardin", t.capitalize(), desc, attrs, ["jardin"] + themes, 35


def _reception(r):
    t = _ch(r, ["tente de réception", "enceinte de sonorisation", "enceinte de sonorisation", "table pliante",
                "lot de chaises", "plancha", "guirlande lumineuse", "machine à barbe à papa"])
    attrs = {"type": t}
    if t == "tente de réception":
        attrs["surface_m2"] = r.choice([12, 18, 24, 32])
        attrs["capacite_personnes"] = attrs["surface_m2"] * 2
        desc = (f"Tente de réception de {attrs['surface_m2']} m², bâches latérales amovibles : abrite les invités "
                f"dans le jardin.")
        themes = ["fete-exterieur"]
    elif t == "enceinte de sonorisation":
        attrs["puissance_w"] = r.choice([300, 500, 800, 1200])
        desc = f"Enceinte amplifiée de {attrs['puissance_w']} W avec micro sans fil : sonorise une soirée ou un discours."
        themes = ["sono"]
    else:
        desc, themes = {"table pliante": ("Table pliante de 180 cm, plateau résistant, pour un repas de fête.", ["mobilier-fete"]),
                        "lot de chaises": ("Lot de dix chaises pliantes empilables.", ["mobilier-fete"]),
                        "plancha": ("Plancha au gaz, grande plaque en fonte : cuisine pour trente convives en plein air.",
                                    ["fete-exterieur", "cuisine-fete"]),
                        "guirlande lumineuse": ("Guirlande lumineuse de 20 mètres pour éclairer une terrasse le soir.",
                                                ["fete-exterieur", "eclairage"]),
                        "machine à barbe à papa": ("Machine à barbe à papa pour un anniversaire d'enfants.", ["enfants"])}[t]
        if t in ("table pliante", "lot de chaises", "plancha"):
            attrs["capacite_personnes"] = {"table pliante": 8, "lot de chaises": 10, "plancha": 30}[t]
    return "réception", t.capitalize(), desc, attrs, ["fete"] + themes, 40


def _loisirs(r):
    t = _ch(r, ["vélo électrique", "vélo électrique", "skis", "snowboard", "paddle", "kayak"])
    attrs = {"type": t}
    if t == "vélo électrique":
        usage = _ch(r, ["ville", "VTT"])
        attrs.update({"usage": usage, "autonomie_km": r.choice([40, 60, 80, 100])})
        desc = ("Vélo électrique de ville, assistance jusqu'à 25 km/h, panier avant." if usage == "ville"
                else "VTT électrique tout suspendu pour les chemins de montagne.")
        desc += f" Autonomie de {attrs['autonomie_km']} km."
        themes = ["velo"] + (["montagne"] if usage == "VTT" else [])
    elif t in ("skis", "snowboard"):
        attrs["longueur_cm"] = r.choice([140, 150, 160, 170])
        desc = ("Paire de skis de piste avec fixations réglées à votre pointure." if t == "skis"
                else "Snowboard polyvalent avec fixations, pour la piste comme la poudreuse.")
        themes = ["neige", "montagne"]
    else:
        desc = ("Paddle gonflable avec pagaie et pompe, pour se balader sur un lac." if t == "paddle"
                else "Kayak deux places avec gilets, pour descendre une rivière calme.")
        themes = ["eau"]
    return "loisirs", t.capitalize(), desc, attrs, ["loisirs"] + themes, 30


def _gros_oeuvre(r):
    t = _ch(r, ["bétonnière", "marteau-piqueur", "échafaudage roulant", "mini-pelle", "plaque vibrante", "échelle"])
    attrs = {"type": t, "poids_kg": r.randint(8, 1600)}
    if t == "bétonnière":
        attrs["cuve_l"] = r.choice([140, 160, 250])
        desc, themes = f"Bétonnière de {attrs['cuve_l']} litres pour couler une dalle ou monter un muret.", ["maconnerie"]
    elif t in ("échafaudage roulant", "échelle"):
        attrs["hauteur_m"] = r.choice([4, 6, 8])
        desc, themes = ((f"Échafaudage roulant, plateforme à {attrs['hauteur_m']} mètres : pour peindre une façade en "
                         f"sécurité.", ["hauteur", "facade"]) if t == "échafaudage roulant"
                        else (f"Échelle télescopique de {attrs['hauteur_m']} mètres pour accéder au toit ou aux gouttières.",
                              ["hauteur"]))
    else:
        desc, themes = {"marteau-piqueur": ("Démolit une dalle, une cloison ou un carrelage ; frappe puissante.", ["demolition"]),
                        "mini-pelle": ("Mini-pelle de 1,5 tonne pour creuser des tranchées ou des fondations.", ["terrassement"]),
                        "plaque vibrante": ("Compacte le sol avant de poser des pavés ou une dalle.", ["terrassement"])}[t]
        if t == "mini-pelle":
            attrs["permis"] = r.random() < 0.3
    return "gros œuvre", t.capitalize(), desc, attrs, ["chantier"] + themes, 60


def _demenagement(r):
    t = _ch(r, ["diable", "sangles de portage", "couvertures de protection", "monte-meubles", "transpalette",
                "chariot porte-panneaux"])
    desc, themes = {
        "diable": ("Diable pliant à roues gonflables : transporte cartons et électroménager.", ["charge-lourde"]),
        "sangles de portage": ("Sangles à porter à deux pour soulever une armoire ou un frigo sans se casser le dos.",
                               ["charge-lourde"]),
        "couvertures de protection": ("Lot de couvertures matelassées pour protéger les meubles pendant le transport.", []),
        "monte-meubles": ("Monte-meubles électrique jusqu'au sixième étage, par la fenêtre.", ["charge-lourde", "hauteur"]),
        "transpalette": ("Transpalette manuel pour déplacer des palettes dans un entrepôt.", ["charge-lourde"]),
        "chariot porte-panneaux": ("Chariot pour déplacer plaques de plâtre et panneaux de bois.", ["chantier"]),
    }[t]
    attrs = {"type": t}
    if t != "couvertures de protection":
        attrs["charge_max_kg"] = r.choice([150, 250, 400, 2000])
    return "déménagement", t.capitalize(), desc, attrs, ["demenagement"] + themes, 15


FAMILLES = [(_outillage, 4), (_nettoyage, 3), (_jardin, 4), (_reception, 4), (_loisirs, 3), (_gros_oeuvre, 3),
            (_demenagement, 2)]


def equipements(n=N_EQUIPEMENTS, graine=GRAINE):
    r = random.Random(graine)
    poids = [p for _, p in FAMILLES]
    refs = set()
    out = []
    for i in range(1, n + 1):
        f = r.choices([f for f, _ in FAMILLES], poids)[0]
        cat, nom, desc, attrs, themes, base = f(r)
        while True:
            ref = f"{r.choice('ABCDEFGHJKLMNPRSTVXZ')}{r.choice('ABCDEFGHJKLMNPRSTVXZ')}-{r.randint(100, 999)}"
            if ref not in refs:
                refs.add(ref)
                break
        marque = _ch(r, MARQUES)
        out.append({"id": i, "reference": ref, "nom": f"{nom} {marque} {ref}", "categorie": cat,
                    "marque": marque, "tarif_jour": round(base * r.uniform(0.5, 2.5), 2), "note": round(r.uniform(2.5, 5), 1),
                    "parc": r.randint(0, 200), "agence_id": r.randint(1, N_AGENCES),
                    "description": desc, "attributs": attrs, "themes": themes})
    return out


# ---------------------------------------------------------------- clients, réservations, avis
PROFILS = [["terrasse", "haute-pression", "fete-exterieur", "bricolage"],
           ["percage-beton", "demolition", "maconnerie", "chantier"],
           ["gazon", "haie", "potager", "elagage"],
           ["sono", "mobilier-fete", "fete-exterieur", "eclairage"],
           ["neige", "velo", "eau", "montagne"],
           ["charge-lourde", "demenagement", "meuble-kit", "nettoyage"]]


def clients(n=N_CLIENTS, graine=GRAINE):
    r = random.Random(graine + 1)
    return [{"id": i, "ville": v, "pays": p, "profil": r.randrange(len(PROFILS))}
            for i in range(1, n + 1) for v, p in [_ch(r, VILLES)]]


def agences(n=N_AGENCES, graine=GRAINE):
    r = random.Random(graine + 2)
    return [{"id": i, "nom": f"Agence {i:03d}", "ville": _ch(r, VILLES)[0]} for i in range(1, n + 1)]


def _par_theme(equips):
    idx = {}
    for p in equips:
        for t in p["themes"]:
            idx.setdefault(t, []).append(p["id"])
    return idx


def _choisir_equipement(r, client, idx, n_equip):
    if r.random() < 0.8:
        th = _ch(r, PROFILS[client["profil"]])
        if idx.get(th):
            return _ch(r, idx[th])
    return r.randint(1, n_equip)


def reservations(equips, clis, n=N_RESERVATIONS, graine=GRAINE):
    """Rend (réservations, lignes)."""
    r = random.Random(graine + 3)
    idx = _par_theme(equips)
    debut = datetime(2026, 1, 1)
    res, lignes = [], []
    for i in range(1, n + 1):
        c = _ch(r, clis)
        res.append({"id": i, "client_id": c["id"], "cree_le": debut + timedelta(minutes=r.randint(0, 480_000))})
        vus = set()
        for _ in range(r.randint(1, 4)):
            eid = _choisir_equipement(r, c, idx, len(equips))
            if eid not in vus:
                vus.add(eid)
                lignes.append({"reservation_id": i, "equipement_id": eid, "quantite": r.randint(1, 3),
                               "tarif_jour": equips[eid - 1]["tarif_jour"]})
    return res, lignes


def avis(equips, clis, n=N_AVIS, graine=GRAINE):
    r = random.Random(graine + 4)
    textes = ["Matériel propre et en bon état.", "Conforme à la description.", "Bon rapport qualité-prix.",
              "Retrait rapide en agence.", "Un peu déçu.", "Je recommande.", "Matériel correct.", "Conseils utiles au comptoir."]
    return [{"id": i, "equipement_id": r.randint(1, len(equips)), "client_id": r.randint(1, len(clis)),
             "note": r.randint(1, 5), "texte": _ch(r, textes),
             "cree_le": datetime(2026, 1, 1) + timedelta(minutes=r.randint(0, 480_000))} for i in range(1, n + 1)]


def evenements(n, equips, clis, graine=GRAINE, debut=datetime(2026, 11, 1)):
    """Flux de pages consultées (client_id, equipement_id, consulte_le), dans l'ordre du temps ; généré à la demande."""
    r = random.Random(graine + 5)
    idx = _par_theme(equips)
    t = debut
    for _ in range(n):
        t += timedelta(milliseconds=r.randint(1, 400))
        c = clis[min(int(r.paretovariate(1.2)) - 1, len(clis) - 1)] if r.random() < 0.3 else _ch(r, clis)
        yield c["id"], _choisir_equipement(r, c, idx, len(equips)), t
