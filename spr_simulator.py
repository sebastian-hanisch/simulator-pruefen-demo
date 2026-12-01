"""Der geprüfte Simulator (Referenz) zur Beschreibung Fassung 2: Ereignisliste in ganzen Ticks.

Jede Regel ist eine eigene Funktion; `Regeln` bündelt die austauschbaren Einheiten. Ein abweichendes Programm (eine andere Lesart
einer offenen Stelle oder ein eingebauter Fehler) ersetzt genau eine dieser Einheiten, ohne `if`-Zweig im Ablauf. Ein `Beobachter`
bekommt Meldungen über den Ablauf, ändert ihn aber nicht.
"""

import heapq
from collections import deque
from dataclasses import dataclass, replace

KRAN_FERTIG, GATE_ENDE, ANKUNFT = 0, 1, 2          # Rang bei gleichem Zeitpunkt
FELDER = ("gate_lane", "gate_start", "gate_end", "gate_leave", "crane_start", "crane_end")


# ---------------------------------------------------------------------- Gate


def einreihen(eilige: deque, normale: deque, i: int, eilig: int) -> None:
    """Ankunft: hinten in die Schlange der eigenen Klasse."""
    (eilige if eilig else normale).append(i)


def waehle_lkw(eilige: deque, normale: deque) -> int:
    """Eilige vor Normalen, innerhalb der Klasse der zuerst Eingereihte (Ankunft, dann Nummer)."""
    return eilige.popleft() if eilige else normale.popleft()


def waehle_spur(freie: list) -> int:
    """Die freie Spur mit der kleinsten Nummer (`freie` steht in der Reihenfolge, in der die Spuren frei wurden)."""
    return min(freie)


def gate_ordnung(spur: int, zaehler: int) -> int:
    """Ordnung gleichzeitiger Gate-Enden: nach der Spurnummer (`zaehler`: Reihenfolge des Einplanens)."""
    return spur


def belege_nach_jedem_ereignis() -> bool:
    """Freie Spuren werden erst belegt, wenn alle Ereignisse eines Zeitpunkts behandelt sind."""
    return False


def nach_dem_gate(kran_frei: bool, puffer_belegt: int, platz_frei: bool) -> str:
    """Direkt an den freien Kran (nur bei leerem Puffer), sonst Pufferplatz, sonst blockieren."""
    if kran_frei and puffer_belegt == 0:
        return "kran"
    return "puffer" if platz_frei else "blockiert"


def puffer_hat_platz(belegt: int, plaetze: int) -> bool:
    return belegt < plaetze


def puffer_einfuegen(puffer: deque, i: int, t: int, records: list, trucks) -> None:
    """Wer das Gate verlässt, stellt sich hinten in den Puffer (gleichzeitige in der Reihenfolge der Behandlung)."""
    puffer.append(i)


# ---------------------------------------------------------------------- Kran und Puffer


def kran_waehlt(puffer: deque, trucks) -> int:
    """Der Kran nimmt den vordersten Lkw aus dem Puffer."""
    return puffer.popleft()


def waehle_blockierte(blockiert: list, spur_lkw: list, records: list, trucks) -> int:
    """Der am längsten blockierte Lkw rückt nach; `blockiert` steht in der Reihenfolge des Blockierens (Behandlungsfolge)."""
    return blockiert.pop(0)


def kran_fertig(ablauf, t: int) -> None:
    """Der Kran wird frei: vordersten aus dem Puffer nehmen, dann den am längsten blockierten Lkw nachrücken lassen (bei K = 0 direkt)."""
    ablauf.records[ablauf.kran_lkw]["crane_end"] = t
    ablauf.kran_lkw = None
    ablauf.kran_frei_seit = t
    ablauf.beobachter.kran_wird_frei(ablauf, t)
    if ablauf.puffer:
        ablauf.kran_nimmt(ablauf.regeln.kran_waehlt(ablauf.puffer, ablauf.trucks), t)
        if ablauf.blockiert:
            spur = ablauf.regeln.waehle_blockierte(ablauf.blockiert, ablauf.spur_lkw, ablauf.records, ablauf.trucks)
            i = ablauf.spur_lkw[spur]
            ablauf.verlasse_spur(spur, t)
            ablauf.regeln.puffer_einfuegen(ablauf.puffer, i, t, ablauf.records, ablauf.trucks)
    elif ablauf.blockiert:                          # ohne wartenden Lkw im Puffer nur bei K = 0 möglich
        spur = ablauf.regeln.waehle_blockierte(ablauf.blockiert, ablauf.spur_lkw, ablauf.records, ablauf.trucks)
        i = ablauf.spur_lkw[spur]
        ablauf.verlasse_spur(spur, t)
        ablauf.beobachter.direkt_nach_blockieren(ablauf, t)
        ablauf.kran_nimmt(i, t)


