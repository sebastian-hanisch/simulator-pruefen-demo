"""Auswertung: Einstellungen, Analyse, Abweichungen, Matrixzellen, Experimente, Ablauf ohne die Fehlerdatei."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import spr_constants as C
import spr_eingaben as G
import spr_evaluation as E
import spr_pruefungen as P
import spr_simulator as M
import spr_visualization as V
from conftest import ein

ROOT = Path(__file__).resolve().parent.parent


def test_normalisiere_handfaelle_und_fehler():
    e = E.normalisiere(E.Einstellung("minuten", 4, "kurz", "A", "keiner", ("zweit", "hand"), 99))
    assert e == E.Einstellung("hand", 4, "voll", "A", "keiner", ("hand", "zweit"), 0)
    e = E.normalisiere(E.Einstellung(lesart="B", fehler="f01"))
    assert e.lesart == "referenz" and e.fehler == "f01"


def test_programmname():
    assert E.programm_name("referenz", "keiner") == "Referenzprogramm"
    assert E.programm_name("B", "keiner") == "Lesart B"
    assert E.programm_name("referenz", "f09") == "eingebauter Fehler f09"


def test_analyse_referenz_hat_keine_abweichungen():
    a = E.analyse(E.Einstellung("minuten", 10))
    assert a.abweichend == [] and list(a.befunde) == list(C.PRUEF_STANDARD) and a.formelzeilen is None
    assert len(a.daten.eingaben) == 10 and all(b.bestanden for b in a.befunde.values())


def test_analyse_mit_formeln():
    a = E.analyse(E.Einstellung("fein", 10, pruef=("formel",)))
    assert a.befunde["formel"].bestanden and len(a.formelzeilen) == 6


def test_matrix_spalten_und_zeilen():
    spalten = E.spalten_der_matrix(E.Einstellung("fein", 4))
    assert len(spalten["fein"].eingaben) == C.DEFAULT_ZAHL and len(spalten["hand"].eingaben) == 4
    zeilen = E.matrixzeilen(spalten)
    assert [z["kennung"] for z in zeilen] == [s[0] for s in __import__("spr_situationen").SITUATIONEN]


def test_zelle_drei_zustaende():
    ref = E.referenzprogramm()
    familie = G.familie("minuten", 30, 7)
    # gleiches Programm: nie erreicht
    assert E.zelle(M.REFERENZ, "spur", familie, ref, 7) == E.NICHT_ERREICHT
    # nur die Spurnummer anders: der Ablaufprüfer sieht es, meldet nicht
    assert E.zelle(E.regeln_von(fehler="f16"), "spur", familie, ref, 7) == E.GESEHEN
    assert E.zelle(E.regeln_von(fehler="f16"), "zweit", familie, ref, 7) == E.BEMERKT


def test_zelle_absturz_ist_bemerkt():
    def stuerzt(ablauf, t):
        raise KeyError("x")

    assert E.zelle(M.REFERENZ.mit(kran_fertig=stuerzt), "plaus", G.familie("minuten", 3, 7), E.referenzprogramm(),
                   7) == E.BEMERKT


def test_unterschiede_und_fensterstart():
    ref = M.simulate({"lanes": 1, "buffer": 0, "warmup": 0}, tuple((i, 0, 1, 1) for i in range(30)), ())
    import copy

    aus = copy.deepcopy(ref)
    aus["records"][20]["crane_end"] += 1
    assert [z["lkw"] for z in E.unterschiede(ref, aus, tuple((i, 0, 1, 1) for i in range(30)))] == [20]
    assert E.fenster_start(ref, aus, 30, 8) == 18
    assert E.fenster_start(ref, ref, 30, 8) == 0 and E.fenster_start(ref, None, 30, 8) == 0


def test_lauf_mit_reparaturen_und_balken():
    e = ein(1, 0, [(0, 0, 1, 5), (0, 0, 1, 1)], [(2, 3)])
    aus, rep = E.lauf_mit_reparaturen(M.REFERENZ, e)
    assert rep == {0: [(3, 3)], 1: []}
    teile = V.balken(e, aus, rep, (0, 100))
    reparatur = [t for t in teile if t[1] == "reparatur"]
    assert reparatur == [("Kran", "reparatur", 0, 3, 6)]
    arbeit = sum(b - a for z, art, i, a, b in teile if art == "arbeit" and i == 0)
    assert arbeit == 5
    assert V.zeilenfolge(teile, 1)[0] == "Spur 0" and V.zeilenfolge(teile, 1)[-1] == "Kran"


def test_lauf_mit_reparaturen_bei_absturz():
    def stuerzt(ablauf, t):
        raise KeyError("x")

    assert E.lauf_mit_reparaturen(M.REFERENZ.mit(kran_fertig=stuerzt), G.ziehe("minuten", 0, 0)) == (None, {})


def test_puffer_plaetze_im_ablaufbild_ueberlappen_nicht():
    e = G.ziehe("minuten", 7, 0)
    aus, rep = E.lauf_mit_reparaturen(M.REFERENZ, e)
    teile = V.balken(e, aus, rep, (0, 10 ** 9))
    for zeile in {t[0] for t in teile}:
        if zeile == "Kran":
            continue
        stuecke = sorted((a, b) for z, art, i, a, b in teile if z == zeile)
        assert all(b1 <= a2 for (_, b1), (a2, _) in zip(stuecke, stuecke[1:])), zeile


def test_listenvergleich_und_arbeit():
    zeilen = E.listenvergleich(20, 7)
    assert [(z["art"], z["liste"]) for z in zeilen] == [("fein", "voll"), ("fein", "kurz"), ("minuten", "voll"),
                                                       ("minuten", "kurz")]
    assert E.arbeit_gegen_liste("fein") == (960.0, 96.0) and E.arbeit_gegen_liste("minuten") == (440.0, 120.0)
    arbeit, kleinste = E.groesste_arbeit_und_liste((ein(1, 0, [(0, 0, 1, 7)], [(3, 1), (4, 1)]),))
    assert (arbeit, kleinste) == (7.0, 7.0)
    assert E.groesste_arbeit_und_liste((ein(1, 0, [(0, 0, 1, 7)]),))[1] is None


def test_beziehung_zaehlen_auf_dem_handbeispiel():
    e = E.beispiel_eingabe(C.BEISPIEL_LKW)
    assert e.failures == C.BEISPIEL_AUSFAELLE
    assert E.beispiel_eingabe(E.LUECKE_LKW, E.LUECKE_CFG, (), 1.0).cfg == E.LUECKE_CFG


def test_i9_ohne_folgen_an_der_stichprobe():
    ergebnis = E.i9_ohne_folgen({"A": E.regeln_von("A"), "f13": E.regeln_von(fehler="f13")}, [G.familie("minuten", 30, 7)])
    assert ergebnis == {"ausgaben": 60, "verschieden": 0}


def test_matrix_fuer_einen_fehler_wie_in_der_datei():
    """Stichprobe: Die vorgerechnete Zeile für f16 entsteht neu."""
    import generate_precomputed as GP

    datei = json.loads((ROOT / "precomputed_sweep.json").read_text(encoding="utf-8"))["matrix"]["fehler"]
    neu = GP.matrix_fuer_fehler("f16", mit_formeln=False)
    for liste in ("voll", "kurz"):
        erwartet = {k: v for k, v in datei["f16"][liste]["zellen"].items() if k != "formel"}
        assert neu[liste]["zellen"] == erwartet
        assert neu[liste]["abweichend"] == datei["f16"][liste]["abweichend"]
        assert neu[liste]["nur_spur"] == datei["f16"][liste]["nur_spur"]


def test_kern_laeuft_ohne_die_fehlerdatei(tmp_path):
    """Kopie der Demo ohne spr_fehler.py: Die App startet in einem eigenen Prozess, ohne Fehlerwahl und Fehlermatrix."""
    ziel = tmp_path / "ohne"
    shutil.copytree(ROOT, ziel, ignore=shutil.ignore_patterns("spr_fehler.py", "tests", "__pycache__", ".git"))
    skript = tmp_path / "start.py"
    skript.write_text(
        "import sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "from streamlit.testing.v1 import AppTest\n"
        "at = AppTest.from_file(sys.argv[1] + '/app.py', default_timeout=240)\n"
        "at.query_params['zahl'] = '10'\n"
        "at.run()\n"
        "assert not at.exception, [str(e) for e in at.exception]\n"
        "assert 'fehler_select' not in [s.key for s in at.sidebar.selectbox]\n"
        "assert not any('eingebaute Fehler' in s.value for s in at.subheader)\n"
        "assert not any(b.label.startswith('Eingebaut') for b in at.sidebar.button)\n"
        "import spr_presets\n"
        "assert spr_presets.__file__.startswith(sys.argv[1]) and not spr_presets.hat_fehlerliste()\n"
        "print('ok')\n", encoding="utf-8")
    lauf = subprocess.run([sys.executable, "-X", "utf8", str(skript), str(ziel)], capture_output=True, text=True, timeout=280,
                          cwd=str(ziel), stdin=subprocess.DEVNULL)
    assert lauf.returncode == 0 and "ok" in lauf.stdout, lauf.stdout + lauf.stderr


def test_auswertung_laedt_die_fehlerdatei_nicht():
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import spr_evaluation as E; "
            "E.analyse(E.Einstellung('minuten', 10)); print('spr_fehler' in sys.modules)")
    lauf = subprocess.run([sys.executable, "-c", code, str(ROOT)], capture_output=True, text=True, timeout=200,
                          stdin=subprocess.DEVNULL)
    assert lauf.stdout.strip() == "False", lauf.stderr


def test_formelbefund_absturz_in_der_analyse(monkeypatch):
    def kaputt(sim, *a, **k):
        raise ZeroDivisionError

    monkeypatch.setattr(P, "formeltabelle", kaputt)
    a = E.analyse(E.Einstellung("minuten", 10, pruef=("formel",)))
    assert not a.befunde["formel"].bestanden and a.befunde["formel"].meldung.startswith("Absturz")
    assert not P.spezialfaelle(M.simulate).bestanden


@pytest.mark.parametrize("lesart", ["A", "B"])
def test_lesartbefund_auf_wenigen_eingaben(lesart):
    daten = E.familiendaten(G.familie("minuten", 60, 7))
    b = E.lesartbefund(lesart, "minuten", daten, 7)
    assert b.abweichend and b.zweit.gemeldet == len(b.abweichend) == b.regeln_gemeldet_in and b.regeln_gemeldet_sonst == 0
    assert all(x.bestanden for x in b.alt.values())
    erste = E.erste_abweichung(E.programm_von(E.regeln_von(lesart)), daten, b.abweichend)
    assert erste[0] == b.abweichend[0] and E.unterschiede(erste[2], erste[3], erste[1].trucks)
    assert E.erste_abweichung(E.programm_von(M.REFERENZ), daten, []) is None
