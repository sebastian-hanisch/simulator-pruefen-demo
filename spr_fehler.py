"""24 absichtlich eingebaute Fehler als Lehrinhalt, offen gelegt. Jeder ersetzt genau eine Einheit des Referenzprogramms.

Die Fehlerliste hat ein KI-Helfer geschrieben, der die Beschreibung, den ersten Simulator und eine Sammlung früher gefundener Fehler
sah, aber nicht die Prüfungen; sie ist hier auf die Einheiten dieser Demo übertragen. Sie ist fest und von Hand geschrieben: Die Demo
erzeugt keine Fehler und ist kein Prüfverfahren. Zählungen gelten nur für diese Liste. Ohne diese Datei läuft der Rest der Demo.
"""

from collections import deque
from dataclasses import dataclass

from spr_simulator import REFERENZ, Ausfalluhr


# ---------------------------------------------------------------------- Ausfälle


def f01_ausfall_trifft(rest_arbeit, uhr_rest):
    return rest_arbeit >= uhr_rest


def f07_rest_nach_ausfall(rest_arbeit, uhr_rest):
    return rest_arbeit


def f11_uhr_bei_beginn(uhr, leerlauf, failures):
    return uhr if uhr.rest is None else Ausfalluhr(uhr.nummer, max(uhr.rest - leerlauf, 0))


def f15_weitere_ausfaelle(schon):
    return schon == 0


def f17_uhr_bei_beginn(uhr, leerlauf, failures):
    return Ausfalluhr(uhr.nummer, failures[uhr.nummer][0] if uhr.nummer < len(failures) else None)


def f20_uhr_nach_arbeit(uhr, failures):
    if uhr.rest != 0:
        return uhr
    nummer = uhr.nummer + 1
    return Ausfalluhr(nummer, failures[nummer][0] if nummer < len(failures) else None)


def f22_ausfall_eintrag(nummer, failures):
    return failures[nummer % len(failures)] if failures else None


# ---------------------------------------------------------------------- Kennzahlen


def f02_reparaturzeit(eingetreten, failures):
    return sum(reparatur for _, reparatur in failures)


def f06_ausgewertete(records, w):
    return sorted(range(len(records)), key=lambda i: records[i]["crane_end"])[w:]


def f10_gate_wartezeit(r, truck):
    return r["gate_leave"] - truck[0] - truck[2]


def f14_beobachtungsdauer(makespan, trucks):
    return makespan - trucks[0][0]


def f19_blockierzeit(records, auswahl):
    return sum(records[i]["gate_leave"] - records[i]["gate_end"] for i in auswahl)


def f23_ausgewertete(records, w):
    return list(range(w + 1, len(records)))


# ---------------------------------------------------------------------- Reihenfolgen, Puffer, Blockieren


def f03_belege_nach_jedem_ereignis():
    return True


def f04_waehle_blockierte(blockiert, spur_lkw, records, trucks):
    spur = min(blockiert)
    blockiert.remove(spur)
    return spur


def f05_einreihen(eilige: deque, normale: deque, i, eilig):
    if eilig:
        eilige.appendleft(i)
    else:
        normale.append(i)


def f08_puffer_hat_platz(belegt, plaetze):
    return belegt < max(plaetze, 1)


def f09_gate_ordnung(spur, zaehler):
    return zaehler


def f12_kran_waehlt(puffer: deque, trucks):
    i = next((x for x in puffer if trucks[x][1]), puffer[0])
    puffer.remove(i)
    return i


def f13_kran_fertig(ablauf, t):
    """Wie `kran_fertig`, aber das Nachrücken wird geprüft, bevor der Kran einen Lkw aus dem Puffer nimmt."""
    ablauf.records[ablauf.kran_lkw]["crane_end"] = t
    ablauf.kran_lkw = None
    ablauf.kran_frei_seit = t
    ablauf.beobachter.kran_wird_frei(ablauf, t)
    if ablauf.puffer:
        if ablauf.blockiert and ablauf.regeln.puffer_hat_platz(len(ablauf.puffer), ablauf.plaetze):
            spur = ablauf.regeln.waehle_blockierte(ablauf.blockiert, ablauf.spur_lkw, ablauf.records, ablauf.trucks)
            i = ablauf.spur_lkw[spur]
            ablauf.verlasse_spur(spur, t)
            ablauf.regeln.puffer_einfuegen(ablauf.puffer, i, t, ablauf.records, ablauf.trucks)
        ablauf.kran_nimmt(ablauf.regeln.kran_waehlt(ablauf.puffer, ablauf.trucks), t)
    elif ablauf.blockiert:
        spur = ablauf.regeln.waehle_blockierte(ablauf.blockiert, ablauf.spur_lkw, ablauf.records, ablauf.trucks)
        i = ablauf.spur_lkw[spur]
        ablauf.verlasse_spur(spur, t)
        ablauf.kran_nimmt(i, t)