# ---------------------------------------------------------------------- Ausfälle


@dataclass(frozen=True)
class Ausfalluhr:
    nummer: int                  # Index des nächsten Eintrags der Ausfallliste
    rest: int | None             # Arbeitszeit bis zum nächsten Ausfall; None: kein Ausfall mehr


def ausfall_eintrag(nummer: int, failures):
    """Der Eintrag mit dieser Nummer; ist die Liste aufgebraucht, gibt es keinen Ausfall mehr."""
    return failures[nummer] if nummer < len(failures) else None


def uhr_start(failures, regeln) -> Ausfalluhr:
    erster = regeln.ausfall_eintrag(0, failures)
    return Ausfalluhr(0, None if erster is None else erster[0])


def ausfall_trifft(rest_arbeit: int, uhr_rest: int) -> bool:
    """Ein Ausfall unterbricht nur, wenn die restliche Arbeit echt länger ist als die Zeit bis zum Ausfall."""
    return rest_arbeit > uhr_rest


def rest_nach_ausfall(rest_arbeit: int, uhr_rest: int) -> int:
    """Nach der Reparatur wird fortgesetzt: Die schon geleistete Arbeit zählt."""
    return rest_arbeit - uhr_rest


def weitere_ausfaelle(schon: int) -> bool:
    """Ein Lkw kann mehrere Ausfälle nacheinander treffen (`schon`: Zahl der Ausfälle in seiner Arbeit bisher)."""
    return True


def uhr_bei_beginn(uhr: Ausfalluhr, leerlauf: int, failures) -> Ausfalluhr:
    """Die Ausfalluhr steht im Leerlauf und zählt über die Lkw hinweg: Beim Beginn am Kran ändert sich nichts."""
    return uhr


def uhr_nach_arbeit(uhr: Ausfalluhr, failures) -> Ausfalluhr:
    """Auch eine Restlaufzeit 0 bleibt stehen: Der Ausfall tritt beim nächsten Beginn am Kran ein."""
    return uhr


def kranzeit_mit_ausfaellen(uhr: Ausfalluhr, arbeit: int, beginn: int, failures, regeln):
    """Belegung des Krans für `arbeit` Ticks ab `beginn`: (Ende, neue Uhr, Reparaturen als (Anfang, Dauer))."""
    rest, zeit, reparaturen = arbeit, beginn, []
    while uhr.rest is not None and regeln.ausfall_trifft(rest, uhr.rest) and regeln.weitere_ausfaelle(len(reparaturen)):
        zeit += uhr.rest
        dauer = regeln.ausfall_eintrag(uhr.nummer, failures)[1]
        reparaturen.append((zeit, dauer))
        zeit += dauer
        rest = regeln.rest_nach_ausfall(rest, uhr.rest)
        folgender = regeln.ausfall_eintrag(uhr.nummer + 1, failures)
        uhr = Ausfalluhr(uhr.nummer + 1, None if folgender is None else folgender[0])
    if uhr.rest is not None:
        uhr = Ausfalluhr(uhr.nummer, max(uhr.rest - rest, 0))
    uhr = regeln.uhr_nach_arbeit(uhr, failures)
    return zeit + rest, uhr, reparaturen


# ---------------------------------------------------------------------- Kennzahlen


def ausgewertete(records: list, w: int) -> list:
    """Die Lkw mit Nummer mindestens w."""
    return list(range(w, len(records)))


def gate_wartezeit(r: dict, truck) -> int:
    """Wartezeit am Gate: Beginn der Abfertigung minus Ankunft."""
    return r["gate_start"] - truck[0]


def blockierzeit(records: list, auswahl: list) -> int:
    """Blockierzeit aller Lkw (die Einschwingzahl wirkt hier nicht)."""
    return sum(r["gate_leave"] - r["gate_end"] for r in records)


def reparaturzeit(eingetreten: int, failures) -> int:
    """Summe der Reparaturzeiten der eingetretenen Ausfälle."""
    return eingetreten


def beobachtungsdauer(makespan: int, trucks) -> int:
    """Die Zahl im System wird über die Zeit von 0 bis zum Ende gemittelt."""
    return makespan


