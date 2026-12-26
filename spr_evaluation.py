"""Auswertung: Eingabefamilie und Programm zu einer Einstellung, Prüfläufe, Situationszählung, Experimente und Verdikte.

Die Verdikte sind reine Funktionen `(…) -> (Art, Text)`; die App ruft `getattr(st, Art)(Text)`. Das Modul läuft ohne die Datei
`spr_fehler.py`; sie wird nur geladen, wenn ein eingebauter Fehler gewählt ist.
"""

from dataclasses import dataclass

import spr_constants as C
import spr_eingaben as G
import spr_pruefungen as P
import spr_situationen as S
from spr_lesarten import LESARTEN
from spr_simulator import REFERENZ, Beobachter, simulate
from spr_zweite import simulate as zweite_simulate


@dataclass(frozen=True)
class Einstellung:
    art: str = "fein"
    zahl: int = C.DEFAULT_ZAHL            # 4 steht für die vier Handfälle
    liste: str = "voll"
    lesart: str = "referenz"
    fehler: str = C.KEIN_FEHLER
    pruef: tuple = C.PRUEF_STANDARD
    seed: int = C.DEFAULT_SEED


def normalisiere(e: Einstellung) -> Einstellung:
    """Bei den vier Handfällen wirken Eingabeart, Ausfallliste und Zufalls-Seed nicht; ein eingebauter Fehler ersetzt die Lesart."""
    pruef = tuple(a for a in C.PRUEF_WAHL if a in e.pruef)
    lesart = "referenz" if e.fehler != C.KEIN_FEHLER else e.lesart
    if e.zahl == 4:
        return Einstellung("hand", 4, "voll", lesart, e.fehler, pruef, 0)
    return Einstellung(e.art, e.zahl, e.liste, lesart, e.fehler, pruef, e.seed)


def familie_von(e: Einstellung) -> tuple:
    e = normalisiere(e)
    return G.familie(e.art, e.zahl, e.seed, e.liste)


def regeln_von(lesart: str = "referenz", fehler: str = C.KEIN_FEHLER):
    """Die Regeln des geprüften Programms: höchstens eine Einheit ist ersetzt."""
    if fehler != C.KEIN_FEHLER:
        import spr_fehler                 # nur hier: der Rest der Demo läuft ohne diese Datei
        return spr_fehler.REGELN[fehler]
    return LESARTEN[lesart]


def programm_name(lesart: str, fehler: str) -> str:
    if fehler != C.KEIN_FEHLER:
        return f"eingebauter Fehler {fehler}"
    return "Referenzprogramm" if lesart == "referenz" else f"Lesart {lesart}"


def _schluessel(cfg, trucks, failures):
    return (cfg["lanes"], cfg["buffer"], cfg["warmup"], tuple(trucks), tuple(failures))


def gemerkt(sim):
    """Das Programm mit Gedächtnis: dieselbe Eingabe wird nur einmal gerechnet."""
    speicher = {}

    def lauf(cfg, trucks, failures):
        k = _schluessel(cfg, trucks, failures)
        if k not in speicher:
            try:
                speicher[k] = (sim(cfg, trucks, failures), None)
            except Exception as fehler:
                speicher[k] = (None, fehler)
        ergebnis, fehler = speicher[k]
        if fehler is not None:
            raise fehler
        return ergebnis

    return lauf


def programm_von(regeln):
    return gemerkt(lambda cfg, trucks, failures: simulate(cfg, trucks, failures, regeln))


# ---------------------------------------------------------------------- Situationen und Abweichungen


@dataclass(frozen=True)
class Familiendaten:
    eingaben: tuple
    gesehen: tuple          # je Eingabe die Menge der Situationen (am Referenzlauf)
    referenz: tuple         # je Eingabe die Ausgabe des Referenzprogramms
    zaehlung: dict
    nie: list


def familiendaten(eingaben) -> Familiendaten:
    paare = [S.situationen(x) for x in eingaben]
    gesehen = tuple(p[0] for p in paare)
    zaehlung = S.zaehle(gesehen)
    return Familiendaten(tuple(eingaben), gesehen, tuple(p[1] for p in paare), zaehlung, S.nie_erzeugt(zaehlung))


def ausgabe_oder_none(sim, x):
    try:
        return sim(x.cfg, x.trucks, x.failures)
    except Exception:
        return None


