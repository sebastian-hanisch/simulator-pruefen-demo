"""Zufall: SplitMix64 blockweise mit numpy, je Zweck ein eigener Strom, die i-te Zahl eines Stroms hat immer denselben Platz.

`spr_rng.py` ist die unveränderte skalare Vorlage (`exact_log` mit `decimal`). Hier stehen dieselben Zahlen vektorisiert: SplitMix64 mit
`numpy.uint64` (bitgleich) und der Logarithmus nach dem Verfahren der Bibliothek fdlibm. Er benutzt nur Grundrechenarten und `frexp`;
diese sind nach IEEE 754 auf jeder Plattform gleich gerundet. `numpy.log` und `math.log` werden nicht benutzt. Abweichung von der
Vorlage: siehe tests/test_zufall.py (höchstens 1 ulp je Funktionswert).
"""

import numpy as np

from spr_rng import SplitMix64

_GAMMA = np.uint64(0x9E3779B97F4A7C15)
_M1 = np.uint64(0xBF58476D1CE4E5B9)
_M2 = np.uint64(0x94D049BB133111EB)


def strom_zustand(seed: int, zweck: int) -> int:
    """Startzustand des Stroms (Seed, Zweck): einmal durchmischt, damit sich benachbarte Seeds nicht überlappen."""
    return SplitMix64(int(seed) * 256 + zweck).next_u64()


def gleichverteilt(zustand: int, n: int) -> np.ndarray:
    """Die ersten n Zahlen in [0, 1) des Stroms mit diesem Startzustand: bitgleich zu n Aufrufen von `SplitMix64(zustand).random()`."""
    with np.errstate(over="ignore"):
        z = np.uint64(zustand) + _GAMMA * np.arange(1, n + 1, dtype=np.uint64)
        z = (z ^ (z >> np.uint64(30))) * _M1
        z = (z ^ (z >> np.uint64(27))) * _M2
        z = z ^ (z >> np.uint64(31))
    return (z >> np.uint64(11)).astype(np.float64) / float(1 << 53)


# ---------------------------------------------------------------------- Logarithmus aus Grundrechenarten (Verfahren nach fdlibm)

_LN2_HI = 6.93147180369123816490e-01
_LN2_LO = 1.90821492927058770002e-10
_LG = (6.666666666666735130e-01, 3.999999999940941908e-01, 2.857142874366239149e-01, 2.222219843214978396e-01,
       1.818357216161805012e-01, 1.531383769920937332e-01, 1.479819860511658591e-01)
_WURZEL_HALB = 0.7071067811865476


def vln(x: np.ndarray) -> np.ndarray:
    """Natürlicher Logarithmus für x > 0."""
    m, e = np.frexp(np.asarray(x, dtype=np.float64))
    klein = m < _WURZEL_HALB
    m = np.where(klein, 2.0 * m, m)
    k = (e - klein).astype(np.float64)
    f = m - 1.0
    s = f / (2.0 + f)
    z = s * s
    w = z * z
    t1 = w * (_LG[1] + w * (_LG[3] + w * _LG[5]))
    t2 = z * (_LG[0] + w * (_LG[2] + w * (_LG[4] + w * _LG[6])))
    r = t2 + t1
    hfsq = 0.5 * f * f
    return k * _LN2_HI - ((hfsq - (s * (hfsq + r) + k * _LN2_LO)) - f)


def exponentiell(u: np.ndarray, mittel: float) -> np.ndarray:
    """Exponentialverteilt mit dem angegebenen Mittel (Inversionsverfahren)."""
    return -vln(1.0 - u) * mittel


def ganze_ticks(werte: np.ndarray, mindestens: int = 0) -> np.ndarray:
    """Auf ganze Ticks gerundet (bei genau der Hälfte aufwärts), mindestens `mindestens`."""
    return np.maximum(np.floor(werte + 0.5).astype(np.int64), mindestens)


def ganzzahl_zwischen(u: np.ndarray, unten: int, oben: int) -> np.ndarray:
    """Gleichverteilte ganze Zahl von `unten` bis `oben` (beide eingeschlossen) aus Zahlen in [0, 1)."""
    return unten + np.floor(u * (oben - unten + 1)).astype(np.int64)
