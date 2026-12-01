"""Zwei zweite Lesarten offener Stellen der ersten Beschreibung. Jede ersetzt genau eine Einheit des Referenzprogramms.

Beide Stellen hatte der zweite Entwickler vorab als offen benannt. Die Lesarten selbst wurden **nachträglich** gebaut, und zwar von
jemandem, der die Liste der eingebauten Fehler kannte. Nach Fassung 1 ist keine Seite „richtig“; Fassung 2 entscheidet für die Referenz.
"""

from collections import deque

from spr_simulator import REFERENZ


def lesart_a_waehle_blockierte(blockiert: list, spur_lkw: list, records: list, trucks) -> int:
    """Lesart A: Unter den am längsten blockierten (gleicher Blockierbeginn) rückt die kleinere Lkw-Nummer nach."""
    spur = min(blockiert, key=lambda s: (records[spur_lkw[s]]["gate_end"], spur_lkw[s]))
    blockiert.remove(spur)
    return spur


def lesart_b_puffer_einfuegen(puffer: deque, i: int, t: int, records: list, trucks) -> None:
    """Lesart B: Verlassen mehrere Lkw das Gate zum selben Zeitpunkt in den Puffer, steht ein Eiliger vor den Normalen."""
    stelle = len(puffer)
    while stelle and trucks[i][1] > trucks[puffer[stelle - 1]][1] and records[puffer[stelle - 1]]["gate_leave"] == t:
        stelle -= 1
    puffer.insert(stelle, i)


LESARTEN = {
    "referenz": REFERENZ,
    "A": REFERENZ.mit(waehle_blockierte=lesart_a_waehle_blockierte),
    "B": REFERENZ.mit(puffer_einfuegen=lesart_b_puffer_einfuegen),
}

# Je Lesart: (Nummer der Rückfrage, Wortlaut der Stelle in Fassung 1, andere Lesart, Entscheidung der Fassung 2)
TEXTE = {
    "A": (2, "„den bekommt der am längsten blockierte Lkw“",
          "Beginnen zwei Lkw zum selben Zeitpunkt zu blockieren, rückt zuerst der mit der kleineren **Lkw-Nummer** nach.",
          "Es rückt zuerst der aus der kleineren **Spur** nach (Reihenfolge der Behandlung)."),
    "B": (5, "„Er bedient in der Reihenfolge, in der die Lkw das Gate verlassen haben.“",
          "Gehen zwei Lkw zum selben Zeitpunkt in den Puffer, steht ein **eiliger** vorn.",
          "Es gilt die Reihenfolge der Behandlung (Spurnummer); am Kran gibt es keinen Vorrang."),
}
