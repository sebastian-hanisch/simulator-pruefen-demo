"""Lesarten und eingebaute Fehler: Jeder Schalter ersetzt genau eine Einheit, weicht auf mindestens einer Eingabe ab und kann nur
unter der angegebenen Bedingung wirken. Das ist der übliche Zweigtest dieser Demo, keine Mutationsprüfung."""

from functools import lru_cache

import pytest

import spr_constants as C
import spr_eingaben as G
import spr_evaluation as E
import spr_fehler as X
import spr_pruefungen as P
import spr_simulator as M
from conftest import ein, rechne, zeilen
from spr_lesarten import LESARTEN

@lru_cache(maxsize=None)
def familie(art, liste="voll"):
    return E.familiendaten(G.familie(art, 150, 7, liste))


def abweichungen(regeln):
    programm = E.programm_von(regeln)
    return {(art, liste): E.abweichende(programm, familie(art, liste)) for art in C.ART_WAHL for liste in ("voll", "kurz")}


def test_lesart_a_von_hand():
    """Zwei Spuren enden bei 5 und blockieren (K = 0); die Lkw-Nummer ist in der höheren Spur kleiner."""
    e = ein(2, 0, [(0, 0, 1, 10), (0, 0, 5, 1), (0, 0, 4, 1)])
    ref, a = zeilen(rechne(e)), zeilen(rechne(e, LESARTEN["A"]))
    assert ref[2][0] == 0 and ref[1][0] == 1 and ref[1][2] == ref[2][2] == 5
    assert (ref[2][3], ref[1][3]) == (11, 12)          # Referenz: kleinere Spur zuerst
    assert (a[1][3], a[2][3]) == (11, 12)              # Lesart A: kleinere Lkw-Nummer zuerst


def test_lesart_b_von_hand_eiliger_in_der_hoeheren_spur():
    """Lkw 0 (Spur 0) geht bei 2 an den Kran (bis 22). Der Eilige Lkw 1 steht in Spur 1, der Normale Lkw 2 danach in Spur 0;
    beide sind bei 5 am Gate fertig und gehen in den Puffer."""
    e = ein(2, 3, [(0, 0, 2, 20), (1, 1, 4, 1), (2, 0, 3, 1)])
    ref, b = zeilen(rechne(e)), zeilen(rechne(e, LESARTEN["B"]))
    assert [z[0] for z in ref] == [0, 1, 0] and ref[1][2] == ref[2][2] == 5
    assert (ref[2][4], ref[1][4]) == (22, 23)          # Referenz: kleinere Spur zuerst
    assert (b[1][4], b[2][4]) == (22, 23)              # Lesart B: der Eilige zuerst


def test_lesart_b_ohne_wirkung_wenn_der_eilige_ohnehin_vorn_ist():
    e = ein(2, 3, [(0, 0, 2, 20), (1, 0, 4, 1), (2, 1, 3, 1)])
    ref, b = zeilen(rechne(e)), zeilen(rechne(e, LESARTEN["B"]))
    assert ref[2][0] == 0 and ref[1][2] == ref[2][2] and ref == b


@pytest.mark.parametrize("name", ["A", "B"])
def test_lesart_ersetzt_genau_eine_einheit(name):
    unterschied = [f for f in M.Regeln.__dataclass_fields__ if getattr(LESARTEN[name], f) is not getattr(M.REFERENZ, f)]
    assert len(unterschied) == 1


@pytest.mark.parametrize("name", ["A", "B"])
def test_lesart_weicht_nur_bei_ganzen_minuten_ab(name):
    abw = abweichungen(LESARTEN[name])
    assert not abw[("fein", "voll")] and not abw[("fein", "kurz")]
    assert len(abw[("minuten", "voll")]) >= 10 and len(abw[("minuten", "kurz")]) >= 10


