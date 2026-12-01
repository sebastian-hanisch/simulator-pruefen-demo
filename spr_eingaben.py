"""Eingaben: zufällige Eingaben zweier Arten, die vier Handfälle und die Umformung „Ausfallliste kürzen“.

Eine Eingabe ist `(cfg, trucks, failures)` wie in der Beschreibung. Alle Zeiten sind ganze Ticks. In der Art „feine Ticks“ ist ein Tick
0,000001 min, in der Art „ganze Minuten“ 1 min. Beide Arten lesen dieselben Zufallszahlen: je Eingabe und Zweck ein eigener Strom, die
i-te Zahl eines Stroms gehört zum Lkw i bzw. zum Ausfall i.
"""

from typing import NamedTuple

import numpy as np

import spr_constants as C
import spr_zufall as F


class Eingabe(NamedTuple):
    cfg: dict
    trucks: tuple          # (arrival, urgent, gate, crane)
    failures: tuple        # (uptime, repair)
    tick_min: float        # Länge eines Ticks in Minuten (nur für die Anzeige)


# Zwecke: je Zweck ein eigener Strom. Eine neue Verwendung bekommt eine neue Nummer, nie einen schon benutzten Strom.
ANLAGE, ANKUNFT, KLASSE, GATE, KRAN, LAUFZEIT, REPARATUR, KUERZEN = range(1, 9)
FORMEL_BASIS = 20          # Formel-Spezialfälle: Zwecke ab hier, siehe spr_pruefungen.py

FEIN, MINUTEN = "fein", "minuten"
TICK_MIN = {FEIN: 1e-6, MINUTEN: 1.0}
TICKS_JE_MIN_FEIN = 1_000_000


def eingabe_seed(familie_seed: int, nummer: int) -> int:
    """Eigener Seed je (Zufalls-Seed der Familie, Nummer der Eingabe); Nummern bleiben unter 100 000."""
    return int(familie_seed) * 100_000 + int(nummer)


def _strom(seed: int, nummer: int, zweck: int, n: int) -> np.ndarray:
    return F.gleichverteilt(F.strom_zustand(eingabe_seed(seed, nummer), zweck), n)


def ziehe_anlage(seed: int, nummer: int) -> tuple[dict, bool]:
    """Spurzahl, Pufferplätze, Einschwingzahl und ob es eine Ausfallliste gibt (in beiden Arten dieselbe Anlage)."""
    u = _strom(seed, nummer, ANLAGE, 4)
    cfg = {"lanes": C.SPUREN_WAHL[int(u[0] * len(C.SPUREN_WAHL))],
           "buffer": C.PUFFER_WAHL[int(u[1] * len(C.PUFFER_WAHL))],
           "warmup": C.EINSCHWING_WAHL[int(u[2] * len(C.EINSCHWING_WAHL))]}
    return cfg, bool(u[3] < C.ANTEIL_MIT_AUSFAELLEN)


def ziehe(art: str, seed: int, nummer: int, n_lkw: int = C.LKW_JE_EINGABE, n_ausfaelle: int = C.AUSFALL_EINTRAEGE) -> Eingabe:
    """Die Eingabe mit dieser Nummer aus der Familie (Art, Zufalls-Seed)."""
    cfg, mit_ausfaellen = ziehe_anlage(seed, nummer)
    lanes = cfg["lanes"]
    u_an = _strom(seed, nummer, ANKUNFT, n_lkw)
    eilig = (_strom(seed, nummer, KLASSE, n_lkw) < C.ANTEIL_EILIG).astype(np.int64)
    u_gate = _strom(seed, nummer, GATE, n_lkw)
    u_kran = _strom(seed, nummer, KRAN, n_lkw)
    u_lauf = _strom(seed, nummer, LAUFZEIT, n_ausfaelle)
    u_rep = _strom(seed, nummer, REPARATUR, n_ausfaelle)
    if art == FEIN:
        m = TICKS_JE_MIN_FEIN
        ankunft = np.cumsum(F.ganze_ticks(F.exponentiell(u_an, C.FEIN_ABSTAND_MIN * m)))
        gate = F.ganze_ticks(F.exponentiell(u_gate, C.FEIN_GATE_JE_SPUR_MIN * lanes * m), 1)
        kran = F.ganze_ticks(F.exponentiell(u_kran, C.FEIN_KRAN_MIN * m), 1)
        lauf = F.ganze_ticks(F.exponentiell(u_lauf, C.FEIN_LAUFZEIT_MIN * m), 1)
        rep = F.ganze_ticks(F.exponentiell(u_rep, C.FEIN_REPARATUR_MIN * m), 1)
    elif art == MINUTEN:
        ankunft = np.cumsum(F.ganzzahl_zwischen(u_an, *C.MIN_ABSTAND))
        gate = F.ganzzahl_zwischen(u_gate, C.MIN_GATE_AB, C.MIN_GATE_AB + 1 + lanes)
        kran = F.ganzzahl_zwischen(u_kran, *C.MIN_KRAN)
        lauf = F.ganzzahl_zwischen(u_lauf, *C.MIN_LAUFZEIT)
        rep = F.ganzzahl_zwischen(u_rep, *C.MIN_REPARATUR)
    else:
        raise ValueError(f"unbekannte Eingabeart: {art}")
    trucks = tuple(zip(ankunft.tolist(), eilig.tolist(), gate.tolist(), kran.tolist()))
    failures = tuple(zip(lauf.tolist(), rep.tolist())) if mit_ausfaellen else ()
    return Eingabe(cfg, trucks, failures, TICK_MIN[art])


