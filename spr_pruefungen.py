"""Die Prüfarten. Jede bekommt das geprüfte Programm als Funktion `(cfg, trucks, failures)` und liefert einen Befund.

Handfälle, Ablaufprüfer, Formel-Spezialfälle, Prüfbeziehungen und Plausibilität sehen die Gate-Spur **nicht** an (Fassung 1 nannte sie
nicht in der Ausgabe). Auf die Spur schauen nur der Vergleich mit der zweiten Umsetzung und die drei Spurnummern-Regeln.
Alle Zeiten sind ganze Ticks; verglichen wird ohne Toleranz. Nur die Formel-Spezialfälle vergleichen Mittel mit einer Bandbreite.
"""

import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

import spr_eingaben as G
import spr_zufall as F
from spr_zweite import simulate as zweite_simulate

ZEITFELDER = ("gate_start", "gate_end", "gate_leave", "crane_start", "crane_end")
ALLE_FELDER = ("gate_lane",) + ZEITFELDER


@dataclass(frozen=True)
class Befund:
    bestanden: bool
    geprueft: int                # Zahl der geprüften Eingaben (bei den Formeln: Zahl der Formeln)
    gemeldet: int                # in wie vielen davon die Prüfung etwas meldet
    erste: int | None = None     # Nummer der ersten gemeldeten Eingabe (ab 0)
    meldung: str = ""


def befund_aus(meldungen: list) -> Befund:
    """Aus einer Meldung (oder None) je Eingabe wird ein Befund."""
    gemeldet = [(i, m) for i, m in enumerate(meldungen) if m is not None]
    if not gemeldet:
        return Befund(True, len(meldungen), 0)
    return Befund(False, len(meldungen), len(gemeldet), gemeldet[0][0], gemeldet[0][1])


def sicher(pruefung, *argumente):
    """Stürzt das geprüfte Programm ab, ist das eine Meldung."""
    try:
        return pruefung(*argumente)
    except Exception as fehler:          # ein abweichendes Programm darf jede Ausnahme werfen
        return f"Absturz: {type(fehler).__name__}"


def lauf(sim, e):
    return sim(e.cfg, e.trucks, e.failures)


# ====================================================================== Handfälle


def pruefe_handfall(sim, fall: dict):
    aus = sim(dict(fall["cfg"]), fall["trucks"], fall["failures"])
    for i, erwartet in enumerate(fall["zeiten"]):
        bekommen = tuple(aus["records"][i][f] for f in ZEITFELDER)
        if bekommen != erwartet:
            return f"Handfall „{fall['name']}“, Lkw {i}: erwartet {erwartet}, bekommen {bekommen}"
    for schluessel, wert in (fall["kpi"] or {}).items():
        if aus["kpi"][schluessel] != wert:
            return f"Handfall „{fall['name']}“: {schluessel} erwartet {wert}, bekommen {aus['kpi'][schluessel]}"
    return None


def handfaelle(sim) -> Befund:
    return befund_aus([sicher(pruefe_handfall, sim, fall) for fall in G.HANDFAELLE])


# ====================================================================== Ablaufprüfer: je Invariante eine Funktion


def zustaende(trucks, records) -> list:
    """Der Zustand ab jedem Zeitstempel (bis zum nächsten unverändert; Zeiträume halboffen): Anzahlen an Gate, Puffer, Kran,
    Wartende vor dem Gate, Wartende nach dem Gate und die blockierenden Lkw."""
    stempel = sorted({r[f] for r in records for f in ZEITFELDER} | {t[0] for t in trucks})
    stelle = {s: k for k, s in enumerate(stempel)}
    n = len(stempel) + 1

    def zaehlung(paare):
        delta = [0] * n
        for von, bis in paare:
            if bis > von:
                delta[stelle[von]] += 1
                delta[stelle[bis]] -= 1
        return np.cumsum(delta).tolist()

    gate = zaehlung((r["gate_start"], r["gate_leave"]) for r in records)
    puffer = zaehlung((r["gate_leave"], r["crane_start"]) for r in records)
    kran = zaehlung((r["crane_start"], r["crane_end"]) for r in records)
    wartend = zaehlung((t[0], r["gate_start"]) for t, r in zip(trucks, records))
    nach_gate = zaehlung((r["gate_end"], r["crane_start"]) for r in records)
    blockierend = zaehlung((r["gate_end"], r["gate_leave"]) for r in records)
    return [(s, gate[k], puffer[k], kran[k], wartend[k], nach_gate[k], blockierend[k]) for k, s in enumerate(stempel[:-1])]


def inv_vollstaendig(cfg, trucks, failures, aus, lagen):
    if len(aus["records"]) != len(trucks):
        return "falsche Zahl von Datensätzen"
    for i, r in enumerate(aus["records"]):
        if any(r[f] is None for f in ZEITFELDER):
            return f"Lkw {i}: eine Zeit fehlt"
    return None


