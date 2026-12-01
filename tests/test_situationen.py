"""Jede der 19 Situationen: eine Eingabe, die sie erzeugt, und eine, die sie nicht erzeugt (damit eine Spalte voller Nullen nie ein
toter Zähler ist)."""

import pytest

import spr_eingaben as G
import spr_situationen as S
from conftest import ein

# Je Situation: (Eingabe mit, Eingabe ohne)
A = (0, 0, 2, 5)
PAARE = {
    # K = 0, zweiter Lkw muss warten / ein einziger Lkw
    "S01": (ein(1, 0, [A, (1, 0, 2, 5)]), ein(1, 1, [A, (1, 0, 2, 5)])),
    # K = 1, dritter Lkw findet den Platz belegt / K = 2
    "S02": (ein(1, 1, [(0, 0, 1, 10), (0, 0, 1, 1), (0, 0, 1, 1)]), ein(1, 2, [(0, 0, 1, 10), (0, 0, 1, 1), (0, 0, 1, 1)])),
    # zwei Spuren blockiert, wenn der Kran frei wird
    "S03": (ein(2, 0, [(0, 0, 1, 10), (0, 0, 2, 1), (0, 0, 3, 1)]), ein(2, 0, [(0, 0, 1, 10), (0, 0, 2, 1)])),
    # der länger blockierte normal, der spätere eilig / beide normal
    "S04": (ein(2, 0, [(0, 0, 1, 10), (0, 0, 2, 1), (1, 1, 3, 1)]), ein(2, 0, [(0, 0, 1, 10), (0, 0, 2, 1), (1, 0, 3, 1)])),
    "S05": (ein(1, 0, [A, (1, 0, 2, 5)]), ein(1, 1, [A, (1, 0, 2, 5)])),
    "S06": (ein(2, 5, [(0, 0, 2, 1), (0, 0, 2, 1)]), ein(2, 5, [(0, 0, 2, 1), (0, 0, 3, 1)])),
    # Kran fertig bei 6, zweite Abfertigung endet bei 6
    "S07": (ein(2, 5, [(0, 0, 1, 5), (0, 0, 6, 1)]), ein(2, 5, [(0, 0, 1, 5), (0, 0, 7, 1)])),
    # Ankunft bei 2, genau wenn die erste Abfertigung endet
    "S08": (ein(1, 5, [(0, 0, 2, 1), (2, 0, 1, 1)]), ein(1, 5, [(0, 0, 2, 1), (4, 0, 1, 1)])),
    "S09": (ein(2, 5, [(0, 0, 2, 1)]), ein(1, 5, [(0, 0, 2, 1)])),
    "S10": (ein(1, 5, [(0, 0, 9, 1), (1, 1, 1, 1), (1, 1, 1, 1)]), ein(1, 5, [(0, 0, 9, 1), (1, 1, 1, 1), (1, 0, 1, 1)])),
    "S11": (ein(1, 5, [(0, 0, 9, 1), (1, 1, 1, 1), (1, 0, 1, 1)]), ein(1, 5, [(0, 0, 9, 1), (1, 1, 1, 1), (1, 1, 1, 1)])),
    "S12": (ein(1, 0, [(0, 0, 1, 5)], [(2, 1)]), ein(1, 0, [(0, 0, 1, 5)], [(9, 1)])),
    "S13": (ein(1, 0, [(0, 0, 1, 5)], [(2, 1), (1, 1)]), ein(1, 0, [(0, 0, 1, 5)], [(2, 1), (5, 1)])),
    "S14": (ein(1, 0, [(0, 0, 1, 5)], [(5, 1)]), ein(1, 0, [(0, 0, 1, 5)], [(6, 1)])),
    # Leerlauf bis zum ersten Beginn bei 1 / kein Lkw wartet je auf den Kran ohne Leerlauf: Gate-Dauer 0 gibt es nicht,
    # deshalb ohne Ausfallliste
    "S15": (ein(1, 0, [(0, 0, 1, 2)], [(9, 1)]), ein(1, 0, [(0, 0, 1, 2)])),
    "S16": (ein(1, 5, [(0, 0, 1, 5), (0, 0, 1, 1)], [(2, 1)]), ein(1, 5, [(0, 0, 1, 5), (0, 0, 1, 1)], [(2, 1), (9, 1)])),
    "S17": (ein(1, 0, [A], w=1), ein(1, 0, [A])),
    # Kran lange belegt, im Puffer ein Normaler vor einem Eiligen
    "S18": (ein(2, 5, [(0, 0, 1, 20), (0, 0, 2, 1), (1, 1, 3, 1)]), ein(2, 5, [(0, 0, 1, 20), (0, 1, 2, 1), (1, 0, 3, 1)])),
    # Lkw 2 ist vor Lkw 1 am Gate fertig / in Nummernfolge
    "S19": (ein(2, 5, [(0, 0, 1, 20), (0, 0, 9, 1), (1, 0, 2, 1)]), ein(2, 5, [(0, 0, 1, 20), (0, 0, 2, 1), (1, 0, 9, 1)])),
}


def test_jede_situation_hat_ein_paar_von_hand():
    assert sorted(PAARE) == sorted(S.KENNUNGEN) and len(S.KENNUNGEN) == 19


@pytest.mark.parametrize("kennung", S.KENNUNGEN)
def test_situation_von_hand(kennung):
    mit, ohne = PAARE[kennung]
    assert kennung in S.situationen(mit)[0]
    assert kennung not in S.situationen(ohne)[0]


def test_beobachter_aendert_den_ablauf_nicht():
    from spr_simulator import simulate

    for i in range(40):
        e = G.ziehe("minuten", 4, i)
        assert S.situationen(e)[1] == simulate(e.cfg, e.trucks, e.failures)


def test_zaehlen_nie_und_verlauf():
    gesehen = [{"S01"}, {"S01", "S02"}, {"S02"}]
    z = S.zaehle(gesehen)
    assert z["S01"] == 2 and z["S02"] == 2 and z["S03"] == 0
    assert S.nie_erzeugt(z) == [k for k in S.KENNUNGEN if k not in ("S01", "S02")]
    assert S.erreicht_nach(gesehen) == [1, 2, 2]


def test_s01_und_s05_sagen_dasselbe():
    """Bei K = 0 geht jeder blockierte Lkw später direkt an den Kran: Die beiden Situationen kommen immer zusammen vor."""
    for art in ("fein", "minuten"):
        for e in G.familie(art, 150, 7):
            gesehen = S.situationen(e)[0]
            assert ("S01" in gesehen) == ("S05" in gesehen)
