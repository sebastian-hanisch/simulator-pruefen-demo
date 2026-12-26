"""Nachmessung: Erwartungen, Voreinstellungen (am eigenen und an anderen Zufalls-Seeds), Formel-Bandbreiten und Rechenzeiten.

Aufruf: python tools/nachmessung.py [--prozesse 3]  ->  tools/nachmessung.json
Die anderen Seeds (VERGLEICHS_SEEDS, ANDERE_FORMEL_SEEDS) standen vor dem ersten Lauf in diesem Skript.
"""

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent))

import spr_constants as C  # noqa: E402
import spr_eingaben as G  # noqa: E402
import spr_evaluation as E  # noqa: E402
import spr_pruefungen as P  # noqa: E402
import spr_situationen as S  # noqa: E402
from spr_lesarten import LESARTEN  # noqa: E402
from spr_simulator import simulate  # noqa: E402

VERGLEICHS_SEEDS = tuple(range(200, 300))                       # 100 andere Zufalls-Seeds der Eingabefamilie
ANDERE_FORMEL_SEEDS = tuple(990_100 + 100 * i for i in range(20))


def grundzahlen(seed: int, zahl: int = C.DEFAULT_ZAHL) -> dict:
    """Situationen je Spalte, Ausfallliste und Lesarten für einen Seed."""
    aus = {"hand": E.familiendaten(G.handfall_eingaben())}
    for art in C.ART_WAHL:
        for liste in ("voll", "kurz"):
            aus[f"{art}:{liste}"] = E.familiendaten(G.familie(art, zahl, seed, liste))
    ergebnis = {name: {"nie": d.nie, "zaehlung": d.zaehlung, "mit_liste": sum(bool(x.failures) for x in d.eingaben)}
                for name, d in aus.items()}
    for lesart in ("A", "B"):
        for art in C.ART_WAHL:
            for liste in ("voll", "kurz"):
                d = aus[f"{art}:{liste}"]
                b = E.lesartbefund(lesart, art, d, seed)
                ergebnis[f"lesart:{lesart}:{art}:{liste}"] = {
                    "abweichend": len(b.abweichend), "alt_gemeldet": {a: x.gemeldet for a, x in b.alt.items()},
                    "zweit_gemeldet": b.zweit.gemeldet, "zweit_erste": b.zweit.erste,
                    "regeln_in_abweichenden": b.regeln_gemeldet_in, "regeln_sonst": b.regeln_gemeldet_sonst}
    arbeit = {art: E.groesste_arbeit_und_liste(aus[f"{art}:voll"].eingaben) for art in C.ART_WAHL}
    ergebnis["arbeit_und_liste"] = arbeit
    return ergebnis


KRITERIEN = {
    "Alles grün": "alle gewählten Prüfungen bestanden und genau 14 von 19 Situationen",
    "Nur die Handfälle": "bestanden und höchstens 10 von 19 Situationen",
    "Ganze Minuten": "bestanden und 18 von 19 Situationen",
    "Kurze Ausfallliste": "„Liste aufgebraucht“ in mehr als der Hälfte der Eingaben, weiterhin bestanden",
    "Zwei Lesarten": "mindestens 10 abweichende Eingaben, Ablaufprüfer 0 Meldungen, zweite Umsetzung meldet",
    "Zwei Lesarten, feine Zeiten": "0 abweichende Eingaben, alle gewählten Prüfungen bestanden",
    "Eingebaut: gesehen, nicht bemerkt": "mindestens 10 abweichende Eingaben, Ablaufprüfer 0 Meldungen",
    "Eingebaut: nie erreicht": "volle Liste 0 abweichende Eingaben, 2 Einträge mindestens die Hälfte",
}


def einstellung(name: str, seed: int) -> E.Einstellung:
    return E.Einstellung(**dict(C.PRESETS[name], seed=seed))


def pruefe_preset(name: str, seed: int) -> dict:
    """Kriterium eines Presets am Seed; dazu die Messwerte, an denen es hängt."""
    e = E.normalisiere(einstellung(name, seed))
    a = E.analyse(e)
    n = len(a.daten.eingaben)
    gruen = all(b.bestanden for b in a.befunde.values())
    vorkommend = len(S.KENNUNGEN) - len(a.daten.nie)
    werte = {"eingaben": n, "vorkommend": vorkommend, "gruen": gruen, "abweichend": len(a.abweichend),
             "gemeldet": {k: b.gemeldet for k, b in a.befunde.items()}}
    if name == "Alles grün":
        erfuellt = gruen and vorkommend == 14
    elif name == "Nur die Handfälle":
        erfuellt = gruen and vorkommend <= 10
    elif name == "Ganze Minuten":
        erfuellt = gruen and vorkommend == 18
    elif name == "Kurze Ausfallliste":
        werte["aufgebraucht"] = a.daten.zaehlung["S16"]
        erfuellt = gruen and a.daten.zaehlung["S16"] > n / 2
    elif name == "Zwei Lesarten":
        erfuellt = len(a.abweichend) >= 10 and a.befunde["spur"].gemeldet == 0 and a.befunde["zweit"].gemeldet > 0
    elif name == "Zwei Lesarten, feine Zeiten":
        erfuellt = len(a.abweichend) == 0 and gruen
    elif name == "Eingebaut: gesehen, nicht bemerkt":
        erfuellt = len(a.abweichend) >= 10 and a.befunde["spur"].gemeldet == 0
    elif name == "Eingebaut: nie erreicht":
        kurz = E.analyse(E.Einstellung(**dict(C.PRESETS[name], seed=seed, liste="kurz")))
        werte["abweichend_kurz"] = len(kurz.abweichend)
        erfuellt = len(a.abweichend) == 0 and len(kurz.abweichend) >= n / 2
    else:
        raise KeyError(name)
    werte["erfuellt"] = bool(erfuellt)
    return werte