def inv_zeitfolge(cfg, trucks, failures, aus, lagen):
    for i, (r, (ankunft, _, gate, kran)) in enumerate(zip(aus["records"], trucks)):
        if r["gate_start"] < ankunft:
            return f"Lkw {i}: am Gate vor seiner Ankunft"
        if r["gate_end"] != r["gate_start"] + gate:
            return f"Lkw {i}: Dauer am Gate falsch"
        if r["gate_leave"] < r["gate_end"] or r["crane_start"] < r["gate_leave"]:
            return f"Lkw {i}: Reihenfolge der Zeiten falsch"
        if r["crane_end"] < r["crane_start"] + kran:
            return f"Lkw {i}: Zeit am Kran kürzer als die Arbeit"
    return None


def inv_belegung(cfg, trucks, failures, aus, lagen):
    for t, gate, puffer, kran, *_ in lagen():
        if gate > cfg["lanes"]:
            return f"Zeit {t}: mehr Lkw am Gate als Spuren"
        if puffer > cfg["buffer"]:
            return f"Zeit {t}: Puffer überbelegt"
        if kran > 1:
            return f"Zeit {t}: Kran doppelt belegt"
    return None


def inv_spur_nicht_leer(cfg, trucks, failures, aus, lagen):
    for t, gate, _, _, wartend, _, _ in lagen():
        if gate < cfg["lanes"] and wartend:
            return f"Zeit {t}: Spur frei, obwohl ein Lkw wartet"
    return None


def inv_kran_nicht_leer(cfg, trucks, failures, aus, lagen):
    for t, _, _, kran, _, nach_gate, _ in lagen():
        if kran == 0 and nach_gate:
            return f"Zeit {t}: Kran frei, obwohl ein Lkw nach dem Gate wartet"
    return None


def inv_blockiert_mit_grund(cfg, trucks, failures, aus, lagen):
    for t, _, puffer, kran, _, _, blockierend in lagen():
        if blockierend and not (puffer == cfg["buffer"] and kran == 1):
            return f"Zeit {t}: ein Lkw blockiert, obwohl er weiterkönnte"
    return None


def besser(trucks, i: int, j: int) -> bool:
    """Kommt Lkw i nach der Vorrangregel am Gate vor Lkw j?"""
    if trucks[i][1] != trucks[j][1]:
        return trucks[i][1] > trucks[j][1]
    return (trucks[i][0], i) < (trucks[j][0], j)


def inv_vorrang(cfg, trucks, failures, aus, lagen):
    beginn = [r["gate_start"] for r in aus["records"]]
    for j, tj in enumerate(beginn):
        for i, ti in enumerate(beginn):
            if ti > tj and trucks[i][0] <= tj and besser(trucks, i, j):
                return f"Vorrang verletzt: Lkw {j} beginnt am Gate vor Lkw {i}"
    return None


def kranfolge(records) -> list:
    return sorted(range(len(records)), key=lambda i: records[i]["crane_start"])


def inv_kranfolge(cfg, trucks, failures, aus, lagen):
    r = aus["records"]
    folge = kranfolge(r)
    for p, q in zip(folge, folge[1:]):
        if r[p]["gate_leave"] > r[q]["gate_leave"]:
            return f"Kran nicht in der Reihenfolge des Gate-Verlassens: Lkw {p} vor Lkw {q}"
    return None


def _ueberholt(r, auswahl):
    for i in auswahl:
        for j in auswahl:
            if r[i]["gate_end"] < r[j]["gate_end"] and r[i]["gate_leave"] > r[j]["gate_leave"]:
                return f"Lkw {j} kommt vor dem länger wartenden Lkw {i} vom Gate weg"
    return None


def inv_am_laengsten_blockiert(cfg, trucks, failures, aus, lagen):
    """Wer früher am Gate fertig war, verlässt es nicht später (für ALLE Paare, nicht nur für blockierte)."""
    return _ueberholt(aus["records"], range(len(aus["records"])))


def inv_nur_blockierte_untereinander(cfg, trucks, failures, aus, lagen):
    """Die frühere Fassung von I9: Sie verglich nur die blockierten Lkw untereinander und übersah, dass sich ein gerade fertiger
    (nie blockierter) Lkw an einem länger blockierten vorbeidrängen kann. Sie wird nur noch für die Gegenüberstellung gebraucht."""
    r = aus["records"]
    return _ueberholt(r, [i for i in range(len(r)) if r[i]["gate_leave"] > r[i]["gate_end"]])


def ausfallschwellen(failures) -> list:
    """Ausfall j wird fällig, wenn der Kran insgesamt c_j = Summe der ersten j Laufzeiten gearbeitet hat: (c_j, Reparaturzeit)."""
    schwellen, summe = [], 0
    for laufzeit, reparatur in failures:
        summe += laufzeit
        schwellen.append((summe, reparatur))
    return schwellen


def reparaturen_zwischen(schwellen: list, von: int, bis: int) -> int:
    """Reparaturzeit der Ausfälle, die in die Arbeit (von, bis] fallen: Schwelle c mit von <= c < bis.

    Ein Ausfall genau am Ende (c = bis) gehört zur nächsten Arbeit, einer genau am Anfang (c = von) zu dieser."""
    return sum(reparatur for c, reparatur in schwellen if von <= c < bis)


