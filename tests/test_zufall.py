"""Zufall: die vektorisierte Fassung gegen die skalare Vorlage `spr_rng` (decimal), Ströme je Zweck."""

from pathlib import Path

import numpy as np
import pytest

import spr_eingaben as G
import spr_rng
import spr_zufall as F


def ulp_abstand(a, b):
    """Zahl der darstellbaren Gleitkommazahlen zwischen a und b (gleiches Vorzeichen vorausgesetzt)."""
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    assert np.all(np.signbit(a) == np.signbit(b))
    return np.abs(np.abs(a).view(np.int64) - np.abs(b).view(np.int64))


def test_splitmix64_startwerte():
    """Veröffentlichte erste Ausgabe von SplitMix64 mit Zustand 0."""
    assert spr_rng.SplitMix64(0).next_u64() == 0xE220A8397B1DCDAF


def test_spr_rng_ist_die_unveraenderte_vorlage():
    vorlage = Path(__file__).resolve().parents[2] / "sebastianhanisch-website" / "tools" / "templates" / "rng_splitmix64_exact.py"
    if not vorlage.is_file():
        pytest.skip("Vorlage liegt nur im Projektordner")
    kopie = (Path(__file__).resolve().parent.parent / "spr_rng.py").read_text(encoding="utf-8")
    assert kopie.replace("\r\n", "\n") == vorlage.read_text(encoding="utf-8").replace("\r\n", "\n")


@pytest.mark.parametrize("zustand", [0, 1, 35, 2**63 + 12345, 2**64 - 1])
def test_gleichverteilung_ist_bitgleich_zur_vorlage(zustand):
    ref = spr_rng.SplitMix64(zustand)
    assert F.gleichverteilt(zustand, 500).tolist() == [ref.random() for _ in range(500)]


def test_logarithmus_hoechstens_ein_ulp():
    x = 1.0 - F.gleichverteilt(7, 3000)
    x = np.concatenate([x, [1.0, 2.0**-53, 1.0 - 2.0**-53, 1e-12, 0.5, 0.75, 1.4142135623730951]])
    ref = np.array([spr_rng.exact_log(float(v)) for v in x])
    assert ulp_abstand(F.vln(x)[ref != 0], ref[ref != 0]).max() <= 1
    assert F.vln(np.array([1.0]))[0] == 0.0


def test_exponentielle_werte_gegen_die_vorlage():
    """Dieselbe Rechnung wie `expovariate(1)` der Vorlage, Abweichung höchstens 1 ulp (aus dem Logarithmus)."""
    zustand = F.strom_zustand(35, G.ANKUNFT)
    ref = spr_rng.SplitMix64(zustand)
    erwartet = np.array([ref.expovariate(1.0) for _ in range(2000)])
    assert ulp_abstand(F.exponentiell(F.gleichverteilt(zustand, 2000), 1.0), erwartet).max() <= 1


def test_feine_ticks_gleich_der_vorlage():
    """Auf ganze Ticks gerundet liefern Vorlage und vektorisierte Fassung dieselben Zahlen."""
    zustand = F.strom_zustand(7, G.KRAN)
    ref = spr_rng.SplitMix64(zustand)
    soll = F.ganze_ticks(np.array([ref.expovariate(1.0) for _ in range(1500)]) * 1_600_000.0, 1)
    ist = F.ganze_ticks(F.exponentiell(F.gleichverteilt(zustand, 1500), 1_600_000.0), 1)
    assert ist.tolist() == soll.tolist()


def test_ganze_ticks_und_mindestwert():
    assert F.ganze_ticks(np.array([0.0, 0.49, 0.5, 1.2, 1.5])).tolist() == [0, 0, 1, 1, 2]
    assert F.ganze_ticks(np.array([0.0, 0.2]), 1).tolist() == [1, 1]


def test_ganzzahl_zwischen_trifft_beide_raender():
    werte = F.ganzzahl_zwischen(F.gleichverteilt(3, 4000), 2, 9)
    assert werte.min() == 2 and werte.max() == 9 and sorted(set(werte.tolist())) == list(range(2, 10))


def test_stroeme_je_zweck_nummer_und_seed_verschieden():
    zustaende = [F.strom_zustand(G.eingabe_seed(s, n), z) for s in range(20) for n in range(20)
                 for z in (G.ANLAGE, G.ANKUNFT, G.KLASSE, G.GATE, G.KRAN, G.LAUFZEIT, G.REPARATUR, G.KUERZEN)]
    assert len(set(zustaende)) == len(zustaende)