def abweichende(sim, daten: Familiendaten) -> list:
    """Nummern der Eingaben, in denen die Ausgabe (Zeiten, Spuren oder Kennzahlen) von der Referenz abweicht (oder das Programm abbricht)."""
    nummern = []
    for i, (x, ref) in enumerate(zip(daten.eingaben, daten.referenz)):
        aus = ausgabe_oder_none(sim, x)
        if aus is None or P.erster_unterschied(ref, aus) is not None:
            nummern.append(i)
    return nummern


def nur_spur_abweichend(sim, daten: Familiendaten, nummern: list) -> int:
    """In wie vielen der abweichenden Eingaben sich nur Spurnummern unterscheiden (alle Zeiten und Kennzahlen gleich)."""
    zahl = 0
    for i in nummern:
        aus = ausgabe_oder_none(sim, daten.eingaben[i])
        if aus is not None and P.erster_unterschied(daten.referenz[i], aus, P.ZEITFELDER) is None:
            zahl += 1
    return zahl


@dataclass(frozen=True)
class Analyse:
    einstellung: Einstellung
    daten: Familiendaten
    befunde: dict                # Prüfart -> Befund, in der Reihenfolge der Auswahl
    abweichend: list
    formelzeilen: list | None


def analyse(e: Einstellung, daten: Familiendaten | None = None) -> Analyse:
    """Alle gewählten Prüfarten auf das gewählte Programm und die gewählte Eingabefamilie."""
    e = normalisiere(e)
    daten = daten or familiendaten(familie_von(e))
    sim = programm_von(regeln_von(e.lesart, e.fehler))
    befunde, formelzeilen = {}, None
    for art in e.pruef:
        if art == "formel":
            try:
                formelzeilen = P.formeltabelle(sim)
                befunde[art] = P.befund_formeln(formelzeilen)
            except Exception as fehler:
                befunde[art] = P.Befund(False, len(P.FORMELN), len(P.FORMELN), 0, f"Absturz: {type(fehler).__name__}")
        else:
            befunde[art] = P.pruefe(art, sim, daten.eingaben, e.seed)
    abweichend = [] if e.lesart == "referenz" and e.fehler == C.KEIN_FEHLER else abweichende(sim, daten)
    return Analyse(e, daten, befunde, abweichend, formelzeilen)


# ---------------------------------------------------------------------- Matrix der Situationen und Verlauf


def spalten_der_matrix(e: Einstellung) -> dict:
    """Die drei Spalten: die vier Handfälle und beide Eingabearten mit der gewählten Zahl, Ausfallliste und dem Seed."""
    n = C.DEFAULT_ZAHL if e.zahl == 4 else e.zahl
    spalten = {"hand": familiendaten(G.handfall_eingaben())}
    for art in C.ART_WAHL:
        spalten[art] = familiendaten(G.familie(art, n, e.seed, e.liste))
    return spalten


def matrixzeilen(spalten: dict) -> list:
    return [{"kennung": k, "gruppe": S.GRUPPE[k], "situation": S.NAME[k],
             **{name: d.zaehlung[k] for name, d in spalten.items()}} for k, _, _ in S.SITUATIONEN]


def verlauf(daten: Familiendaten) -> list:
    return S.erreicht_nach(daten.gesehen)


# ---------------------------------------------------------------------- Experiment: Ausfallliste kürzen


def listenvergleich(zahl: int, seed: int) -> list:
    """Je Eingabeart und Listenlänge: wie oft die Liste aufgebraucht wird und was der Ablaufprüfer an der Referenz meldet."""
    zeilen = []
    for art in C.ART_WAHL:
        for liste in ("voll", "kurz"):
            eingaben = G.familie(art, zahl, seed, liste)
            daten = familiendaten(eingaben)
            zeilen.append({"art": art, "liste": liste, "eingaben": len(eingaben),
                           "mit_liste": sum(bool(x.failures) for x in eingaben),
                           "aufgebraucht": daten.zaehlung["S16"],
                           "nie": len(daten.nie),
                           "spur_meldet": P.spurpruefer(simulate, eingaben).gemeldet})
    return zeilen


