"""Konstanten: Verteilungen der Eingaben, Regler, Farben und Voreinstellungen. Alle Anlagenwerte sind Annahmen."""

LKW_JE_EINGABE = 60
AUSFALL_EINTRAEGE = 80
AUSFALL_KURZ = 2
SPUREN_WAHL = (1, 2, 3)
PUFFER_WAHL = (0, 1, 3, 50)
EINSCHWING_WAHL = (0, 5)
ANTEIL_MIT_AUSFAELLEN = 0.75
ANTEIL_EILIG = 0.25

# Eingabeart „feine Ticks“ (1 Tick = 0,000001 min): exponentielle Zeiten mit diesen Mitteln in Minuten
FEIN_ABSTAND_MIN, FEIN_GATE_JE_SPUR_MIN, FEIN_KRAN_MIN, FEIN_LAUFZEIT_MIN, FEIN_REPARATUR_MIN = 2.0, 1.6, 1.6, 12.0, 3.0
# Eingabeart „ganze Minuten“ (1 Tick = 1 min): gleichverteilte ganze Zahlen (von, bis)
MIN_ABSTAND, MIN_GATE_AB, MIN_KRAN, MIN_LAUFZEIT, MIN_REPARATUR = (0, 3), 1, (1, 3), (2, 9), (1, 4)   # Gate: 1 bis 2 + Spuren

ART_NAMEN = {"fein": "feine Ticks (0,000001 min)", "minuten": "ganze Minuten", "hand": "4 Handfälle"}
ZAHL_NAMEN = {4: "4 Handfälle", 10: "10", 50: "50", 150: "150", 500: "500"}
ZAHLEN = (4, 10, 50, 150, 500)                 # 4 steht für die vier Handfälle
DEFAULT_ZAHL = 150
ART_WAHL = ("fein", "minuten")
LISTE_NAMEN = {"voll": "voll (80 Einträge)", "kurz": "auf 2 Einträge gekürzt"}
LESART_NAMEN = {"referenz": "Referenz (Fassung 2)", "A": "Lesart A: gleich lang blockiert, kleinere Lkw-Nummer zuerst",
                "B": "Lesart B: gleichzeitig in den Puffer, Eiliger zuerst"}
KEIN_FEHLER = "keiner"
FEHLER_WAHL = (KEIN_FEHLER,) + tuple(f"f{i:02d}" for i in range(1, 25))
PRUEF_WAHL = ("hand", "spur", "regeln", "formel", "bez", "zweit", "plaus")
PRUEF_STANDARD = ("hand", "spur", "bez", "zweit", "plaus")
SEED_MAX = 999
DEFAULT_SEED = 7
SEED_HINWEIS = "Familie von Eingaben; 0 bis 999."

# Experiment „falsche Prüfbeziehung“: Handbeispiel in feinen Ticks (1 min = 1 000 000 Ticks)
_M = 1_000_000
BEISPIEL_CFG = {"lanes": 1, "buffer": 10, "warmup": 0}
BEISPIEL_LKW = ((0, 0, 1 * _M, 3 * _M), (10 * _M, 0, 1 * _M, 3 * _M))
BEISPIEL_LKW_KURZ = ((0, 0, 1 * _M, 2 * _M), (10 * _M, 0, 1 * _M, 3 * _M))
BEISPIEL_AUSFAELLE = ((5 * _M // 2, 5 * _M),)
FREQUENZ_EINGABEN = 2000                       # vorgerechnete Häufigkeiten je Eingabeart

FARBE_GATE = "#4c78a8"
FARBE_BLOCKIERT = "#e45756"
FARBE_PUFFER = "#b0b0b0"
FARBE_KRAN = "#2F6B65"
FARBE_REPARATUR = "#f2a900"
FARBE_FEIN = "#4c78a8"
FARBE_MINUTEN = "#2F6B65"
FARBE_ABWEICHEND = "#e45756"

# Voreinstellungen: alle Regler der Seitenleiste. Der Zufalls-Seed stand vor jeder Messung fest (siehe README).
_STANDARD = {"art": "fein", "zahl": DEFAULT_ZAHL, "liste": "voll", "lesart": "referenz", "fehler": KEIN_FEHLER,
             "pruef": PRUEF_STANDARD, "seed": DEFAULT_SEED}


def _preset(**abweichend):
    return dict(_STANDARD, **abweichend)


PRESETS = {
    "Alles grün": _preset(),
    "Nur die Handfälle": _preset(zahl=4),
    "Ganze Minuten": _preset(art="minuten"),
    "Kurze Ausfallliste": _preset(art="minuten", liste="kurz"),
    "Zwei Lesarten": _preset(art="minuten", lesart="A"),
    "Zwei Lesarten, feine Zeiten": _preset(lesart="A"),
    "Eingebaut: gesehen, nicht bemerkt": _preset(art="minuten", fehler="f09"),
    "Eingebaut: nie erreicht": _preset(art="minuten", fehler="f22"),
}
PRESET_HELP = {
    "Alles grün": "150 Eingaben mit feinen Zeiten, Referenzprogramm: alle gewählten Prüfungen bestehen. Welche Situationen kamen vor?",
    "Nur die Handfälle": "Geprüft wird nur mit den vier von Hand gerechneten Eingaben.",
    "Ganze Minuten": "150 Eingaben in ganzen Minuten: Jetzt treffen Ereignisse auf denselben Zeitpunkt.",
    "Kurze Ausfallliste": "Ganze Minuten, die Ausfallliste auf 2 Einträge gekürzt: Der Kran arbeitet nach der letzten Panne weiter.",
    "Zwei Lesarten": "Ganze Minuten, Lesart A einer offenen Stelle der ersten Beschreibung: Die Ausgabe ist anders.",
    "Zwei Lesarten, feine Zeiten": "Dieselbe Lesart A mit feinen Zeiten.",
    "Eingebaut: gesehen, nicht bemerkt": "Eingebauter Fehler f09: Die Ausgabe ist in vielen Eingaben anders, der Ablaufprüfer bleibt grün.",
    "Eingebaut: nie erreicht": "Eingebauter Fehler f22 mit voller Ausfallliste: Keine der 150 Eingaben erreicht die fehlerhafte "
                               "Regel.",
}
