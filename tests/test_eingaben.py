"""Eingaben: Voraussetzungen der Beschreibung, Verteilungsgrenzen, Reproduzierbarkeit, Kürzen, Handfälle."""

import pytest

import spr_constants as C
import spr_eingaben as G


@pytest.mark.parametrize("art", C.ART_WAHL)
def test_eingaben_erfuellen_die_voraussetzungen_der_beschreibung(art):
    for e in G.familie(art, 150, 7):
        assert e.cfg["lanes"] in C.SPUREN_WAHL and e.cfg["buffer"] in C.PUFFER_WAHL and e.cfg["warmup"] in C.EINSCHWING_WAHL
        assert len(e.trucks) == C.LKW_JE_EINGABE
        ankunft = [t[0] for t in e.trucks]
        assert ankunft == sorted(ankunft) and ankunft[0] >= 0
        assert all(t[1] in (0, 1) and t[2] >= 1 and t[3] >= 1 for t in e.trucks)
        assert len(e.failures) in (0, C.AUSFALL_EINTRAEGE) and all(a >= 1 and b >= 1 for a, b in e.failures)
        assert all(isinstance(v, int) for t in e.trucks for v in t)
        assert e.tick_min == G.TICK_MIN[art]


def test_ganze_minuten_bleiben_in_ihren_grenzen():
    for e in G.familie("minuten", 150, 7):
        abstaende = [b[0] - a[0] for a, b in zip(e.trucks, e.trucks[1:])]
        assert all(0 <= d <= 3 for d in abstaende)
        assert all(1 <= t[2] <= 2 + e.cfg["lanes"] and 1 <= t[3] <= 3 for t in e.trucks)
        assert all(2 <= a <= 9 and 1 <= b <= 4 for a, b in e.failures)


def test_beide_arten_haben_dieselben_anlagen():
    for a, b in zip(G.familie("fein", 80, 3), G.familie("minuten", 80, 3)):
        assert a.cfg == b.cfg and bool(a.failures) == bool(b.failures)
        assert [t[1] for t in a.trucks] == [t[1] for t in b.trucks]


def test_gleiche_eingabe_gleiches_ergebnis_und_unabhaengig_von_der_zahl():
    assert G.familie("fein", 50, 11) == G.familie("fein", 150, 11)[:50]
    assert G.familie("fein", 5, 11) != G.familie("fein", 5, 12)


def test_ungefaehr_drei_von_vier_mit_ausfallliste_und_ein_viertel_eilig():
    familie = G.familie("minuten", 500, 1)
    assert 0.68 < sum(bool(e.failures) for e in familie) / 500 < 0.82
    assert 0.23 < sum(t[1] for e in familie for t in e.trucks) / (500 * 60) < 0.27


def test_ausfallliste_kuerzen():
    voll = G.familie("minuten", 40, 7)
    kurz = G.familie("minuten", 40, 7, "kurz")
    for a, b in zip(voll, kurz):
        assert b.failures == a.failures[:2] and b.trucks == a.trucks and b.cfg == a.cfg


def test_handfaelle_sind_vier_und_unabhaengig_von_seed_und_liste():
    assert len(G.familie("hand", 4, 0)) == 4
    assert G.familie("hand", 4, 0, "voll") == G.familie("hand", 4, 5, "kurz")


def test_unbekannte_art():
    with pytest.raises(ValueError):
        G.ziehe("stunden", 0, 0)
