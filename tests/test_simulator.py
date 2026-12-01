"""Jede Einheit des Simulators an einer von Hand gerechneten Mini-Instanz, dazu die vier Handfälle."""

from collections import deque

import pytest

import spr_eingaben as G
import spr_pruefungen as P
import spr_simulator as M
from conftest import ein, rechne, zeilen


def test_waehle_lkw_eilige_zuerst_dann_reihenfolge():
    eilige, normale = deque(), deque()
    for i, u in ((0, 0), (1, 1), (2, 0), (3, 1)):
        M.einreihen(eilige, normale, i, u)
    assert [M.waehle_lkw(eilige, normale) for _ in range(4)] == [1, 3, 0, 2]


def test_waehle_spur_nimmt_die_kleinste_nummer_auch_wenn_eine_andere_laenger_frei_ist():
    assert M.waehle_spur([2, 0, 1]) == 0 and M.waehle_spur([3, 1]) == 1


def test_gate_ordnung_nach_spur():
    assert M.gate_ordnung(2, 7) == 2


@pytest.mark.parametrize("kran_frei,belegt,platz,erwartet", [
    (True, 0, True, "kran"), (True, 0, False, "kran"),          # auch bei K = 0 direkt
    (False, 0, True, "puffer"), (False, 3, False, "blockiert"), (True, 1, True, "puffer"),
])
def test_nach_dem_gate(kran_frei, belegt, platz, erwartet):
    assert M.nach_dem_gate(kran_frei, belegt, platz) == erwartet


def test_puffer_hat_platz():
    assert M.puffer_hat_platz(0, 1) and not M.puffer_hat_platz(1, 1) and not M.puffer_hat_platz(0, 0)


def test_blockieren_ohne_puffer_und_nachruecken_direkt_an_den_kran():
    """K = 0: Lkw 1 blockiert ab 4 und geht bei 7 direkt an den Kran."""
    aus = rechne(ein(1, 0, [(0, 0, 2, 5), (1, 0, 2, 5)]))
    assert zeilen(aus) == [(0, 0, 2, 2, 2, 7), (0, 2, 4, 7, 7, 12)]


def test_am_laengsten_blockierter_rueckt_nach_gleichstand_nach_spurnummer():
    """K = 1. Lkw 0 geht bei 1 an den Kran (bis 11), Lkw 1 in den Puffer; Lkw 2 (Spur 2) und Lkw 3 (Spur 0, ab 1) blockieren
    beide ab 3. Bei 11 rückt zuerst die kleinere Spur nach: Lkw 3 in Spur 0, obwohl Lkw 2 die kleinere Nummer hat."""
    e = ein(3, 1, [(0, 0, 1, 10), (0, 0, 2, 1), (0, 0, 3, 1), (0, 0, 2, 1)])
    z = zeilen(rechne(e))
    assert z[3][0] == 0 and z[2][0] == 2 and z[3][2] == z[2][2] == 3
    assert z[3][3] == 11 and z[2][3] == 12


def test_kran_bedient_in_der_reihenfolge_des_gate_verlassens_ohne_vorrang():
    e = ein(2, 5, [(0, 0, 1, 10), (0, 0, 3, 2), (1, 1, 4, 2)])
    z = zeilen(rechne(e))
    # Lkw 1 (normal) ist bei 3, der eilige Lkw 2 bei 5 am Puffer; der Kran wird bei 11 frei
    assert (z[1][4], z[2][4]) == (11, 13)


def test_ausfalluhr_nur_bei_arbeit_und_fortsetzen():
    """Ausfall nach 3 Minuten Arbeit, Reparatur 2; Leerlauf zwischen den Lkw zählt nicht."""
    e = ein(1, 0, [(0, 0, 1, 2), (20, 0, 1, 4)], [(3, 2)])
    assert zeilen(rechne(e)) == [(0, 0, 1, 1, 1, 3), (0, 20, 21, 21, 21, 27)]