def kennzahlen(cfg: dict, trucks, records: list, eingetreten: int, failures, regeln) -> dict:
    """Die sechs Kennzahlen der Beschreibung."""
    makespan = max((r["crane_end"] for r in records), default=0)
    auswahl = regeln.ausgewertete(records, cfg["warmup"])
    anzahl = len(auswahl)
    dauer = regeln.beobachtungsdauer(makespan, trucks) if records else 0
    return {
        "makespan": makespan,
        "mean_gate_wait": sum(regeln.gate_wartezeit(records[i], trucks[i]) for i in auswahl) / anzahl if anzahl else None,
        "mean_total": sum(records[i]["crane_end"] - trucks[i][0] for i in auswahl) / anzahl if anzahl else None,
        "blocked_share": regeln.blockierzeit(records, auswahl) / (cfg["lanes"] * makespan) if makespan else 0.0,
        "crane_down": regeln.reparaturzeit(eingetreten, failures),
        "mean_in_system": sum(r["crane_end"] - t[0] for r, t in zip(records, trucks)) / dauer if dauer else 0.0,
    }


# ---------------------------------------------------------------------- Regeln und Beobachter


@dataclass(frozen=True)
class Regeln:
    einreihen: object = einreihen
    waehle_lkw: object = waehle_lkw
    waehle_spur: object = waehle_spur
    gate_ordnung: object = gate_ordnung
    belege_nach_jedem_ereignis: object = belege_nach_jedem_ereignis
    nach_dem_gate: object = nach_dem_gate
    puffer_hat_platz: object = puffer_hat_platz
    puffer_einfuegen: object = puffer_einfuegen
    kran_waehlt: object = kran_waehlt
    waehle_blockierte: object = waehle_blockierte
    kran_fertig: object = kran_fertig
    ausfall_eintrag: object = ausfall_eintrag
    ausfall_trifft: object = ausfall_trifft
    rest_nach_ausfall: object = rest_nach_ausfall
    weitere_ausfaelle: object = weitere_ausfaelle
    uhr_bei_beginn: object = uhr_bei_beginn
    uhr_nach_arbeit: object = uhr_nach_arbeit
    ausgewertete: object = ausgewertete
    gate_wartezeit: object = gate_wartezeit
    blockierzeit: object = blockierzeit
    reparaturzeit: object = reparaturzeit
    beobachtungsdauer: object = beobachtungsdauer

    def mit(self, **ersetzungen) -> "Regeln":
        return replace(self, **ersetzungen)


REFERENZ = Regeln()


class Beobachter:
    """Nimmt Meldungen über den Ablauf entgegen und tut nichts. Unterklassen zählen oder zeichnen mit."""

    def zeitpunkt(self, ablauf, t: int, arten: list) -> None: ...
    def belegen(self, ablauf, t: int) -> None: ...
    def blockiert_neu(self, ablauf, t: int) -> None: ...
    def kran_wird_frei(self, ablauf, t: int) -> None: ...
    def direkt_nach_blockieren(self, ablauf, t: int) -> None: ...
    def kran_beginn(self, ablauf, i: int, t: int, uhr_davor: Ausfalluhr, uhr_danach: Ausfalluhr, reparaturen: list) -> None: ...


# ---------------------------------------------------------------------- Ablauf