def inv_ausfaelle(cfg, trucks, failures, aus, lagen):
    schwellen = ausfallschwellen(failures)
    gearbeitet = 0
    for i in kranfolge(aus["records"]):
        r, arbeit = aus["records"][i], trucks[i][3]
        zusatz = reparaturen_zwischen(schwellen, gearbeitet, gearbeitet + arbeit)
        if r["crane_end"] - r["crane_start"] != arbeit + zusatz:
            return f"Lkw {i}: Zeit am Kran passt nicht zu den Ausfällen"
        gearbeitet += arbeit
    return None


def soll_kennzahlen(cfg, trucks, failures, records) -> dict:
    """Die Kennzahlen, aus den Datensätzen nach ihren Definitionen."""
    n = len(trucks)
    ende = max((r["crane_end"] for r in records), default=0)
    ab_w = range(cfg["warmup"], n)
    return {
        "makespan": ende,
        "mean_gate_wait": sum(records[i]["gate_start"] - trucks[i][0] for i in ab_w) / len(ab_w) if len(ab_w) else None,
        "mean_total": sum(records[i]["crane_end"] - trucks[i][0] for i in ab_w) / len(ab_w) if len(ab_w) else None,
        "blocked_share": sum(r["gate_leave"] - r["gate_end"] for r in records) / (cfg["lanes"] * ende) if ende else 0.0,
        "crane_down": reparaturen_zwischen(ausfallschwellen(failures), 0, sum(t[3] for t in trucks)),
        "mean_in_system": sum(records[i]["crane_end"] - trucks[i][0] for i in range(n)) / ende if ende else 0.0,
    }


def inv_kennzahlen(cfg, trucks, failures, aus, lagen):
    for schluessel, wert in soll_kennzahlen(cfg, trucks, failures, aus["records"]).items():
        if aus["kpi"][schluessel] != wert:
            return f"Kennzahl {schluessel} passt nicht zu den Datensätzen"
    return None


# (Kennung, Kurzname, Satz der Beschreibung Fassung 2, Funktion)
INVARIANTEN = (
    ("I1", "Datensätze vollständig", "Ausgabe: „records: Liste in Nummernreihenfolge, je Lkw“ die Zeiten", inv_vollstaendig),
    ("I2", "Zeiten eines Lkw", "„gate ist die Abfertigungsdauer am Gate, crane die reine Arbeitszeit am Kran“", inv_zeitfolge),
    ("I3", "Belegung höchstens voll", "lanes Gate-Spuren, K Pufferplätze, ein Kran", inv_belegung),
    ("I4", "keine Spur leer, solange jemand wartet", "„Eine freie Spur nimmt den nächsten Lkw“", inv_spur_nicht_leer),
    ("I5", "Kran nicht leer, solange jemand dahinter wartet",
     "„Wird der Kran frei, nimmt er den vordersten Lkw aus dem Puffer“", inv_kran_nicht_leer),
    ("I6", "Blockieren nur mit Grund", "„Sind alle K Plätze belegt (oder ist K = 0 und der Kran nicht frei), bleibt er stehen“",
     inv_blockiert_mit_grund),
    ("I7", "Vorrang am Gate", "„Eilige vor Normalen, innerhalb derselben Klasse nach Ankunft, bei gleicher Ankunftszeit die "
     "kleinere Nummer“", inv_vorrang),
    ("I8", "Kran in der Reihenfolge des Gate-Verlassens",
     "„Er bedient in der Reihenfolge, in der die Lkw das Gate verlassen haben“", inv_kranfolge),
    ("I9", "wer länger wartet, kommt nicht später vom Gate weg",
     "„den bekommt der am längsten blockierte Lkw“ (und der Kran ist vor den Gate-Enden an der Reihe)",
     inv_am_laengsten_blockiert),
    ("I10", "Zeit am Kran passt zu den Ausfällen",
     "Ausfalluhr in Arbeitszeit, fortsetzen, Gleichstand: der Ausfall trifft den nächsten Beginn", inv_ausfaelle),
    ("I11", "Kennzahlen passen zu den Datensätzen", "die sechs Definitionen im Abschnitt Ausgabe", inv_kennzahlen),
)


def _mit_lagen(trucks, aus):
    speicher = []

    def lagen():
        if not speicher:
            speicher.append(zustaende(trucks, aus["records"]))
        return speicher[0]

    return lagen


def erste_verletzung(liste, cfg, trucks, failures, aus):
    """Die erste verletzte Invariante der Liste als Text, sonst None."""
    lagen = _mit_lagen(trucks, aus)
    for kennung, _, _, funktion in liste:
        meldung = funktion(cfg, trucks, failures, aus, lagen)
        if meldung is not None:
            return f"{kennung}: {meldung}"
    return None


def verletzte_invarianten(liste, cfg, trucks, failures, aus) -> list:
    """Alle verletzten Invarianten der Liste (für Tests: welche Regel meldet allein?). I1 muss zuerst halten."""
    if inv_vollstaendig(cfg, trucks, failures, aus, None) is not None:
        return ["I1"]
    lagen = _mit_lagen(trucks, aus)
    return [kennung for kennung, _, _, funktion in liste if funktion(cfg, trucks, failures, aus, lagen) is not None]


def pruefe_spur(cfg, trucks, failures, aus):
    return erste_verletzung(INVARIANTEN, cfg, trucks, failures, aus)


