"""Gemeinsame Hilfen: kurze Eingaben, an denen jede Einheit von Hand geprüft wird (DEMO-PLAYBOOK §1b).

Schreibweise: `ein(spuren, puffer, lkw, ausfaelle, w)` mit lkw als (Ankunft, eilig, Gate, Kran).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import spr_pruefungen as P  # noqa: E402
from spr_eingaben import Eingabe  # noqa: E402
from spr_simulator import REFERENZ, simulate  # noqa: E402


def ein(spuren, puffer, lkw, ausfaelle=(), w=0):
    return Eingabe({"lanes": spuren, "buffer": puffer, "warmup": w}, tuple(lkw), tuple(ausfaelle), 1.0)


def rechne(e, regeln=REFERENZ, beobachter=None):
    return simulate(e.cfg, e.trucks, e.failures, regeln, beobachter)


def zeilen(aus):
    """Je Lkw (Spur, gate_start, gate_end, gate_leave, crane_start, crane_end)."""
    return [tuple(r[f] for f in P.ALLE_FELDER) for r in aus["records"]]