def presets_an_seed(seed: int) -> dict:
    presets = dict(C.PRESETS)
    try:
        import spr_fehler  # noqa: F401
    except ImportError:
        presets = {k: v for k, v in presets.items() if v["fehler"] == C.KEIN_FEHLER}
    return {name: pruefe_preset(name, seed) for name in presets}


def formeln_an_seed(seed: int) -> list:
    return P.formeltabelle(simulate, seed=seed)


def stoppe(funktion) -> float:
    start = time.perf_counter()
    funktion()
    return round(time.perf_counter() - start, 2)


def zeiten() -> dict:
    """Einmal je Prüfart auf dem Referenzprogramm gemessen (dieser Rechner, ein Prozess)."""
    aus = {}
    for zahl in (150, 500):
        for art in C.ART_WAHL:
            eingaben = G.familie(art, zahl, C.DEFAULT_SEED)
            eintrag = {"situationen": stoppe(lambda: E.familiendaten(eingaben))}
            for pruefart in ("hand", "spur", "regeln", "bez", "zweit", "plaus"):
                eintrag[pruefart] = stoppe(lambda: P.pruefe(pruefart, E.referenzprogramm(), eingaben, C.DEFAULT_SEED))
            aus[f"{art}:{zahl}"] = eintrag
    P.formel_eingaben.cache_clear()
    aus["formel"] = stoppe(lambda: P.formeltabelle(simulate))
    return aus


def i9_gegenueberstellung() -> dict:
    """Referenz, beide Lesarten und (falls vorhanden) die eingebauten Fehler, je 150 Eingaben in beiden Arten, volle und kurze Liste."""
    programme = dict(LESARTEN)
    try:
        import spr_fehler
        programme.update(spr_fehler.REGELN)
    except ImportError:
        pass
    familien = [G.familie(art, C.DEFAULT_ZAHL, C.DEFAULT_SEED, liste) for art in C.ART_WAHL for liste in ("voll", "kurz")]
    return dict(E.i9_ohne_folgen(programme, familien), programme=len(programme))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prozesse", type=int, default=3)
    a = p.parse_args()
    ergebnis = {"zeiten_sekunden": zeiten()}
    print("Zeiten fertig", flush=True)
    ergebnis["seed"] = C.DEFAULT_SEED
    ergebnis["grundzahlen"] = grundzahlen(C.DEFAULT_SEED)
    ergebnis["kriterien"] = KRITERIEN
    ergebnis["presets"] = presets_an_seed(C.DEFAULT_SEED)
    ergebnis["formeln"] = formeln_an_seed(P.FORMEL_SEED)
    ergebnis["i9_gegenueberstellung"] = i9_gegenueberstellung()
    print("eigener Seed fertig", flush=True)
    with ProcessPoolExecutor(max_workers=a.prozesse) as pool:
        je_seed = list(pool.map(presets_an_seed, VERGLEICHS_SEEDS))
        ergebnis["vergleichs_seeds"] = [VERGLEICHS_SEEDS[0], VERGLEICHS_SEEDS[-1]]
        ergebnis["presets_erfuellt_von"] = {
            name: {"erfuellt": sum(x[name]["erfuellt"] for x in je_seed), "seeds": len(je_seed)} for name in je_seed[0]}
        ergebnis["presets_spannen"] = {
            name: {feld: [min(x[name][feld] for x in je_seed), max(x[name][feld] for x in je_seed)]
                   for feld in ("vorkommend", "abweichend", "aufgebraucht", "abweichend_kurz") if feld in je_seed[0][name]}
            for name in je_seed[0]}
        print("Vergleichs-Seeds fertig", flush=True)
        formeln = list(pool.map(formeln_an_seed, ANDERE_FORMEL_SEEDS))
    ergebnis["formel_fehlalarme"] = {"seeds": len(formeln),
                                     "mit_meldung": sum(any(not z["im_band"] for z in t) for t in formeln),
                                     "meldungen": sum(not z["im_band"] for t in formeln for z in t)}
    (HIER / "nachmessung.json").write_text(json.dumps(ergebnis, ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                                           newline="\n")
    print("geschrieben", flush=True)


assert LESARTEN

if __name__ == "__main__":
    main()
