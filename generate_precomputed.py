"""Erzeugt `precomputed_sweep.json`: die Häufigkeiten zur falschen Prüfbeziehung und die Matrix „eingebauter Fehler mal Prüfart“.

Aufruf: python generate_precomputed.py [--prozesse 3] [--ausgabe precomputed_sweep.json]
Alle Werte sind aus festen Zufalls-Seeds gerechnet; die Datei enthält keine Zeitmessung und ist bei jedem Lauf gleich.
Ohne `spr_fehler.py` entsteht nur der erste Teil.
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import spr_constants as C
import spr_eingaben as G
import spr_evaluation as E

HIER = Path(__file__).resolve().parent
FREQUENZ_SEED = 100          # eigene Eingabefamilie für die Häufigkeiten (nicht die Voreinstellungen)
MATRIX_SEED = C.DEFAULT_SEED
MATRIX_ZAHL = C.DEFAULT_ZAHL
LISTEN = ("voll", "kurz")


def haeufigkeiten(art: str, zahl: int = C.FREQUENZ_EINGABEN, seed: int = FREQUENZ_SEED) -> dict:
    eingaben = G.familie(art, zahl, seed)
    return {"eingaben": zahl, "mit_liste": sum(bool(x.failures) for x in eingaben),
            "mit_ausfaellen": E.beziehung_zaehlen(eingaben, seed, ohne_ausfaelle=False),
            "ohne_ausfaelle": E.beziehung_zaehlen(eingaben, seed, ohne_ausfaelle=True)}


_REFERENZ = None


def _referenz():
    global _REFERENZ
    if _REFERENZ is None:
        _REFERENZ = E.referenzprogramm()
    return _REFERENZ


def matrixfamilien(zahl: int = MATRIX_ZAHL, seed: int = MATRIX_SEED) -> dict:
    return {(art, liste): E.familiendaten(G.familie(art, zahl, seed, liste)) for art in C.ART_WAHL for liste in LISTEN}


def matrix_fuer_fehler(kennung: str, zahl: int = MATRIX_ZAHL, seed: int = MATRIX_SEED, familien=None,
                       mit_formeln: bool = True) -> dict:
    """Je Ausfallliste: Zustand jeder Zelle (0 nicht erreicht, 1 erreicht und nicht bemerkt, 2 bemerkt) und abweichende Eingaben."""
    familien = familien or matrixfamilien(zahl, seed)
    regeln = E.regeln_von(fehler=kennung)
    feste = {art: E.zelle(regeln, art, (), _referenz(), seed) for art in E.OHNE_ART if mit_formeln or art != "formel"}
    ergebnis = {}
    for liste in LISTEN:
        zellen = dict(feste)
        abweichend, nur_spur = {}, {}
        for art_e in C.ART_WAHL:
            daten = familien[(art_e, liste)]
            programm = E.programm_von(regeln)
            nummern = E.abweichende(programm, daten)
            abweichend[art_e] = len(nummern)
            nur_spur[art_e] = E.nur_spur_abweichend(programm, daten, nummern)
            for art in E.MATRIX_ARTEN:
                if art not in E.OHNE_ART:
                    zellen[E.zellenschluessel(art, art_e)] = E.zelle(regeln, art, daten.eingaben, _referenz(), seed)
        ergebnis[liste] = {"zellen": zellen, "abweichend": abweichend, "nur_spur": nur_spur}
    return ergebnis


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prozesse", type=int, default=3)
    p.add_argument("--ausgabe", default="precomputed_sweep.json")
    a = p.parse_args()
    daten = {"frequenz_seed": FREQUENZ_SEED, "haeufigkeit": {art: haeufigkeiten(art) for art in C.ART_WAHL}}
    print("Häufigkeiten fertig", flush=True)
    try:
        import spr_fehler
    except ImportError:
        spr_fehler = None
    if spr_fehler is not None:
        kennungen = [f.kennung for f in spr_fehler.LISTE]
        with ProcessPoolExecutor(max_workers=a.prozesse) as pool:
            matrix = {}
            for kennung, wert in zip(kennungen, pool.map(matrix_fuer_fehler, kennungen)):
                matrix[kennung] = wert
                print(kennung, "fertig", flush=True)
        daten["matrix"] = {"zahl": MATRIX_ZAHL, "seed": MATRIX_SEED, "fehler": matrix}
    (HIER / a.ausgabe).write_text(json.dumps(daten, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8",
                                  newline="\n")


if __name__ == "__main__":
    main()