def spurpruefer(sim, eingaben) -> Befund:
    return befund_aus([sicher(lambda e: pruefe_spur(e.cfg, e.trucks, e.failures, lauf(sim, e)), e) for e in eingaben])


# ====================================================================== die drei Spurnummern-Regeln (brauchen gate_lane)


def regel_gleichzeitige_gate_enden(cfg, trucks, failures, aus, lagen):
    r = aus["records"]
    for i, a in enumerate(r):
        for j, b in enumerate(r):
            if a["gate_end"] == b["gate_end"] and a["gate_lane"] < b["gate_lane"] and a["gate_leave"] > b["gate_leave"]:
                return f"Zeit {a['gate_end']}: Lkw {j} in der höheren Spur kommt vor Lkw {i} weg, beide waren zugleich fertig"
    return None


def regel_kleinste_freie_spur(cfg, trucks, failures, aus, lagen):
    r = aus["records"]
    beginne = {}
    for i, a in enumerate(r):
        beginne.setdefault(a["gate_start"], []).append(i)
    for t in sorted(beginne):
        besetzt = {a["gate_lane"] for a in r if a["gate_start"] < t < a["gate_leave"]}
        frei = [s for s in range(cfg["lanes"]) if s not in besetzt]
        reihe = sorted(beginne[t], key=lambda i: (-trucks[i][1], trucks[i][0], i))
        if [r[i]["gate_lane"] for i in reihe] != frei[:len(reihe)]:
            return f"Zeit {t}: die Wartenden bekommen nicht der Reihe nach die kleinsten freien Spuren"
    return None


def regel_behandlungsfolge_am_kran(cfg, trucks, failures, aus, lagen):
    r = aus["records"]
    for i, a in enumerate(r):
        for j, b in enumerate(r):
            if (a["gate_end"] == b["gate_end"] and a["gate_leave"] == b["gate_leave"] and a["gate_lane"] < b["gate_lane"]
                    and a["crane_start"] > b["crane_start"]):
                return f"Zeit {a['gate_leave']}: Lkw {j} aus der höheren Spur kommt vor Lkw {i} an den Kran"
    return None


SPURREGELN = (
    ("R1", "gleichzeitige Gate-Enden nach Spurnummer",
     "„Gate-Abfertigungen, die zu t enden, werden in der Reihenfolge der Spurnummern behandelt“",
     regel_gleichzeitige_gate_enden),
    ("R2", "kleinste freie Spur zuerst",
     "„bekommt der Lkw, der als erster an der Reihe ist, die freie Spur mit der kleinsten Nummer“", regel_kleinste_freie_spur),
    ("R3", "gleichzeitig am Gate weg: Kran in der Behandlungsfolge",
     "„Unter Lkw, die zum selben Zeitpunkt das Gate verlassen, gilt die Reihenfolge, in der sie behandelt werden“",
     regel_behandlungsfolge_am_kran),
)


def pruefe_spurregeln(cfg, trucks, failures, aus):
    if inv_vollstaendig(cfg, trucks, failures, aus, None) is not None:
        return "I1: eine Zeit fehlt"
    return erste_verletzung(SPURREGELN, cfg, trucks, failures, aus)


def spurregeln(sim, eingaben) -> Befund:
    return befund_aus([sicher(lambda e: pruefe_spurregeln(e.cfg, e.trucks, e.failures, lauf(sim, e)), e) for e in eingaben])


# ====================================================================== Prüfbeziehungen: zwei Läufe, eine erwartete Beziehung


def zeiten(aus) -> list:
    return [tuple(r[f] for f in ZEITFELDER) for r in aus["records"]]


def mit_lkw(e, funktion) -> tuple:
    return tuple(funktion(*lkw) for lkw in e.trucks)


def bez_zeiteinheit(sim, e, zufall):
    """Alle Zeiten verdoppeln verdoppelt alle Zeiten; Anteile und die Zahl im System bleiben."""
    a = lauf(sim, e)
    b = sim(e.cfg, mit_lkw(e, lambda t, u, g, k: (2 * t, u, 2 * g, 2 * k)), tuple((2 * x, 2 * y) for x, y in e.failures))
    if zeiten(b) != [tuple(2 * v for v in z) for z in zeiten(a)]:
        return "Zeiten verdoppeln verdoppelt nicht alle Zeiten"
    for k in ("makespan", "mean_gate_wait", "mean_total", "crane_down"):
        if b["kpi"][k] != (None if a["kpi"][k] is None else 2 * a["kpi"][k]):
            return f"{k} verdoppelt sich nicht"
    for k in ("blocked_share", "mean_in_system"):
        if b["kpi"][k] != a["kpi"][k]:
            return f"{k} hängt von der Zeiteinheit ab"
    return None


VERSCHIEBUNG = 64


def bez_verschieben(sim, e, zufall):
    """Alle Ankünfte um dieselbe Zeit verschieben verschiebt den ganzen Ablauf (die Ausfalluhr zählt nur Arbeit)."""
    a = lauf(sim, e)
    b = sim(e.cfg, mit_lkw(e, lambda t, u, g, k: (t + VERSCHIEBUNG, u, g, k)), e.failures)
    if zeiten(b) != [tuple(v + VERSCHIEBUNG for v in z) for z in zeiten(a)]:
        return "Verschieben aller Ankünfte ändert den Ablauf"
    return None


