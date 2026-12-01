"""Gleiche Ergebnisse in zwei Prozessen mit verschiedener Hash-Reihenfolge."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = (
    "import sys; sys.path.insert(0, sys.argv[1]); import spr_evaluation as E; "
    "a = E.analyse(E.Einstellung('minuten', 50, lesart='A', pruef=('spur','regeln','bez','zweit'))); "
    "print(a.abweichend); print(a.daten.zaehlung); print({k: (b.gemeldet, b.erste, b.meldung) for k, b in a.befunde.items()}); "
    "print(sorted(a.daten.nie))"
)


def test_gleiche_ausgabe_mit_verschiedenem_hash_seed():
    ausgaben = []
    for seed in ("1", "2"):
        umgebung = dict(os.environ, PYTHONHASHSEED=seed)
        lauf = subprocess.run([sys.executable, "-X", "utf8", "-c", CODE, str(ROOT)], capture_output=True, text=True,
                              timeout=200, env=umgebung, stdin=subprocess.DEVNULL, encoding="utf-8")
        assert lauf.returncode == 0, lauf.stderr
        ausgaben.append(lauf.stdout)
    assert ausgaben[0] == ausgaben[1]