def kuerze_liste(e: Eingabe, eintraege: int) -> Eingabe:
    """Die Ausfallliste auf die ersten `eintraege` Einträge kürzen."""
    return e._replace(failures=e.failures[:eintraege])


# Die vier Handfälle: von Hand gerechnet, in ganzen Minuten. "zeiten" je Lkw: (gate_start, gate_end, gate_leave, crane_start, crane_end).
HANDFAELLE = (
    {"name": "Blockieren ohne Puffer",
     "cfg": {"lanes": 1, "buffer": 0, "warmup": 0},
     "trucks": ((0, 0, 2, 5), (1, 0, 2, 5), (2, 0, 2, 5)), "failures": (),
     "zeiten": ((0, 2, 2, 2, 7), (2, 4, 7, 7, 12), (7, 9, 12, 12, 17)),
     "kpi": {"makespan": 17, "mean_gate_wait": 2.0, "mean_total": 11.0, "blocked_share": 6 / 17, "crane_down": 0,
             "mean_in_system": 33 / 17}},
    {"name": "Vorrang",
     "cfg": {"lanes": 1, "buffer": 10, "warmup": 0},
     "trucks": ((0, 0, 3, 1), (1, 0, 2, 1), (2, 1, 2, 1)), "failures": (),
     "zeiten": ((0, 3, 3, 3, 4), (5, 7, 7, 7, 8), (3, 5, 5, 5, 6)), "kpi": None},
    {"name": "Ausfall, fortsetzen",
     "cfg": {"lanes": 1, "buffer": 10, "warmup": 0},
     "trucks": ((0, 0, 1, 4), (0, 0, 1, 4)), "failures": ((3, 2), (10, 1)),
     "zeiten": ((0, 1, 1, 1, 7), (1, 2, 2, 7, 11)), "kpi": {"crane_down": 2, "mean_total": 9.0}},
    {"name": "Puffer voll, Nachrücken",
     "cfg": {"lanes": 2, "buffer": 1, "warmup": 0},
     "trucks": ((0, 0, 1, 10), (0, 0, 2, 1), (0, 0, 3, 1)), "failures": (),
     "zeiten": ((0, 1, 1, 1, 11), (0, 2, 2, 11, 12), (1, 4, 11, 12, 13)), "kpi": None},
)


def handfall_eingaben() -> tuple:
    return tuple(Eingabe(dict(h["cfg"]), h["trucks"], h["failures"], 1.0) for h in HANDFAELLE)


def familie(art: str, anzahl: int, seed: int, liste: str = "voll") -> tuple:
    """Die ganze Eingabefamilie. `art` "hand" sind die vier Handfälle (Anzahl, Seed und Listenlänge wirken dort nicht)."""
    if art == "hand":
        return handfall_eingaben()
    eingaben = tuple(ziehe(art, seed, i) for i in range(anzahl))
    if liste == "kurz":
        eingaben = tuple(kuerze_liste(e, C.AUSFALL_KURZ) for e in eingaben)
    return eingaben