def arbeit_gegen_liste(art: str) -> tuple:
    """(Arbeitsminuten, bei denen die volle Liste im Mittel aufgebraucht wäre; Kranarbeit von 60 Lkw im Mittel in Minuten).

    Aus den Verteilungen der Eingabeart gerechnet, nicht gemessen."""
    if art == G.FEIN:
        return C.AUSFALL_EINTRAEGE * C.FEIN_LAUFZEIT_MIN, C.LKW_JE_EINGABE * C.FEIN_KRAN_MIN
    return C.AUSFALL_EINTRAEGE * sum(C.MIN_LAUFZEIT) / 2, C.LKW_JE_EINGABE * sum(C.MIN_KRAN) / 2


def groesste_arbeit_und_liste(eingaben) -> tuple:
    """(größte Kranarbeit einer Eingabe, kleinste Summe der Laufzeiten einer vorhandenen Liste), in Minuten."""
    arbeit = max(sum(t[3] for t in x.trucks) * x.tick_min for x in eingaben)
    summen = [sum(a for a, _ in x.failures) * x.tick_min for x in eingaben if x.failures]
    return arbeit, min(summen) if summen else None


# ---------------------------------------------------------------------- Experiment: zwei Lesarten

ALTE_PRUEFARTEN = ("hand", "spur", "bez", "plaus")      # ohne Spurnummern, ohne zweite Umsetzung (Formeln auf Wahl)


@dataclass(frozen=True)
class Lesartbefund:
    lesart: str
    art: str
    eingaben: int
    abweichend: list
    alt: dict                      # Prüfart -> Befund
    zweit: object
    regeln_gemeldet_in: int        # in wie vielen der abweichenden Eingaben die Spurnummern-Regeln melden
    regeln_gemeldet_sonst: int     # Meldungen der Regeln in nicht abweichenden Eingaben


def lesartbefund(lesart: str, art: str, daten: Familiendaten, seed: int) -> Lesartbefund:
    sim = programm_von(LESARTEN[lesart])
    abw = abweichende(sim, daten)
    alt = {a: P.pruefe(a, sim, daten.eingaben, seed) for a in ALTE_PRUEFARTEN}
    zweit = P.vergleich(sim, daten.eingaben)
    meldet = {i for i, x in enumerate(daten.eingaben)
              if P.sicher(lambda y: P.pruefe_spurregeln(y.cfg, y.trucks, y.failures, P.lauf(sim, y)), x) is not None}
    menge = set(abw)
    return Lesartbefund(lesart, art, len(daten.eingaben), abw, alt, zweit, len(meldet & menge), len(meldet - menge))


class _ReparaturProtokoll(Beobachter):
    """Merkt sich je Lkw die Reparaturen während seiner Zeit am Kran (für das Ablaufbild)."""

    def __init__(self):
        self.reparaturen = {}

    def kran_beginn(self, ablauf, i, t, uhr_davor, uhr_danach, reparaturen):
        self.reparaturen[i] = list(reparaturen)


def lauf_mit_reparaturen(regeln, x) -> tuple:
    """(Ausgabe, {Lkw: [(Anfang, Dauer), …]}) eines Laufs; (None, {}), wenn das Programm abbricht."""
    protokoll = _ReparaturProtokoll()
    try:
        return simulate(x.cfg, x.trucks, x.failures, regeln, protokoll), protokoll.reparaturen
    except Exception:
        return None, {}


def unterschiede(ref, aus, trucks) -> list:
    """Je Lkw mit Unterschied: Nummer, Eil-Kennzeichen und die Werte beider Ausgaben."""
    zeilen = []
    for i, (a, b) in enumerate(zip(ref["records"], aus["records"])):
        if any(a[f] != b[f] for f in P.ALLE_FELDER):
            zeilen.append({"lkw": i, "eilig": bool(trucks[i][1]), "referenz": a, "programm": b})
    return zeilen


def erste_abweichung(sim, daten: Familiendaten, nummern: list):
    """Die erste abweichende Eingabe: (Nummer, Eingabe, Referenzausgabe, Ausgabe) oder None."""
    for i in nummern:
        aus = ausgabe_oder_none(sim, daten.eingaben[i])
        if aus is not None:
            return i, daten.eingaben[i], daten.referenz[i], aus
    return None