def f16_waehle_spur(freie):
    return freie[0]


def f18_puffer_hat_platz(belegt, plaetze):
    return belegt <= plaetze


def f21_kran_waehlt(puffer: deque, trucks):
    i = min(puffer)
    puffer.remove(i)
    return i


def f24_waehle_blockierte(blockiert, spur_lkw, records, trucks):
    spur = next((s for s in blockiert if trucks[spur_lkw[s]][1]), blockiert[0])
    blockiert.remove(spur)
    return spur


# ---------------------------------------------------------------------- die Liste


@dataclass(frozen=True)
class Fehler:
    kennung: str
    kategorie: str
    beschreibung: str
    stelle: str                  # Name der ersetzten Einheit in spr_simulator.py
    funktion: object
    braucht: tuple = ()          # Situationen: In jeder abweichenden Eingabe kam mindestens eine davon vor (leer: keine Bedingung)
    wirkt: str = ""              # in Worten: wann der Fehler überhaupt wirken kann


F = Fehler
LISTE = (
    F("f01", "Ausfälle", "Bei Gleichstand von Restarbeit und Zeit bis zum Ausfall trifft der Ausfall schon den laufenden Lkw.",
      "ausfall_trifft", f01_ausfall_trifft, ("S14",), "ein Ausfall wird genau mit einem Arbeitsende fällig"),
    F("f02", "Kennzahlen", "crane_down zählt die Reparaturzeiten aller Einträge der Liste, auch der nie eingetretenen.",
      "reparaturzeit", f02_reparaturzeit, (), "die Liste hat Einträge, die nie eintreten"),
    F("f03", "Gleichzeitige Ereignisse",
      "Freie Spuren werden nach jedem einzelnen Ereignis belegt statt nach allen Ereignissen des Zeitpunkts.",
      "belege_nach_jedem_ereignis", f03_belege_nach_jedem_ereignis, ("S06", "S07", "S08"),
      "zwei Ereignisse fallen auf denselben Zeitpunkt"),
    F("f04", "Blockieren und Puffer",
      "Beim Nachrücken wird die blockierte Spur mit der kleinsten Nummer gewählt statt des am längsten blockierten Lkw.",
      "waehle_blockierte", f04_waehle_blockierte, ("S03",), "beim Freiwerden des Krans sind mindestens 2 Spuren blockiert"),
    F("f05", "Vorrang und Reihenfolge",
      "Eilige werden vorn in ihre Schlange gestellt: Von mehreren wartenden Eiligen kommt der zuletzt angekommene zuerst.",
      "einreihen", f05_einreihen, ("S10",), "mindestens 2 Eilige warten zugleich"),
    F("f06", "Kennzahlen",
      "Die Einschwingzahl streicht die w zuerst am Kran fertigen Lkw statt der Lkw mit Nummer unter w.",
      "ausgewertete", f06_ausgewertete, ("S17",), "w ist größer als 0"),
    F("f07", "Ausfälle", "Nach der Reparatur wird die schon geleistete Arbeit nicht angerechnet.",
      "rest_nach_ausfall", f07_rest_nach_ausfall, ("S12",), "ein Ausfall unterbricht eine Arbeit"),
    F("f08", "Randfälle", "Bei K = 0 gibt es trotzdem einen Pufferplatz.",
      "puffer_hat_platz", f08_puffer_hat_platz, ("S01",), "bei K = 0 müsste ein Lkw blockieren"),
    F("f09", "Gleichzeitige Ereignisse",
      "Gleichzeitig endende Gate-Abfertigungen werden in der Reihenfolge ihres Einplanens statt nach Spurnummer behandelt.",
      "gate_ordnung", f09_gate_ordnung, ("S06",), "zwei Spuren enden zum selben Zeitpunkt"),
    F("f10", "Kennzahlen", "mean_gate_wait enthält die Blockierzeit.",
      "gate_wartezeit", f10_gate_wartezeit, ("S01", "S02"), "ein Lkw blockiert"),
    F("f11", "Ausfälle", "Die Ausfalluhr läuft auch weiter, während der Kran leer ist.",
      "uhr_bei_beginn", f11_uhr_bei_beginn, ("S15",), "der Kran war leer, während noch Ausfälle anstehen"),
    F("f12", "Vorrang und Reihenfolge", "Auch der Kran zieht eilige Lkw aus dem Puffer vor.",
      "kran_waehlt", f12_kran_waehlt, ("S18",), "im Puffer wartet ein Eiliger hinter einem Normalen"),
    F("f13", "Blockieren und Puffer",
      "Ob ein blockierter Lkw nachrücken kann, wird geprüft, bevor der Kran einen Lkw aus dem Puffer nimmt.",
      "kran_fertig", f13_kran_fertig, ("S02",), "ein Lkw blockiert vor vollem Puffer"),
    F("f14", "Kennzahlen", "mean_in_system wird über die Zeit ab der ersten Ankunft statt ab 0 gemittelt.",
      "beobachtungsdauer", f14_beobachtungsdauer, (), "die erste Ankunft liegt nach 0"),
    F("f15", "Ausfälle", "Je Arbeit wird höchstens ein Ausfall behandelt; ein weiterer fälliger trifft erst den nächsten Beginn.",
      "weitere_ausfaelle", f15_weitere_ausfaelle, ("S13",), "2 Ausfälle fallen in dieselbe Arbeit"),
    F("f16", "Vorrang und Reihenfolge",
      "Von mehreren freien Spuren wird die am längsten freie statt der mit der kleinsten Nummer belegt.",
      "waehle_spur", f16_waehle_spur, ("S09",), "beim Belegen sind mindestens 2 Spuren frei"),
    F("f17", "Ausfälle", "Die Ausfalluhr beginnt bei jedem Lkw von vorn.",
      "uhr_bei_beginn", f17_uhr_bei_beginn, (), "es gibt eine Ausfallliste"),
    F("f18", "Blockieren und Puffer", "Der Puffer nimmt einen Lkw mehr als K auf.",
      "puffer_hat_platz", f18_puffer_hat_platz, ("S01", "S02"), "ein Lkw müsste blockieren"),
    F("f19", "Kennzahlen", "blocked_share zählt nur die Blockierzeiten der Lkw ab Nummer w.",
      "blockierzeit", f19_blockierzeit, ("S17",), "w ist größer als 0 und einer der ersten w Lkw blockiert"),
    F("f20", "Randfälle", "Ein Ausfall, der genau mit einem Arbeitsende fällig wird, entfällt ohne Reparatur.",
      "uhr_nach_arbeit", f20_uhr_nach_arbeit, ("S14",), "ein Ausfall wird genau mit einem Arbeitsende fällig"),
    F("f21", "Vorrang und Reihenfolge",
      "Der Kran nimmt aus dem Puffer die kleinste Lkw-Nummer statt den, der das Gate zuerst verlassen hat.",
      "kran_waehlt", f21_kran_waehlt, ("S19",), "die Reihenfolge im Puffer weicht von der Lkw-Nummer ab"),
    F("f22", "Randfälle", "Ist die Ausfallliste aufgebraucht, beginnt sie wieder von vorn.",
      "ausfall_eintrag", f22_ausfall_eintrag, ("S16",), "die Ausfallliste ist aufgebraucht, und der Kran arbeitet weiter"),
    F("f23", "Kennzahlen", "Die Einschwingzahl streicht einen Lkw zu viel.",
      "ausgewertete", f23_ausgewertete, (), "es gibt Lkw ab Nummer w (hier immer)"),
    F("f24", "Blockieren und Puffer", "Beim Nachrücken werden eilige blockierte Lkw den länger blockierten normalen vorgezogen.",
      "waehle_blockierte", f24_waehle_blockierte, ("S04",),
      "ein später blockierter Eiliger wartet hinter einem länger blockierten Normalen"),
)
del F

NACH_KENNUNG = {f.kennung: f for f in LISTE}
REGELN = {f.kennung: REFERENZ.mit(**{f.stelle: f.funktion}) for f in LISTE}
