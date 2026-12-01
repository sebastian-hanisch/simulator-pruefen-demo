"""Jede Zahl aus README und App-Text: aus precomputed_sweep.json und tools/nachmessung.json und neu gerechnet (150er-Familien mit
Zufalls-Seed 7; die 2 000er-Häufigkeiten und die Vergleichs-Seeds nur stichprobenweise bzw. gegen die Datei)."""

import ast
import json
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import pytest

import generate_precomputed as GP
import spr_beschreibung as B
import spr_constants as C
import spr_eingaben as G
import spr_evaluation as E
import spr_fehler as X
import spr_pruefungen as P
import spr_situationen as S
import spr_texte as T

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
APP = (ROOT / "app.py").read_text(encoding="utf-8")
VOR = json.loads((ROOT / "precomputed_sweep.json").read_text(encoding="utf-8"))
NACH = json.loads((ROOT / "tools" / "nachmessung.json").read_text(encoding="utf-8"))


def in_readme(*saetze):
    for s in saetze:
        assert s in README, s


@lru_cache(maxsize=None)
def daten(art, liste="voll"):
    if art == "hand":
        return E.familiendaten(G.handfall_eingaben())
    return E.familiendaten(G.familie(art, 150, C.DEFAULT_SEED, liste))


def test_annahmen_in_app_und_readme_gleich():
    block = README.split("<!-- annahmen-anfang -->\n")[1].split("<!-- annahmen-ende -->")[0]
    assert block == T.ANNAHMEN_MARKDOWN


def test_fehlersatz_in_readme():
    for teil in ("**Die Fehler sind Lehrstoff dieser Seite.**", "keine Trefferquoten",
                 "kein Prüfverfahren dieser oder anderer Demos", "die Demo erzeugt selbst keine Fehler"):
        assert teil in README and teil in T.FEHLER_SATZ


def test_keine_trefferzaehlung_je_pruefart():
    """Weder README noch App nennen, wie viele der Fehler eine Prüfart bemerkt."""
    for text in (README, APP, T.ANNAHMEN_MARKDOWN):
        assert not re.search(r"\d+ von (24|23)\b", text)
        assert not re.search(r"(bemerkt|findet|fand|meldet)\w* (nur )?\d+ (der )?(Fehler|f\d)", text)
    assert "Mutation" not in README and "Mutation" not in APP


def test_situationen_je_spalte():
    hand, fein, minuten = daten("hand"), daten("fein"), daten("minuten")
    assert [19 - len(d.nie) for d in (hand, fein, minuten)] == [8, 14, 18]
    assert fein.nie == ["S06", "S07", "S08", "S14", "S16"] and minuten.nie == ["S16"]
    assert [fein.zaehlung[k] for k in ("S06", "S07", "S08", "S14")] == [0, 0, 0, 0]
    assert [minuten.zaehlung[k] for k in ("S06", "S07", "S08", "S14")] == [103, 150, 150, 116]
    in_readme("Vier Handfälle: 8 von 19 Situationen", "Feine Ticks: 14 von 19", "Ganze Minuten: 18 von 19",
              "103 / 150 / 150 / 116 Eingaben", "fünf Situationen kamen in den Zufallseingaben nie vor")
    # Von den fünf steckt nur „Ankunft zugleich mit einem Ende“ in den Handfällen; die anderen vier auch dort nicht.
    assert [k for k in fein.nie if hand.zaehlung[k] > 0] == ["S08"]
    assert B.FASSUNG_1 and len(B.UNKLARHEITEN) == 11
    in_readme("nannte **11 unklare Stellen**")


@pytest.mark.parametrize("seed,kennung", [(269, "S06"), (282, "S08")])
def test_feine_ticks_koennen_doch_gleichstaende_erzeugen(seed, kennung):
    d = E.familiendaten(G.familie("fein", 150, seed))
    assert {k: d.zaehlung[k] for k in ("S06", "S07", "S08", "S14")} == {k: int(k == kennung) for k in ("S06", "S07", "S08", "S14")}
    in_readme("die Seeds 269 und 282")


