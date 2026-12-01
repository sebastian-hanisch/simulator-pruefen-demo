"""19 Situationen aus den Regeln der Beschreibung und ein Beobachter, der mitzählt, welche in einem Lauf vorkommen.

Die Liste entstand **nachträglich**: Wer sie schrieb, kannte die Liste der eingebauten Fehler. Sie ist grob und nicht vollständig.
Gezählt wird am Lauf des Referenzprogramms; der Beobachter ändert den Ablauf nicht. Jede Situation hat eine eigene kleine Merkmalsfunktion.
"""

from collections import Counter

from spr_simulator import ANKUNFT, GATE_ENDE, KRAN_FERTIG, Beobachter, simulate

# (Kennung, Gruppe, Beschreibung)
SITUATIONEN = (
    ("S01", "Blockieren", "Blockieren bei K = 0"),
    ("S02", "Blockieren", "Blockieren bei vollem Puffer (K mindestens 1)"),
    ("S03", "Blockieren", "Der Kran wird frei, während 2 oder mehr Spuren blockiert sind"),
    ("S04", "Blockieren", "dabei ist der am längsten blockierte Lkw normal und ein später blockierter eilig"),
    ("S05", "Blockieren", "K = 0: Ein blockierter Lkw geht direkt an den Kran"),
    ("S06", "Gleichzeitig", "2 oder mehr Spuren enden zum selben Zeitpunkt"),
    ("S07", "Gleichzeitig", "Kran und eine Spur enden zum selben Zeitpunkt"),
    ("S08", "Gleichzeitig", "Eine Ankunft fällt auf das Ende am Kran oder an einer Spur"),
    ("S09", "Belegen", "Beim Belegen sind 2 oder mehr Spuren frei (und jemand wartet)"),
    ("S10", "Belegen", "Beim Belegen warten 2 oder mehr Eilige"),
    ("S11", "Belegen", "Beim Belegen warten Eilige und Normale"),
    ("S12", "Ausfälle", "Ein Ausfall unterbricht eine Arbeit am Kran"),
    ("S13", "Ausfälle", "2 oder mehr Ausfälle treffen dieselbe Arbeit"),
    ("S14", "Ausfälle", "Der nächste Ausfall wird genau mit dem Arbeitsende fällig"),
    ("S15", "Ausfälle", "Vor einem Beginn war der Kran leer, und es stehen noch Ausfälle an"),
    ("S16", "Ausfälle", "Die Ausfallliste ist aufgebraucht, und ein weiterer Kranbeginn folgt"),
    ("S17", "Kennzahlen", "Einschwingzahl w größer als 0"),
    ("S18", "Puffer", "Im Puffer wartet ein Eiliger hinter einem Normalen"),
    ("S19", "Puffer", "Die Reihenfolge im Puffer weicht von der Lkw-Nummer ab"),
)
KENNUNGEN = tuple(s[0] for s in SITUATIONEN)
NAME = {k: n for k, _, n in SITUATIONEN}
GRUPPE = {k: g for k, g, _ in SITUATIONEN}


def gate_enden_zugleich(arten: list) -> bool:
    return arten.count(GATE_ENDE) >= 2


def kran_und_spur_zugleich(arten: list) -> bool:
    return KRAN_FERTIG in arten and GATE_ENDE in arten


def ankunft_mit_einem_ende(arten: list) -> bool:
    return ANKUNFT in arten and (KRAN_FERTIG in arten or GATE_ENDE in arten)


def spaeterer_eiliger_hinter_normalem(blockiert: list, spur_lkw: list, trucks) -> bool:
    erster = trucks[spur_lkw[blockiert[0]]][1]
    return not erster and any(trucks[spur_lkw[s]][1] for s in blockiert[1:])


def eiliger_hinter_normalem(puffer, trucks) -> bool:
    gesehen_normal = False
    for i in puffer:
        if not trucks[i][1]:
            gesehen_normal = True
        elif gesehen_normal:
            return True
    return False


def folge_weicht_von_nummern_ab(puffer) -> bool:
    return list(puffer) != sorted(puffer)


class SituationsBeobachter(Beobachter):
    """Sammelt die Kennungen der Situationen, die in diesem Lauf mindestens einmal vorkommen."""

    def __init__(self, cfg):
        self.gesehen = set()
        if cfg["warmup"] > 0:
            self.gesehen.add("S17")

    def zeitpunkt(self, ablauf, t, arten):
        if gate_enden_zugleich(arten):
            self.gesehen.add("S06")
        if kran_und_spur_zugleich(arten):
            self.gesehen.add("S07")
        if ankunft_mit_einem_ende(arten):
            self.gesehen.add("S08")

    def belegen(self, ablauf, t):
        frei = len(ablauf.zuletzt_frei)
        if frei >= 2:
            self.gesehen.add("S09")
        if frei >= 1:
            if len(ablauf.eilige) >= 2:
                self.gesehen.add("S10")
            if ablauf.eilige and ablauf.normale:
                self.gesehen.add("S11")

    def blockiert_neu(self, ablauf, t):
        self.gesehen.add("S01" if ablauf.plaetze == 0 else "S02")

    def kran_wird_frei(self, ablauf, t):
        if len(ablauf.blockiert) >= 2:
            self.gesehen.add("S03")
            if spaeterer_eiliger_hinter_normalem(ablauf.blockiert, ablauf.spur_lkw, ablauf.trucks):
                self.gesehen.add("S04")
        if ablauf.puffer:
            if eiliger_hinter_normalem(ablauf.puffer, ablauf.trucks):
                self.gesehen.add("S18")
            if folge_weicht_von_nummern_ab(ablauf.puffer):
                self.gesehen.add("S19")

    def direkt_nach_blockieren(self, ablauf, t):
        self.gesehen.add("S05")

    def kran_beginn(self, ablauf, i, t, uhr_davor, uhr_danach, reparaturen):
        if ablauf.failures and t > ablauf.kran_frei_seit and uhr_davor.rest is not None:
            self.gesehen.add("S15")
        if ablauf.failures and uhr_davor.rest is None:
            self.gesehen.add("S16")
        if reparaturen:
            self.gesehen.add("S12")
        if len(reparaturen) >= 2:
            self.gesehen.add("S13")
        if uhr_danach.rest == 0:
            self.gesehen.add("S14")


def situationen(eingabe) -> tuple[frozenset, dict]:
    """Welche Situationen kommen im Lauf des Referenzprogramms auf dieser Eingabe vor? Dazu die Ausgabe des Laufs."""
    beobachter = SituationsBeobachter(eingabe.cfg)
    ausgabe = simulate(eingabe.cfg, eingabe.trucks, eingabe.failures, beobachter=beobachter)
    return frozenset(beobachter.gesehen), ausgabe


def zaehle(gesehen_je_eingabe: list) -> dict:
    """Je Situation: in wie vielen Eingaben sie mindestens einmal vorkommt."""
    zaehler = Counter(k for gesehen in gesehen_je_eingabe for k in gesehen)
    return {k: zaehler.get(k, 0) for k in KENNUNGEN}


def nie_erzeugt(zaehlung: dict) -> list:
    return [k for k in KENNUNGEN if zaehlung[k] == 0]


def erreicht_nach(gesehen_je_eingabe: list) -> list:
    """Nach den ersten m Eingaben (m = 1, 2, …): wie viele verschiedene Situationen schon vorkamen."""
    bisher, verlauf = set(), []
    for gesehen in gesehen_je_eingabe:
        bisher |= gesehen
        verlauf.append(len(bisher))
    return verlauf