def test_liste_hat_24_fehler_je_eine_einheit():
    assert [f.kennung for f in X.LISTE] == list(C.FEHLER_WAHL[1:]) and len(X.LISTE) == 24
    for f in X.LISTE:
        unterschied = [n for n in M.Regeln.__dataclass_fields__ if getattr(X.REGELN[f.kennung], n) is not getattr(M.REFERENZ, n)]
        assert unterschied == [f.stelle], f.kennung
        assert f.beschreibung and f.kategorie and f.wirkt


def test_ohne_schalter_ist_es_die_referenz():
    assert E.regeln_von("referenz", C.KEIN_FEHLER) == M.REFERENZ
    assert E.regeln_von("A", C.KEIN_FEHLER) == LESARTEN["A"]
    assert E.regeln_von("referenz", "f09") == X.REGELN["f09"]


@pytest.mark.parametrize("fehler", X.LISTE, ids=lambda f: f.kennung)
def test_jeder_fehler_weicht_irgendwo_ab_und_nur_unter_seiner_bedingung(fehler):
    abw = abweichungen(X.REGELN[fehler.kennung])
    assert any(abw.values()), "der Schalter wirkt nirgends (toter Zweig)"
    if fehler.braucht:
        for schluessel, nummern in abw.items():
            for i in nummern:
                assert set(fehler.braucht) & familie(*schluessel).gesehen[i], (schluessel, i)


def test_f22_wirkt_nur_mit_kurzer_liste():
    abw = abweichungen(X.REGELN["f22"])
    assert not abw[("fein", "voll")] and not abw[("minuten", "voll")]
    assert len(abw[("fein", "kurz")]) >= 75 and len(abw[("minuten", "kurz")]) >= 75


def test_fuenf_fehler_brauchen_gleichstaende_in_den_zeiten():
    """Mit feinen Ticks ändern f01, f03, f09, f20 nichts; f16 ändert dort nur Spurnummern, keine Zeit."""
    for kennung in ("f01", "f03", "f09", "f20"):
        abw = abweichungen(X.REGELN[kennung])
        assert not abw[("fein", "voll")] and abw[("minuten", "voll")], kennung
    daten = familie("fein")
    programm = E.programm_von(X.REGELN["f16"])
    nummern = E.abweichende(programm, daten)
    assert nummern and E.nur_spur_abweichend(programm, daten, nummern) == len(nummern)


def test_gesehen_nicht_bemerkt_und_nie_erreicht():
    """Die Fälle, die die Seite vorführt: f09 und f16 weichen ab und der Ablaufprüfer schweigt, f22 wird mit voller Liste nie
    erreicht. Die Spurnummern-Regeln melden f09 und f16 in jeder abweichenden Eingabe."""
    for kennung in ("f09", "f16"):
        for art in C.ART_WAHL:
            daten = familie(art)
            programm = E.programm_von(X.REGELN[kennung])
            nummern = E.abweichende(programm, daten)
            assert P.spurpruefer(programm, daten.eingaben).gemeldet == 0
            regeln = P.spurregeln(programm, daten.eingaben)
            meldet = {i for i, x in enumerate(daten.eingaben)
                      if P.pruefe_spurregeln(x.cfg, x.trucks, x.failures, programm(x.cfg, x.trucks, x.failures)) is not None}
            assert set(nummern) == meldet and regeln.gemeldet == len(nummern)
    daten = familie("minuten", "kurz")
    programm = E.programm_von(X.REGELN["f22"])
    assert P.spurpruefer(programm, daten.eingaben).gemeldet == len(E.abweichende(programm, daten))


def test_absturz_zaehlt_als_abweichung_und_meldung():
    def stuerzt(ablauf, t):
        raise KeyError("x")

    programm = E.programm_von(M.REFERENZ.mit(kran_fertig=stuerzt))
    daten = familie("minuten")
    assert len(E.abweichende(programm, daten)) == 150
    assert P.spurpruefer(programm, daten.eingaben[:5]).meldung.startswith("Absturz")
    with pytest.raises(KeyError):                # das Gedächtnis gibt denselben Absturz wieder
        programm(daten.eingaben[0].cfg, daten.eingaben[0].trucks, daten.eingaben[0].failures)