def test_drei_eintraege_folgen_aus_der_eingabe_und_zwei_sind_gleich():
    for art in C.ART_WAHL:
        d = daten(art)
        for e, gesehen in zip(d.eingaben, d.gesehen):
            assert ("S09" in gesehen) == (e.cfg["lanes"] >= 2)
            assert ("S15" in gesehen) == bool(e.failures)
            assert ("S17" in gesehen) == (e.cfg["warmup"] > 0)
            assert ("S01" in gesehen) == ("S05" in gesehen)


def test_mehr_eingaben():
    for art in C.ART_WAHL:
        gross = E.familiendaten(G.familie(art, 500, C.DEFAULT_SEED))
        assert gross.nie == daten(art).nie
        for d in (daten(art), gross):
            verlauf = E.verlauf(d)
            assert verlauf.index(verlauf[-1]) + 1 == 4
    in_readme("Mit 500 statt 150 Eingaben bleiben in beiden Arten dieselben Situationen aus",
              "jeweils schon mit der 4. Eingabe")
    assert "Mit 500 statt 150 Eingaben" in APP and "mit der 4. Eingabe" in APP.replace('"\n           "', "")


def test_ausfallliste():
    assert sum(d.zaehlung["S16"] for d in (daten("hand"), daten("fein"), daten("minuten"))) == 0
    assert len(daten("hand").eingaben) + len(daten("fein").eingaben) + len(daten("minuten").eingaben) == 304
    for art in C.ART_WAHL:
        kurz = daten(art, "kurz")
        mit = sum(bool(x.failures) for x in kurz.eingaben)
        assert kurz.zaehlung["S16"] == 116 == mit
        assert P.spurpruefer(E.simulate, kurz.eingaben).gemeldet == 0
    assert [(daten(a).zaehlung["S13"], daten(a, "kurz").zaehlung["S13"]) for a in C.ART_WAHL] == [(65, 11), (46, 5)]
    assert E.arbeit_gegen_liste("fein") == (960, 96) and E.arbeit_gegen_liste("minuten") == (440, 120)
    in_readme("in 0 von 304 Eingaben (4 + 150 + 150)", "960 min (fein) bzw. 440 min", "im Mittel 96 bzw. 120 min",
              "Erreicht in 116 von 150 Eingaben (beide Arten)", "jeder der 116 Eingaben mit Ausfallliste",
              "statt in 65 nur noch in 11 (fein) bzw. statt in 46 in 5 Eingaben")


def test_lesarten():
    for art, zahl_a, zahl_b in (("fein", 0, 0), ("minuten", 67, 26)):
        for lesart, soll in (("A", zahl_a), ("B", zahl_b)):
            b = E.lesartbefund(lesart, art, daten(art), C.DEFAULT_SEED)
            assert len(b.abweichend) == soll
            assert all(x.bestanden for x in b.alt.values())
            assert b.zweit.gemeldet == soll and b.regeln_gemeldet_in == soll and b.regeln_gemeldet_sonst == 0
            assert P.spezialfaelle(E.programm_von(E.regeln_von(lesart))).bestanden
    in_readme("Mit feinen Ticks weichen beide in 0 von 150 Eingaben ab, mit ganzen Minuten Lesart A in 67, Lesart B in 26",
              "Bestätigt (67 und 26).")