class Ablauf:
    """Zustand eines Laufs und die Handler je Ereignisart."""

    def __init__(self, cfg, trucks, failures, regeln=REFERENZ, beobachter=None):
        self.cfg, self.trucks, self.failures = cfg, trucks, failures
        self.regeln = regeln
        self.beobachtet = beobachter is not None
        self.beobachter = beobachter or Beobachter()
        self.spuren, self.plaetze = cfg["lanes"], cfg["buffer"]
        self.records = [dict.fromkeys(FELDER) for _ in trucks]
        # Nur die nächste Ankunft steht in der Liste (die Lkw sind nach Ankunft sortiert).
        self.ereignisse = [(trucks[0][0], ANKUNFT, 0, 0)] if len(trucks) else []
        self.eilige, self.normale = deque(), deque()
        self.spur_lkw = [None] * self.spuren
        self.zuletzt_frei = list(range(self.spuren))        # freie Spuren in der Reihenfolge, in der sie frei wurden
        self.puffer = deque()
        self.blockiert = []                                 # Spurnummern in der Reihenfolge des Blockierens
        self.kran_lkw = None
        self.kran_frei_seit = 0
        self.uhr = uhr_start(failures, regeln)
        self.eingetreten = 0
        self.zaehler = 0

    def kran_nimmt(self, i: int, t: int) -> None:
        self.kran_lkw = i
        self.records[i]["crane_start"] = t
        self.uhr = self.regeln.uhr_bei_beginn(self.uhr, t - self.kran_frei_seit, self.failures)
        davor = self.uhr
        ende, self.uhr, reparaturen = kranzeit_mit_ausfaellen(self.uhr, self.trucks[i][3], t, self.failures, self.regeln)
        self.eingetreten += sum(d for _, d in reparaturen)
        self.beobachter.kran_beginn(self, i, t, davor, self.uhr, reparaturen)
        heapq.heappush(self.ereignisse, (ende, KRAN_FERTIG, 0, i))

    def verlasse_spur(self, spur: int, t: int) -> None:
        self.records[self.spur_lkw[spur]]["gate_leave"] = t
        self.spur_lkw[spur] = None
        self.zuletzt_frei.append(spur)

    def gate_ende(self, spur: int, t: int) -> None:
        i = self.spur_lkw[spur]
        weg = self.regeln.nach_dem_gate(self.kran_lkw is None, len(self.puffer),
                                        self.regeln.puffer_hat_platz(len(self.puffer), self.plaetze))
        if weg == "kran":
            self.verlasse_spur(spur, t)
            self.kran_nimmt(i, t)
        elif weg == "puffer":
            self.verlasse_spur(spur, t)
            self.regeln.puffer_einfuegen(self.puffer, i, t, self.records, self.trucks)
        else:
            self.blockiert.append(spur)
            self.beobachter.blockiert_neu(self, t)

    def belege_spuren(self, t: int) -> None:
        if not (self.eilige or self.normale):
            return
        self.beobachter.belegen(self, t)
        while self.zuletzt_frei and (self.eilige or self.normale):
            spur = self.regeln.waehle_spur(self.zuletzt_frei)
            self.zuletzt_frei.remove(spur)
            i = self.regeln.waehle_lkw(self.eilige, self.normale)
            self.spur_lkw[spur] = i
            r = self.records[i]
            r["gate_lane"], r["gate_start"], r["gate_end"] = spur, t, t + self.trucks[i][2]
            self.zaehler += 1
            heapq.heappush(self.ereignisse, (r["gate_end"], GATE_ENDE, self.regeln.gate_ordnung(spur, self.zaehler), spur))

    def zeitpunkt(self) -> None:
        """Alle Ereignisse des frühesten Zeitpunkts in der Rangfolge behandeln, danach freie Spuren belegen."""
        t = self.ereignisse[0][0]
        if self.beobachtet:
            self.beobachter.zeitpunkt(self, t, [e[1] for e in self.ereignisse if e[0] == t])
        sofort = self.regeln.belege_nach_jedem_ereignis()
        while self.ereignisse and self.ereignisse[0][0] == t:
            _, art, _, wert = heapq.heappop(self.ereignisse)
            if art == KRAN_FERTIG:
                self.regeln.kran_fertig(self, t)
            elif art == GATE_ENDE:
                self.gate_ende(wert, t)
            else:
                self.regeln.einreihen(self.eilige, self.normale, wert, self.trucks[wert][1])
                if wert + 1 < len(self.trucks):
                    heapq.heappush(self.ereignisse, (self.trucks[wert + 1][0], ANKUNFT, wert + 1, wert + 1))
            if sofort:
                self.belege_spuren(t)
        self.belege_spuren(t)

    def laufen(self) -> dict:
        while self.ereignisse:
            self.zeitpunkt()
        if any(r["crane_end"] is None for r in self.records):
            raise RuntimeError("Nicht alle Lkw sind am Kran fertig geworden.")
        return {"records": self.records,
                "kpi": kennzahlen(self.cfg, self.trucks, self.records, self.eingetreten, self.failures, self.regeln)}


def simulate(cfg, trucks, failures, regeln: Regeln = REFERENZ, beobachter=None) -> dict:
    """Ein Lauf nach Beschreibung Fassung 2 (mit `regeln` auch ein abweichendes Programm)."""
    return Ablauf(cfg, trucks, failures, regeln, beobachter).laufen()


def programm(regeln: Regeln):
    """Das Programm mit diesen Regeln als Funktion `(cfg, trucks, failures)`."""
    return lambda cfg, trucks, failures: simulate(cfg, trucks, failures, regeln)