def test_ausfall_genau_am_arbeitsende_trifft_den_naechsten_beginn():
    e = ein(1, 5, [(0, 0, 1, 3), (0, 0, 1, 2)], [(3, 5)])
    aus = rechne(e)
    assert [r["crane_end"] for r in aus["records"]] == [4, 11]
    assert aus["records"][1]["crane_start"] == 4 and aus["kpi"]["crane_down"] == 5


def test_zwei_ausfaelle_in_einer_arbeit_und_liste_aufgebraucht():
    e = ein(1, 0, [(0, 0, 1, 10)], [(3, 2), (4, 1)])
    uhr = M.uhr_start(e.failures, M.REFERENZ)
    ende, danach, reparaturen = M.kranzeit_mit_ausfaellen(uhr, 10, 1, e.failures, M.REFERENZ)
    assert (ende, reparaturen) == (14, [(4, 2), (10, 1)]) and danach == M.Ausfalluhr(2, None)


def test_ausfall_einheiten():
    assert M.ausfall_trifft(4, 3) and not M.ausfall_trifft(3, 3)
    assert M.rest_nach_ausfall(7, 3) == 4 and M.weitere_ausfaelle(5)
    assert M.ausfall_eintrag(1, ((1, 2),)) is None and M.ausfall_eintrag(0, ((1, 2),)) == (1, 2)
    uhr = M.Ausfalluhr(0, 3)
    assert M.uhr_bei_beginn(uhr, 100, ()) == uhr and M.uhr_nach_arbeit(M.Ausfalluhr(1, 0), ()) == M.Ausfalluhr(1, 0)


def test_gleichzeitig_kran_vor_gate_vor_ankunft_und_belegen_danach():
    """Bei 4 endet Lkw 0 am Kran und Lkw 1 am Gate (Spur 0); der eilige Lkw 3 kommt bei 4 an und bekommt Spur 0 noch vor
    dem früheren normalen Lkw 2."""
    e = ein(1, 0, [(0, 0, 1, 3), (1, 0, 3, 1), (2, 0, 1, 1), (4, 1, 1, 1)])
    z = zeilen(rechne(e))
    assert z[0][5] == 4 and z[1][2] == 4 and z[1][3] == 4 and z[1][4] == 4       # Kran vor Gate: direkt an den Kran
    assert z[3][1] == 4 and z[2][1] > 4


def test_kennzahlen_von_hand():
    """Handfall „Blockieren ohne Puffer“: mean_in_system = (7 + 11 + 15) / 17."""
    h = G.HANDFAELLE[0]
    aus = M.simulate(h["cfg"], h["trucks"], h["failures"])
    assert aus["kpi"]["mean_in_system"] == 33 / 17 and aus["kpi"]["blocked_share"] == 6 / 17
    assert aus["kpi"]["mean_gate_wait"] == 2.0 and aus["kpi"]["mean_total"] == 11.0


def test_einschwingzahl_wirkt_nur_auf_die_beiden_mittel():
    a = rechne(ein(1, 0, [(0, 0, 2, 5), (1, 0, 2, 5)]))
    b = rechne(ein(1, 0, [(0, 0, 2, 5), (1, 0, 2, 5)], w=1))
    assert a["records"] == b["records"]
    assert b["kpi"]["mean_gate_wait"] == 1.0 and a["kpi"]["mean_gate_wait"] == 0.5
    for k in ("makespan", "blocked_share", "crane_down", "mean_in_system"):
        assert a["kpi"][k] == b["kpi"][k]


@pytest.mark.parametrize("fall", G.HANDFAELLE, ids=lambda h: h["name"])
def test_handfall(fall):
    assert P.pruefe_handfall(M.simulate, fall) is None


def test_ohne_beobachter_und_mit_beobachter_gleich():
    e = G.ziehe("minuten", 3, 5)
    assert rechne(e) == rechne(e, beobachter=M.Beobachter())


def test_regeln_mit_ersetzt_genau_eine_einheit():
    neu = M.REFERENZ.mit(waehle_spur=max)
    unterschiede = [f for f in M.Regeln.__dataclass_fields__ if getattr(neu, f) is not getattr(M.REFERENZ, f)]
    assert unterschiede == ["waehle_spur"]