def test_falsche_beziehung():
    b = E.handbeispiel()
    assert [r["crane_end"] // 1_000_000 for r in b["lang"]["records"]] == [9, 14]
    assert [r["crane_end"] // 1_000_000 for r in b["kurz"]["records"]] == [3, 19]
    h = VOR["haeufigkeit"]
    assert (h["fein"]["mit_ausfaellen"]["kuerzer"], h["minuten"]["mit_ausfaellen"]["kuerzer"]) == (284, 135)
    for art in C.ART_WAHL:
        assert h[art]["eingaben"] == 2000 and h[art]["mit_liste"] == 1468
        assert h[art]["ohne_ausfaelle"] == {"kuerzer": 0, "puffer": 0} and h[art]["mit_ausfaellen"]["puffer"] == 0
    assert VOR["frequenz_seed"] == 100 == GP.FREQUENZ_SEED
    in_readme("Kranenden 9 und 14 → 3 und **19** min", "mit Ausfällen 284 (fein) bzw. 135 (ganze Minuten), zusammen 419 von 4 000",
              "ohne Ausfälle 0 von 4 000", "1 468 mit Ausfallliste", "0 Verstöße in 4 000 mit und in 4 000 ohne Ausfälle")


@pytest.mark.parametrize("art", C.ART_WAHL)
def test_haeufigkeit_stichprobe_wird_neu_gerechnet(art):
    """Die ersten 300 der 2 000 Eingaben: die Zählung entsteht neu und liegt unter der vorgerechneten Gesamtzahl."""
    eingaben = G.familie(art, 2000, GP.FREQUENZ_SEED)
    assert sum(bool(x.failures) for x in eingaben) == VOR["haeufigkeit"][art]["mit_liste"]
    mit = E.beziehung_zaehlen(eingaben[:300], GP.FREQUENZ_SEED, ohne_ausfaelle=False)
    ohne = E.beziehung_zaehlen(eingaben[:300], GP.FREQUENZ_SEED, ohne_ausfaelle=True)
    assert 0 < mit["kuerzer"] <= VOR["haeufigkeit"][art]["mit_ausfaellen"]["kuerzer"] and mit["puffer"] == 0
    assert ohne == {"kuerzer": 0, "puffer": 0}


def test_formeln():
    assert [z["im_band"] for z in NACH["formeln"]] == [True] * 6
    assert NACH["formel_fehlalarme"] == {"seeds": 20, "mit_meldung": 0, "meldungen": 0}
    in_readme("liegen alle sechs im Band; mit 20 weiteren Formel-Seeds gab es keine Meldung (0 von 120)")


def test_i9_luecke():
    assert NACH["i9_gegenueberstellung"] == {"ausgaben": 16200, "verschieden": 0, "programme": 27}
    befund = E.luecke_befund()
    assert befund["falsch"]["alt"] is None and befund["falsch"]["regeln"] is None and befund["falsch"]["neu"]
    in_readme("Auf 16 200 Ausgaben", "je 600 Läufe", "(0, 1, 10), (0, 2, 1), (0, 10, 1)")
    assert "16 200 " in APP and "je 600 Eingaben" in APP


def matrix(kennung, liste="voll"):
    return VOR["matrix"]["fehler"][kennung][liste]


def test_drei_faelle():
    assert VOR["matrix"]["zahl"] == 150 and VOR["matrix"]["seed"] == 7
    assert matrix("f09")["abweichend"] == {"fein": 0, "minuten": 98}
    assert matrix("f09")["zellen"]["spur:minuten"] == E.GESEHEN and matrix("f09")["zellen"]["spur:fein"] == E.NICHT_ERREICHT
    assert matrix("f16")["abweichend"]["fein"] == 86 == matrix("f16")["nur_spur"]["fein"]
    assert matrix("f16")["zellen"]["spur:fein"] == matrix("f16")["zellen"]["spur:minuten"] == E.GESEHEN
    # mit ganzen Minuten ändern sich in den meisten abweichenden Eingaben auch Zeiten (App-Text)
    assert (matrix("f16")["abweichend"]["minuten"], matrix("f16")["nur_spur"]["minuten"]) == (70, 9)
    assert set(matrix("f22")["zellen"].values()) == {E.NICHT_ERREICHT}
    assert matrix("f22", "kurz")["abweichend"] == {"fein": 116, "minuten": 116}
    for art in C.ART_WAHL:
        programm = E.programm_von(X.REGELN["f22"])
        nummern = E.abweichende(programm, daten(art, "kurz"))
        assert len(nummern) == 116 == P.spurpruefer(programm, daten(art, "kurz").eingaben).gemeldet
    in_readme("ändert mit ganzen Minuten 98 Eingaben", "ändert bei feinen Ticks 86 Eingaben, alle nur in der Spurnummer",
              "mit 2 Einträgen 116 je Art")


def test_f02_kuerzen():
    assert matrix("f02")["abweichend"] == {"fein": 116, "minuten": 116}
    assert matrix("f02", "kurz")["abweichend"] == {"fein": 0, "minuten": 0}
    for art in C.ART_WAHL:
        for x in daten(art, "kurz").eingaben:
            arbeit = sum(t[3] for t in x.trucks)
            if x.failures:
                assert P.ausfallschwellen(x.failures)[-1][0] < arbeit          # beide Ausfälle treten ein
    in_readme("ändert mit voller Liste je 116 Eingaben, mit 2 Einträgen keine")


def test_datei_ist_vollstaendig_und_die_haeufigkeit_ohne_zeitmessung():
    assert sorted(VOR["matrix"]["fehler"]) == [f.kennung for f in X.LISTE]
    assert "sekunden" not in json.dumps(VOR)


def test_erwartungen_gleichstaende_und_spurregeln():
    for kennung in ("f09", "f16"):
        for art in C.ART_WAHL:
            n = matrix(kennung)["abweichend"][art]
            if n:
                programm = E.programm_von(X.REGELN[kennung])
                assert P.spurregeln(programm, daten(art).eingaben).gemeldet == n
    in_readme("Am Zufalls-Seed 7 bestätigt (0 gegen 103 bis 150 Eingaben).", "Bestätigt (116 von 116 Eingaben mit Ausfallliste).")


# Zuordnung der 19 Situationen zu den Nummern der Liste des zweiten Prüfers (von Hand; manche sind dort nur engere Teilfälle)
ZUORDNUNG = {
    "S01": (30,), "S02": (29,), "S03": (46,), "S04": (42,), "S05": (39,), "S06": (43, 53, 54, 55), "S07": (47, 48, 49, 50),
    "S08": (57, 58, 61, 62), "S09": (18, 20), "S10": (13, 15), "S11": (11, 12), "S12": (68,), "S13": (69,),
    "S14": (73, 74, 75, 76, 77), "S15": (67,), "S16": (81,), "S17": (89, 91, 92, 93), "S18": (34,), "S19": (33,),
}


def test_liste_des_zweiten_pruefers():
    text = (ROOT / "tools" / "situationen_zweiter_pruefer.txt").read_text(encoding="utf-8")
    nummern = [int(m) for m in re.findall(r"(?m)^(\d+)\. ", text)]
    assert nummern == list(range(1, 97))
    assert sorted(ZUORDNUNG) == sorted(S.KENNUNGEN)
    assert all(set(v) <= set(nummern) for v in ZUORDNUNG.values())
    in_readme("seine Liste hat 96 Einträge", "Alle 19 sind enthalten, aber nicht alle wortgleich")
    assert "96\nSituationen" in APP or "96 Situationen" in APP
    familie = G.familie("minuten", 500, 7)
    assert all(len(x.trucks) == 60 and x.cfg["warmup"] in (0, 5) for x in familie)


def test_verteilungen_im_annahmentext():
    assert (C.FEIN_ABSTAND_MIN, C.FEIN_GATE_JE_SPUR_MIN, C.FEIN_KRAN_MIN, C.FEIN_LAUFZEIT_MIN, C.FEIN_REPARATUR_MIN) == (
        2.0, 1.6, 1.6, 12.0, 3.0)
    assert (C.MIN_ABSTAND, C.MIN_KRAN, C.MIN_LAUFZEIT, C.MIN_REPARATUR) == ((0, 3), (1, 3), (2, 9), (1, 4))
    assert (C.LKW_JE_EINGABE, C.AUSFALL_EINTRAEGE, C.AUSFALL_KURZ) == (60, 80, 2)


def test_umfang_der_pruefungen():
    assert len(P.INVARIANTEN) == 11 and len(P.SPURREGELN) == 3 and len(P.FORMELN) == 6 and len(P.BEZIEHUNGEN) == 7
    assert len(G.HANDFAELLE) == 4 and len(S.KENNUNGEN) == 19 and len(X.LISTE) == 24


# ---------------------------------------------------------------------- Voreinstellungen


def test_presets_am_seed_und_an_anderen_seeds():
    p = NACH["presets"]
    assert set(p) == set(C.PRESETS) and all(v["erfuellt"] for v in p.values()) and NACH["seed"] == C.DEFAULT_SEED == 7
    assert NACH["vergleichs_seeds"] == [200, 299]
    erfuellt = {k: v["erfuellt"] for k, v in NACH["presets_erfuellt_von"].items()}
    assert erfuellt == dict.fromkeys(C.PRESETS, 100) | {"Alles grün": 98}
    spannen = NACH["presets_spannen"]
    assert spannen["Alles grün"]["vorkommend"] == [14, 15]
    assert spannen["Kurze Ausfallliste"]["aufgebraucht"] == [102, 128]
    assert spannen["Kurze Ausfallliste"]["vorkommend"] == [18, 19]
    assert spannen["Zwei Lesarten"]["abweichend"] == [52, 79]
    assert spannen["Eingebaut: gesehen, nicht bemerkt"]["abweichend"] == [79, 117]
    assert spannen["Eingebaut: nie erreicht"]["abweichend_kurz"] == [102, 128]
    assert p["Alles grün"]["vorkommend"] == 14 and p["Nur die Handfälle"]["vorkommend"] == 8
    assert p["Kurze Ausfallliste"]["aufgebraucht"] == 116 and p["Zwei Lesarten"]["abweichend"] == 67
    assert p["Eingebaut: gesehen, nicht bemerkt"]["abweichend"] == 98 and p["Eingebaut: nie erreicht"]["abweichend_kurz"] == 116
    in_readme("98 von 100 (sonst 15 Situationen)", "102 bis 128 Eingaben; 18 oder 19 Situationen", "(52 bis 79)", "(79 bis 117)",
              "(mit 2 Einträgen 102 bis 128)", "116 von 150; 19 von 19", "an den 100 Seeds 200 bis 299")


@pytest.mark.parametrize("seed", [200, 247])
def test_preset_an_einem_vergleichs_seed_neu(seed):
    sys.path.insert(0, str(ROOT / "tools"))
    import nachmessung as N

    for name in ("Ganze Minuten", "Zwei Lesarten"):
        assert N.pruefe_preset(name, seed)["erfuellt"]


def test_rechenzeiten():
    z = NACH["zeiten_sekunden"]

    def je(zahl):
        return [v for k, d in z.items() if k.endswith(f":{zahl}") for v in d.values()]

    assert max(je(150)) < 1.0 and max(je(500)) <= 2.5
    assert 2.5 <= z["formel"] <= 3.5
    in_readme("je Prüfart unter 1 s; auf 500 Eingaben je Prüfart höchstens 2,5 s", "Formel-Spezialfälle rund 3 s")


def test_testzahl_in_der_readme():
    lauf = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", str(ROOT / "tests")],
                          capture_output=True, text=True, timeout=200, cwd=str(ROOT), stdin=subprocess.DEVNULL)
    zahl = int(re.search(r"(\d+) tests? collected", lauf.stdout).group(1))
    assert f"Zahl der Tests: {zahl}." in README, zahl


def test_app_zahlen_im_text():
    """Zahlen, die die App fest im Text nennt."""
    in_app = ("96", "2 000 Eingaben (Zufalls-Seed 100)", "Wahrscheinlichkeit 0,3", "10 Wiederholungen", "je 12 000 Lkw",
              "die ersten 1 200", "3 000. Band", "0,5 bis 3 %", "jede erzeugte Eingabe hat 60 Lkw".capitalize())
    text = re.sub(r"\s+", " ", APP.replace('"\n', " ").replace('f"', ""))
    for s in in_app[:-1]:
        assert s in text or s in APP, s
    assert (P.FORMEL_WIEDERHOLUNGEN, P.FORMEL_LKW, P.FORMEL_LKW_TAKT, P.KUERZEN_ANTEIL) == (10, 12000, 3000, 0.3)
    assert (min(a for *_, a in P.FORMELN), max(a for *_, a in P.FORMELN), P.BAND_STANDARDFEHLER) == (0.005, 0.03, 4.0)
    b = E.handbeispiel()
    assert (b["kurz"]["records"][1]["crane_end"] - b["lang"]["records"][1]["crane_end"]) == 5_000_000
    assert "der zweite 5 min später" in APP


def test_keine_planungsbegriffe_in_app_und_readme():
    sichtbar = README + "\n" + "\n".join(
        k.value for k in ast.walk(ast.parse(APP)) if isinstance(k, ast.Constant) and isinstance(k.value, str))
    for wort in ("Stück 9", "AP 0", "Vormessung", "Pflichtenheft", "geplant", "Saatwert", "läuft lokal"):
        assert wort not in sichtbar, wort
    assert not re.search(r"\b(trägt|tragen)\b", sichtbar)