def fenster_start(ref, aus, n: int, breite: int) -> int:
    """Erster Lkw des Ausschnitts: etwas vor dem ersten Lkw, dessen Datensatz abweicht."""
    if aus is not None:
        for i, (a, b) in enumerate(zip(ref["records"], aus["records"])):
            if any(a[f] != b[f] for f in P.ALLE_FELDER):
                return max(0, min(i - breite // 3, n - breite))
    return 0


# ---------------------------------------------------------------------- Experiment: die falsche Prüfbeziehung


def handbeispiel() -> dict:
    """Zwei Lkw, ein Ausfall: erste Kranarbeit 3 statt 2 min."""
    lang = simulate(C.BEISPIEL_CFG, C.BEISPIEL_LKW, C.BEISPIEL_AUSFAELLE)
    kurz = simulate(C.BEISPIEL_CFG, C.BEISPIEL_LKW_KURZ, C.BEISPIEL_AUSFAELLE)
    return {"lang": lang, "kurz": kurz}


def beziehung_zaehlen(eingaben, seed: int, ohne_ausfaelle: bool) -> dict:
    """In wie vielen Eingaben „kürzer“ bzw. „ein Pufferplatz mehr“ am Referenzprogramm anschlägt (eine Spur, eine Klasse)."""
    kuerzer = puffer = 0
    for i, x in enumerate(eingaben):
        zufall = P.kuerzungszufall(seed, i, len(x.trucks))
        kuerzer += P.bez_kuerzer(simulate, x, zufall, ohne_ausfaelle=ohne_ausfaelle) is not None
        puffer += P.bez_pufferplatz(simulate, x, zufall, ohne_ausfaelle=ohne_ausfaelle) is not None
    return {"kuerzer": kuerzer, "puffer": puffer}


def belegzeiten_aus_arbeit(trucks, failures) -> list:
    """Wie lange jeder Lkw den Kran belegt, wenn der Kran in Nummernfolge bedient: Arbeit plus die Reparaturen der Ausfälle, deren
    Schwelle in seinen Abschnitt der aufgelaufenen Arbeit fällt. Hängt nur an der Arbeit davor, nicht an Uhrzeiten."""
    schwellen = P.ausfallschwellen(failures)
    gearbeitet, belegt = 0, []
    for _, _, _, arbeit in trucks:
        belegt.append(arbeit + P.reparaturen_zwischen(schwellen, gearbeitet, gearbeitet + arbeit))
        gearbeitet += arbeit
    return belegt


def rekursion_eine_spur(trucks, puffer: int, belegt: list) -> list:
    """Eine Spur, eine Klasse, ohne Ereignisliste: je Lkw (gate_start, gate_end, gate_leave, crane_start, crane_end).

    gate_start_i = max(a_i, gate_leave_{i-1}); gate_end_i = gate_start_i + g_i;
    gate_leave_i = max(gate_end_i, crane_start_{i-K}) für K ≥ 1 und max(gate_end_i, crane_end_{i-1}) für K = 0;
    crane_start_i = max(gate_leave_i, crane_end_{i-1}); crane_end_i = crane_start_i + belegt_i."""
    zeilen = []
    for i, (ankunft, _, gate, _) in enumerate(trucks):
        beginn = max(ankunft, zeilen[i - 1][2] if i else 0)
        ende = beginn + gate
        if puffer == 0:
            weg = max(ende, zeilen[i - 1][4] if i else 0)
        else:
            weg = max(ende, zeilen[i - puffer][3] if i >= puffer else 0)
        kran_beginn = max(weg, zeilen[i - 1][4] if i else 0)
        zeilen.append((beginn, ende, weg, kran_beginn, kran_beginn + belegt[i]))
    return zeilen


# ---------------------------------------------------------------------- Gegenüberstellung: auch die Prüfung hatte eine Lücke

# Beispiel eines Gegenlesers: richtige Ausgabe und eine falsche, in der sich ein gerade fertiger Lkw an einem blockierten vorbeidrängt.
LUECKE_CFG = {"lanes": 2, "buffer": 0, "warmup": 0}
LUECKE_LKW = ((0, 0, 1, 10), (0, 0, 2, 1), (0, 0, 10, 1))


def luecke_ausgaben() -> tuple:
    richtig = simulate(LUECKE_CFG, LUECKE_LKW, ())
    zeilen = ((0, 0, 1, 1, 1, 11), (1, 0, 2, 12, 12, 13), (0, 1, 11, 11, 11, 12))
    records = [dict(zip(P.ALLE_FELDER, z)) for z in zeilen]
    falsch = {"records": records, "kpi": P.soll_kennzahlen(LUECKE_CFG, LUECKE_LKW, (), records)}
    return richtig, falsch


def luecke_befund() -> dict:
    """Was die alte und die neue Fassung des Ablaufprüfers und die Spurnummern-Regeln zu beiden Ausgaben sagen."""
    richtig, falsch = luecke_ausgaben()
    alt = tuple((k, n, s, P.inv_nur_blockierte_untereinander if k == "I9" else f) for k, n, s, f in P.INVARIANTEN)
    aus = {}
    for name, ausgabe in (("richtig", richtig), ("falsch", falsch)):
        argumente = (LUECKE_CFG, LUECKE_LKW, (), ausgabe)
        aus[name] = {"alt": P.erste_verletzung(alt, *argumente), "neu": P.pruefe_spur(*argumente),
                     "regeln": P.pruefe_spurregeln(*argumente)}
    return aus


# ---------------------------------------------------------------------- Matrix Fehler mal Prüfart (nur mit spr_fehler)

ZUSTAENDE = ("nicht erreicht", "erreicht, nicht bemerkt", "bemerkt")
NICHT_ERREICHT, GESEHEN, BEMERKT = 0, 1, 2
MATRIX_ARTEN = ("hand", "spur", "regeln", "formel", "bez", "zweit", "plaus")
OHNE_ART = ("hand", "formel")                  # diese Prüfarten haben eigene Eingaben


def zellenschluessel(art: str, eingabeart: str | None) -> str:
    return art if art in OHNE_ART else f"{art}:{eingabeart}"


def zelle(regeln, art: str, eingaben, referenz, seed: int) -> int:
    """Zustand eines Paars aus Programm und Prüfart. „Erreicht“ heißt: Bei mindestens einem Aufruf, den die Prüfung macht, ist die
    Ausgabe anders als die der Referenz auf derselben Eingabe."""
    erreicht = [False]
    programm = programm_von(regeln)

    def beobachtet(cfg, trucks, failures):
        soll = referenz(cfg, trucks, failures)
        try:
            aus = programm(cfg, trucks, failures)
        except Exception:
            erreicht[0] = True
            raise
        if not erreicht[0] and P.erster_unterschied(soll, aus) is not None:
            erreicht[0] = True
        return aus

    befund = P.pruefe(art, beobachtet, eingaben, seed)
    if not befund.bestanden:
        return BEMERKT
    # Eine Prüfung ohne Meldung kann vor dem ersten abweichenden Aufruf nicht abbrechen: sie läuft über alle Eingaben.
    return GESEHEN if erreicht[0] else NICHT_ERREICHT


def referenzprogramm():
    return programm_von(REFERENZ)


def programm_von_zweite():
    return gemerkt(zweite_simulate)


def beispiel_eingabe(trucks, cfg=None, failures=None, tick_min: float = 1e-6):
    """Eine feste Eingabe (ohne weitere Angaben: das Handbeispiel zur Prüfbeziehung in feinen Ticks)."""
    return G.Eingabe(dict(cfg or C.BEISPIEL_CFG), tuple(trucks),
                     C.BEISPIEL_AUSFAELLE if failures is None else tuple(failures), tick_min)


def i9_ohne_folgen(programme: dict, familien: list) -> dict:
    """Auf wie vielen Ausgaben meldet der Ablaufprüfer mit alter und neuer Fassung von I9 verschieden?"""
    alt = tuple((k, n, s, P.inv_nur_blockierte_untereinander if k == "I9" else f) for k, n, s, f in P.INVARIANTEN)
    ausgaben = verschieden = 0
    for regeln in programme.values():
        for eingaben in familien:
            for x in eingaben:
                aus, _ = lauf_mit_reparaturen(regeln, x)
                if aus is None:
                    continue
                ausgaben += 1
                argumente = (x.cfg, x.trucks, x.failures, aus)
                verschieden += (P.erste_verletzung(alt, *argumente) is None) != (P.pruefe_spur(*argumente) is None)
    return {"ausgaben": ausgaben, "verschieden": verschieden}


# ====================================================================== Texte für Zahlen


def anzahl(n: int, einzahl: str, mehrzahl: str) -> str:
    return f"{n} {einzahl if n == 1 else mehrzahl}"


def zahl_de(x: float, stellen: int = 1) -> str:
    return f"{x:.{stellen}f}".replace(".", ",")


def zeit_text(ticks: int, tick_min: float) -> str:
    """Eine Zeit in Minuten, mit so vielen Stellen, wie die Eingabeart sie hat."""
    if tick_min >= 1:
        return f"{ticks}"
    return zahl_de(ticks * tick_min, 6)


# ====================================================================== Verdikte (reine Funktionen)


def satz_situationen(nie: int, gesamt: int) -> str:
    if nie == 0:
        return f"jede der {gesamt} Situationen dieser Liste kam mindestens einmal vor"
    if nie == 1:
        return f"1 von {gesamt} Situationen dieser Liste kam nie vor"
    return f"{nie} von {gesamt} Situationen dieser Liste kamen nie vor"


def satz_nie(nie: int) -> str:
    if nie == 0:
        return "keine Situation fehlt"
    if nie == 1:
        return "1 Situation kam nie vor"
    return f"{nie} Situationen kamen nie vor"


def verdikt_kern(gemeldet: list, geprueft: list, nie: int, gesamt: int, abweichend: int, eingaben: int,
                 programm: str, familie_geprueft: bool = True) -> tuple[str, str]:
    """`gemeldet` und `geprueft` sind Namen von Prüfarten; `abweichend` zählt Eingaben mit anderer Ausgabe als die Referenz.
    `nie` zählt Situationen, die in der Familie nie vorkamen; `familie_geprueft` ist falsch, wenn keine gewählte Prüfart die Familie benutzt hat."""
    abw = ""
    if programm != "Referenzprogramm":
        if abweichend == 0:
            abw = (f" Das geprüfte Programm ({programm}) gibt in keiner der {eingaben} Eingaben der Familie etwas anderes aus als die "
                   "Referenz.")
        else:
            abw = (f" Das geprüfte Programm ({programm}) weicht in {abweichend} von {eingaben} Eingaben der Familie von der Referenz "
                   "ab.")
    if not geprueft:
        return "warning", "**Keine Prüfart gewählt:** Es wurde nichts geprüft; nur gezählt, was die Eingaben erzeugen: " + \
            satz_situationen(nie, gesamt) + "." + abw
    if gemeldet:
        return "error", (f"**Gemeldet hat:** {', '.join(gemeldet)} (gewählt: {anzahl(len(geprueft), 'Prüfart', 'Prüfarten')}). "
                         "Eine Meldung heißt: Ausgabe, Prüfung oder Vergleichsprogramm passen nicht zusammen; welche Seite falsch "
                         "ist, sagt sie nicht von selbst." + abw)
    kopf = f"**Alle gewählten Prüfungen bestanden.** In den {eingaben} Eingaben der Familie gilt: " + satz_situationen(nie, gesamt) + "."
    if nie:
        folge = (" Prüfungen auf dieser Familie sagen darüber nichts; Handfälle und Formel-Spezialfälle haben eigene Eingaben." if familie_geprueft
                 else " Keine gewählte Prüfart hat diese Familie benutzt; sie dient hier nur zum Zählen.")
        return "warning", kopf + folge + abw
    return "info", kopf + " Auch das heißt nur: nicht widerlegt, denn die Liste ist nicht vollständig und die Prüfungen sehen nicht alles." \
        + abw


def verdikt_lesart(abw_fein: int, abw_min: int, n: int, alt_gemeldet: list, zweit_min: int, regeln_in: int,
                   regeln_sonst: int) -> tuple[str, str]:
    abw = f"Mit feinen Zeiten weicht die Lesart in {abw_fein} von {n} Eingaben ab, mit ganzen Minuten in {abw_min} von {n}."
    if abw_fein + abw_min == 0:
        return "info", abw + " In diesen Eingaben war die offene Stelle ohne Wirkung; über sie sagt das Ergebnis nichts."
    if alt_gemeldet:
        return "warning", abw + f" Von den Prüfungen ohne Spurnummer meldet: {', '.join(alt_gemeldet)}."
    zweit = (f" Der Vergleich mit der zweiten Umsetzung meldet {anzahl(zweit_min, 'Eingabe', 'Eingaben')} in ganzen Minuten, weil "
             "ihr Autor an dieser Stelle wie die Referenz entschieden hat."
             ) if zweit_min else " Auch der Vergleich mit der zweiten Umsetzung meldet nichts."
    text = abw + " Handfälle, Ablaufprüfer, Prüfbeziehungen und Plausibilität melden nichts." + zweit
    abweichend = abw_fein + abw_min
    if regeln_in == abweichend and regeln_sonst == 0:
        wo = "in der einen abweichenden Eingabe" if abweichend == 1 else f"in allen {abweichend} abweichenden Eingaben"
        text += f" Die Spurnummern-Regeln melden {wo} und in keiner anderen. Sie wurden für genau diese Stellen geschrieben."
    else:
        text += (f" Die Spurnummern-Regeln melden in {regeln_in} von {abweichend} abweichenden Eingaben"
                 + (f" und in {regeln_sonst} nicht abweichenden." if regeln_sonst else "."))
    return "warning", text


def verdikt_liste(zeilen: list) -> tuple[str, str]:
    voll = {z["art"]: z for z in zeilen if z["liste"] == "voll"}
    kurz = {z["art"]: z for z in zeilen if z["liste"] == "kurz"}
    meldungen = sum(z["spur_meldet"] for z in zeilen)
    teile = ", ".join(f"{C.ART_NAMEN[a].split(' (')[0]}: {voll[a]['aufgebraucht']} → {kurz[a]['aufgebraucht']} von "
                      f"{kurz[a]['eingaben']}" for a in voll)
    text = f"Liste aufgebraucht und danach ein weiterer Kranbeginn, volle Liste → 2 Einträge: {teile}."
    if meldungen:
        return "error", text + f" Der Ablaufprüfer meldet dabei am Referenzprogramm {anzahl(meldungen, 'Eingabe', 'Eingaben')}."
    if sum(z["aufgebraucht"] for z in voll.values()) == 0:
        return "warning", text + " Mit voller Liste kam diese Regel nie zur Anwendung; der Ablaufprüfer war in allen vier Fällen grün."
    return "info", text + " Der Ablaufprüfer war am Referenzprogramm in allen vier Fällen grün."


def verdikt_beziehung(mit: dict, ohne: dict, eingaben: int) -> tuple[str, str]:
    """`mit`/`ohne`: Zählungen {"kuerzer", "puffer"} mit bzw. ohne Ausfälle; `eingaben` je Zählung."""
    text = (f"„Kürzere Zeiten machen keinen Lkw später fertig“ schlägt am Referenzprogramm mit Ausfällen in {mit['kuerzer']} von "
            f"{eingaben} Eingaben an, ohne Ausfälle in {ohne['kuerzer']} von {eingaben}. „Ein Pufferplatz mehr“: {mit['puffer']} "
            f"bzw. {ohne['puffer']}.")
    if mit["kuerzer"] and not ohne["kuerzer"]:
        return "warning", text + (" Das Handbeispiel zeigt: Auch ein richtiges Programm verletzt die Beziehung, sobald Ausfälle an der Arbeitszeit "
                                 "hängen.")
    if ohne["kuerzer"]:
        return "error", text + " Auch ohne Ausfälle schlägt sie an: Dann stimmt die Beziehung oder das Programm nicht."
    return "info", text + " In diesen Eingaben kam der Gegenfall nicht vor; das beweist die Beziehung nicht."


def verdikt_gegenprobe(unterschied_nummern: int, eingaben: int, programm: str) -> tuple[str, str]:
    if unterschied_nummern == 0:
        return "success", (f"Geprüftes Programm ({programm}) und zweite Umsetzung stimmen in allen {eingaben} Eingaben je Zeit, Spur "
                           "und Kennzahl überein. Gemeinsam falsche Entscheidungen zeigt dieser Vergleich nicht.")
    return "warning", (f"Geprüftes Programm ({programm}) und zweite Umsetzung unterscheiden sich in {unterschied_nummern} von "
                       f"{eingaben} Eingaben. Der Vergleich sagt, **dass** zwei Fassungen verschieden sind, nicht welche stimmt.")