def bez_eine_klasse(sim, e, zufall):
    """Sind alle eilig, ist das dasselbe, wie wenn alle normal sind."""
    a = sim(e.cfg, mit_lkw(e, lambda t, u, g, k: (t, 0, g, k)), e.failures)
    b = sim(e.cfg, mit_lkw(e, lambda t, u, g, k: (t, 1, g, k)), e.failures)
    if zeiten(a) != zeiten(b):
        return "„alle eilig“ unterscheidet sich von „alle normal“"
    return None


def vereinfacht(e, eine_spur: bool, eine_klasse: bool, ohne_ausfaelle: bool):
    """Die Eingabe so umformen, dass sie die verlangten Voraussetzungen erfüllt."""
    cfg = dict(e.cfg, lanes=1) if eine_spur else dict(e.cfg)
    trucks = mit_lkw(e, lambda t, u, g, k: (t, 0, g, k)) if eine_klasse else e.trucks
    return cfg, trucks, () if ohne_ausfaelle else e.failures


KUERZEN_ANTEIL = 0.3


def gekuerzt(trucks, zufall) -> tuple:
    """Jede Dauer am Gate und am Kran mit Wahrscheinlichkeit 0,3 halbieren (abgerundet, mindestens 1 Tick)."""
    return tuple((t, u, max(1, g // 2) if zufall[2 * i] < KUERZEN_ANTEIL else g,
                  max(1, k // 2) if zufall[2 * i + 1] < KUERZEN_ANTEIL else k) for i, (t, u, g, k) in enumerate(trucks))


def spaeter_fertig(a, b) -> list:
    """Nummern der Lkw, die in Lauf b später am Kran fertig werden als in Lauf a."""
    return [i for i, (x, y) in enumerate(zip(a["records"], b["records"])) if y["crane_end"] > x["crane_end"]]


def bez_kuerzer(sim, e, zufall, eine_spur=True, eine_klasse=True, ohne_ausfaelle=True):
    """Kürzere Zeiten machen keinen Lkw später fertig (Voraussetzungen: eine Spur, eine Klasse, ohne Ausfälle)."""
    cfg, trucks, failures = vereinfacht(e, eine_spur, eine_klasse, ohne_ausfaelle)
    a = sim(cfg, trucks, failures)
    b = sim(cfg, gekuerzt(trucks, zufall), failures)
    spaeter = spaeter_fertig(a, b)
    if spaeter:
        return f"kürzere Zeiten machen Lkw {spaeter[0]} später fertig"
    return None


def bez_pufferplatz(sim, e, zufall, eine_spur=True, eine_klasse=True, ohne_ausfaelle=True):
    """Ein Pufferplatz mehr macht keinen Lkw später fertig (Voraussetzungen wie oben)."""
    cfg, trucks, failures = vereinfacht(e, eine_spur, eine_klasse, ohne_ausfaelle)
    a = sim(cfg, trucks, failures)
    b = sim(dict(cfg, buffer=cfg["buffer"] + 1), trucks, failures)
    spaeter = spaeter_fertig(a, b)
    if spaeter:
        return f"ein Pufferplatz mehr macht Lkw {spaeter[0]} später fertig"
    return None


UNBEGRENZT = 10 ** 12
NIE = ((10 ** 18, 5),)


def bez_unbegrenzt(sim, e, zufall):
    """Mit unbegrenztem Puffer blockiert niemand."""
    b = sim(dict(e.cfg, buffer=UNBEGRENZT), e.trucks, e.failures)
    if b["kpi"]["blocked_share"] != 0:
        return "Blockieren trotz unbegrenztem Puffer"
    return None


def bez_nie_erreichter_ausfall(sim, e, zufall):
    """Ein Ausfall, den die Arbeit nie erreicht, ändert nichts."""
    a = sim(e.cfg, e.trucks, ())
    b = sim(e.cfg, e.trucks, NIE)
    if zeiten(a) != zeiten(b):
        return "ein nie erreichter Ausfall ändert den Ablauf"
    return None


# (Kennung, Aussage, Voraussetzung, Funktion)
BEZIEHUNGEN = (
    ("B1", "Alle Zeiten verdoppeln verdoppelt alle Zeiten", "keine (Verdoppeln ist exakt)", bez_zeiteinheit),
    ("B2", "Alle Ankünfte verschieben verschiebt den Ablauf", "Ausfalluhr zählt nur Arbeitszeit", bez_verschieben),
    ("B3", "„Alle eilig“ ist dasselbe wie „alle normal“", "keine", bez_eine_klasse),
    ("B4", "Kürzere Zeiten machen keinen Lkw später fertig", "eine Spur, eine Klasse, keine Ausfälle", bez_kuerzer),
    ("B5", "Ein Pufferplatz mehr macht keinen Lkw später fertig", "eine Spur, eine Klasse, keine Ausfälle", bez_pufferplatz),
    ("B6", "Mit unbegrenztem Puffer blockiert niemand", "keine", bez_unbegrenzt),
    ("B7", "Ein nie erreichter Ausfall ändert nichts", "Ausfall erst nach 10¹⁸ Ticks Arbeit", bez_nie_erreichter_ausfall),
)


def kuerzungszufall(seed: int, nummer: int, n: int):
    return F.gleichverteilt(F.strom_zustand(G.eingabe_seed(seed, nummer), G.KUERZEN), 2 * n).tolist()


def pruefe_beziehungen(sim, e, zufall):
    for kennung, _, _, funktion in BEZIEHUNGEN:
        meldung = funktion(sim, e, zufall)
        if meldung is not None:
            return f"{kennung}: {meldung}"
    return None


def beziehungen(sim, eingaben, seed: int = 0) -> Befund:
    return befund_aus([sicher(pruefe_beziehungen, sim, e, kuerzungszufall(seed, i, len(e.trucks)))
                       for i, e in enumerate(eingaben)])


# ====================================================================== zweite Umsetzung und Plausibilität


def erster_unterschied(a, b, felder=ALLE_FELDER):
    """Der erste Unterschied zweier Ausgaben als (Lkw-Nummer, Feld, Wert in a, Wert in b); bei Kennzahlen ist die Nummer None."""
    if len(a["records"]) != len(b["records"]):
        return (None, "Zahl der Datensätze", len(a["records"]), len(b["records"]))
    for i, (x, y) in enumerate(zip(a["records"], b["records"])):
        for f in felder:
            if x[f] != y[f]:
                return (i, f, x[f], y[f])
    for k in a["kpi"]:
        if a["kpi"][k] != b["kpi"][k]:
            return (None, k, a["kpi"][k], b["kpi"][k])
    return None


def pruefe_gegen_zweite(sim, e, andere=zweite_simulate):
    unterschied = erster_unterschied(lauf(sim, e), lauf(andere, e))
    if unterschied is None:
        return None
    i, feld, x, y = unterschied
    ort = "Kennzahl" if i is None else f"Lkw {i},"
    return f"{ort} {feld}: geprüftes Programm {x}, zweite Umsetzung {y}"


def vergleich(sim, eingaben, andere=zweite_simulate) -> Befund:
    return befund_aus([sicher(pruefe_gegen_zweite, sim, e, andere) for e in eingaben])


def pruefe_plausibel(sim, e):
    aus = lauf(sim, e)
    for lkw, r in zip(e.trucks, aus["records"]):
        if any(r[f] is None or r[f] < lkw[0] for f in ZEITFELDER):
            return "eine Zeit fehlt oder liegt vor der Ankunft"
    k = aus["kpi"]
    sinnvoll = (0 <= k["blocked_share"] <= 1 and (k["mean_gate_wait"] is None or k["mean_gate_wait"] >= 0)
                and (k["mean_total"] is None or k["mean_total"] > 0) and k["crane_down"] >= 0 and k["mean_in_system"] >= 0
                and (k["makespan"] > 0 or not e.trucks))
    return None if sinnvoll else "eine Kennzahl liegt außerhalb des sinnvollen Bereichs"


def plausibel(sim, eingaben) -> Befund:
    return befund_aus([sicher(pruefe_plausibel, sim, e) for e in eingaben])


# ====================================================================== Formel-Spezialfälle (eigene, feste Zufallszahlen)

FORMEL_SEED = 990_000
FORMEL_WIEDERHOLUNGEN = 10
FORMEL_LKW = 12_000
FORMEL_LKW_TAKT = 3_000
# Parameter in Minuten
MMC_LAMBDA, MMC_MU, MMC_C = 1.0, 0.45, 3
COBHAM_LAMBDA, COBHAM_MU, COBHAM_P = 0.7, 1.0, 0.3
MG1_LAMBDA, MG1_ES, MG1_RATE_AUSFALL, MG1_ER, MG1_SPUREN = 0.3, 2.0, 1 / 20, 4.0, 80
TANDEM_LAMBDA, TANDEM_MU1, TANDEM_MU2 = 0.5, 1.0, 0.8
TAKT_MU_GATE, TAKT_MU_KRAN = 1.0, 0.7


def formel_mmc() -> float:
    """Mittlere Wartezeit in M/M/c (Erlang C)."""
    a = MMC_LAMBDA / MMC_MU
    kopf = sum(a ** k / math.factorial(k) for k in range(MMC_C))
    letzter = a ** MMC_C / math.factorial(MMC_C) / (1 - a / MMC_C)
    return letzter / (kopf + letzter) / (MMC_C * MMC_MU - MMC_LAMBDA)


def formel_cobham() -> tuple:
    """Wartezeiten zweier Klassen an einer Station mit Vorrang ohne Unterbrechen (Cobham)."""
    rho = COBHAM_LAMBDA / COBHAM_MU
    w0 = rho / COBHAM_MU
    return w0 / (1 - COBHAM_P * rho), w0 / ((1 - COBHAM_P * rho) * (1 - rho))


def formel_mg1_ausfaelle() -> float:
    """Verweilzeit M/G/1, Bedienzeit = Arbeit plus Reparaturen (Ausfälle in Arbeitszeit, fortsetzen; Pollaczek-Chintschin)."""
    es, b, er = MG1_ES, MG1_RATE_AUSFALL, MG1_ER
    ec = es * (1 + b * er)
    ec2 = es ** 2 * (1 + b * er) ** 2 + es * b * 2 * er ** 2 + ec ** 2
    return ec + MG1_LAMBDA * ec2 / (2 * (1 - MG1_LAMBDA * ec))


def formel_tandem() -> float:
    """Zweite Station eines Tandems mit großem Puffer: M/M/1-Verweilzeit (Satz von Burke)."""
    return 1 / (TANDEM_MU2 - TANDEM_LAMBDA)


def formel_takt() -> float:
    """Kein Puffer, Quelle nie leer: Takt = E[max(Gate, Kran)] für unabhängige exponentielle Dauern."""
    return 1 / TAKT_MU_GATE + 1 / TAKT_MU_KRAN - 1 / (TAKT_MU_GATE + TAKT_MU_KRAN)


def _exp_ticks(seed, zweck, n, mittel_min, mindestens=1):
    u = F.gleichverteilt(F.strom_zustand(seed, zweck), n)
    return F.ganze_ticks(F.exponentiell(u, mittel_min * G.TICKS_JE_MIN_FEIN), mindestens).tolist()


def _ankuenfte(seed, zweck, n, rate):
    return np.cumsum(_exp_ticks(seed, zweck, n, 1 / rate, 0)).tolist()


@lru_cache(maxsize=64)
def formel_eingaben(wiederholung: int, seed: int = FORMEL_SEED) -> dict:
    """Die fünf Eingaben einer Wiederholung. Die Arbeit am Kran ist dort, wo der Kran keine Rolle spielen soll, 1 Tick."""
    s, z, n = seed + wiederholung, G.FORMEL_BASIS, FORMEL_LKW
    m = {}
    gross = {"buffer": UNBEGRENZT, "warmup": n // 10}
    m["mmc"] = (dict(gross, lanes=MMC_C), tuple(zip(_ankuenfte(s, z, n, MMC_LAMBDA), [0] * n,
                _exp_ticks(s, z + 1, n, 1 / MMC_MU), [1] * n)), ())
    klasse = (F.gleichverteilt(F.strom_zustand(s, z + 4), n) < COBHAM_P).astype(int).tolist()
    m["cobham"] = (dict(gross, lanes=1), tuple(zip(_ankuenfte(s, z + 2, n, COBHAM_LAMBDA), klasse,
                   _exp_ticks(s, z + 3, n, 1 / COBHAM_MU), [1] * n)), ())
    n_aus = int(n * MG1_ES * MG1_RATE_AUSFALL * 2) + 50
    m["mg1"] = (dict(gross, lanes=MG1_SPUREN), tuple(zip(_ankuenfte(s, z + 5, n, MG1_LAMBDA), [0] * n,
                _exp_ticks(s, z + 6, n, 1.0), _exp_ticks(s, z + 7, n, MG1_ES))),
                tuple(zip(_exp_ticks(s, z + 8, n_aus, 1 / MG1_RATE_AUSFALL), _exp_ticks(s, z + 9, n_aus, MG1_ER))))
    m["tandem"] = (dict(gross, lanes=1), tuple(zip(_ankuenfte(s, z + 10, n, TANDEM_LAMBDA), [0] * n,
                   _exp_ticks(s, z + 11, n, 1 / TANDEM_MU1), _exp_ticks(s, z + 12, n, 1 / TANDEM_MU2))), ())
    k = FORMEL_LKW_TAKT
    m["takt"] = ({"lanes": 1, "buffer": 0, "warmup": 0}, tuple(zip([0] * k, [0] * k,
                 _exp_ticks(s, z + 13, k, 1 / TAKT_MU_GATE), _exp_ticks(s, z + 14, k, 1 / TAKT_MU_KRAN))), ())
    return m


# (Schlüssel, Name, Formel, zugelassene Abweichung als Anteil des Formelwerts zusätzlich zu 4 Standardfehlern)
FORMELN = (
    ("mmc", "M/M/3: Wartezeit am Gate", formel_mmc, 0.02),
    ("eilig", "Cobham: Wartezeit der Eiligen", lambda: formel_cobham()[0], 0.02),
    ("normal", "Cobham: Wartezeit der Normalen", lambda: formel_cobham()[1], 0.03),
    ("mg1", "Kran mit Ausfällen als M/G/1: Verweilzeit", formel_mg1_ausfaelle, 0.03),
    ("tandem", "Tandem: Verweilzeit am Kran", formel_tandem, 0.02),
    ("takt", "Kein Puffer, volle Quelle: Takt", formel_takt, 0.005),
)
BAND_STANDARDFEHLER = 4.0


def formelwerte(sim, wiederholung: int, seed: int = FORMEL_SEED) -> dict:
    """Die sechs gemessenen Größen einer Wiederholung in Minuten."""
    m = G.TICKS_JE_MIN_FEIN
    eingaben = formel_eingaben(wiederholung, seed)
    ab = FORMEL_LKW // 10
    werte = {"mmc": sim(*eingaben["mmc"])["kpi"]["mean_gate_wait"] / m}
    cfg, trucks, failures = eingaben["cobham"]
    records = sim(cfg, trucks, failures)["records"]
    for flagge, schluessel in ((1, "eilig"), (0, "normal")):
        warten = [r["gate_start"] - t[0] for r, t in zip(records[ab:], trucks[ab:]) if t[1] == flagge]
        werte[schluessel] = sum(warten) / len(warten) / m
    for schluessel in ("mg1", "tandem"):
        records = sim(*eingaben[schluessel])["records"][ab:]
        werte[schluessel] = sum(r["crane_end"] - r["gate_leave"] for r in records) / len(records) / m
    werte["takt"] = sim(*eingaben["takt"])["kpi"]["makespan"] / FORMEL_LKW_TAKT / m
    return werte


def im_band(werte: list, exakt: float, anteil: float) -> tuple:
    """(Mittel, Standardfehler, liegt im Band): |Mittel − Formel| ≤ 4 Standardfehler + Anteil mal Formelwert."""
    mittel = sum(werte) / len(werte)
    fehler = math.sqrt(sum((v - mittel) ** 2 for v in werte) / (len(werte) - 1) / len(werte))
    return mittel, fehler, abs(mittel - exakt) <= BAND_STANDARDFEHLER * fehler + anteil * exakt


def formeltabelle(sim, wiederholungen: int = FORMEL_WIEDERHOLUNGEN, seed: int = FORMEL_SEED) -> list:
    """Je Formel eine Zeile: Formelwert, Mittel, Standardfehler, im Band."""
    laeufe = [formelwerte(sim, r, seed) for r in range(wiederholungen)]
    zeilen = []
    for schluessel, name, formel, anteil in FORMELN:
        mittel, fehler, gut = im_band([w[schluessel] for w in laeufe], formel(), anteil)
        zeilen.append({"schluessel": schluessel, "name": name, "formel": formel(), "mittel": mittel, "fehler": fehler,
                       "im_band": gut})
    return zeilen


def befund_formeln(zeilen: list) -> Befund:
    return befund_aus([None if z["im_band"] else f"{z['name']}: {z['mittel']:.4f} statt {z['formel']:.4f}" for z in zeilen])


def spezialfaelle(sim) -> Befund:
    try:
        return befund_formeln(formeltabelle(sim))
    except Exception as fehler:
        return Befund(False, len(FORMELN), len(FORMELN), 0, f"Absturz: {type(fehler).__name__}")


# ====================================================================== Liste der Prüfarten

# Kennung -> (Name, was sie kennt, worauf sie nicht schaut)
PRUEFARTEN = {
    "hand": ("Handfälle", "4 von Hand gerechnete Eingaben mit allen erwarteten Zeiten",
             "alles, was in diesen 4 Eingaben nicht vorkommt; die Spurnummer"),
    "spur": ("Ablaufprüfer", "11 Eigenschaften, die jede Ausgabe nach der Beschreibung haben muss; rechnet Ausfälle und Kennzahlen nach",
             "die Spurnummer; welcher von zwei zugleich am Gate fertigen Lkw zuerst weiterkommt"),
    "regeln": ("Spurnummern-Regeln", "3 Eigenschaften zur Spurnummer (brauchen die neue Ausgabe von Fassung 2)",
               "alles außer der Rolle der Spurnummer"),
    "formel": ("Formel-Spezialfälle", "6 Warteschlangenformeln an vereinfachten Anlagen, Mittel mit Bandbreite",
               "einzelne Zeiten; alles, was die vereinfachten Anlagen nicht enthalten (die vier Gleichstände der Liste, begrenzter Puffer größer 0)"),
    "bez": ("Prüfbeziehungen", "7 Prüfbeziehungen mit Voraussetzungen: sechs vergleichen zwei Läufe, eine (B6) prüft einen Lauf auf umgeformter Eingabe",
            "ob ein einzelner Lauf richtig ist; Fehler, die beide Läufe gleich treffen"),
    "zweit": ("zweite Umsetzung", "eine zweite Programmfassung; Vergleich aller Zeiten, Spuren und Kennzahlen",
              "welche von zwei verschiedenen Fassungen stimmt; Stellen, an denen beide gleich entschieden haben"),
    "plaus": ("Plausibilität", "kein Absturz, keine Zeit vor der Ankunft, Kennzahlen in ihrem Wertebereich",
              "ob die Zahlen zur Beschreibung passen"),
}


def pruefe(art: str, sim, eingaben, seed: int = 0, andere=zweite_simulate) -> Befund:
    """Eine Prüfart auf eine Eingabefamilie anwenden (Handfälle und Formeln haben eigene Eingaben)."""
    if art == "hand":
        return handfaelle(sim)
    if art == "spur":
        return spurpruefer(sim, eingaben)
    if art == "regeln":
        return spurregeln(sim, eingaben)
    if art == "formel":
        return spezialfaelle(sim)
    if art == "bez":
        return beziehungen(sim, eingaben, seed)
    if art == "zweit":
        return vergleich(sim, eingaben, andere)
    if art == "plaus":
        return plausibel(sim, eingaben)
    raise ValueError(f"unbekannte Prüfart: {art}")
