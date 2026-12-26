"""Verdikte als reine Funktionen: Art und Zahlen an handgesetzten Werten, Grammatik bei 0, 1 und mehr."""

import pytest

import spr_evaluation as E

ZEILEN_LISTE = [
    {"art": "fein", "liste": "voll", "aufgebraucht": 0, "eingaben": 150, "spur_meldet": 0},
    {"art": "fein", "liste": "kurz", "aufgebraucht": 116, "eingaben": 150, "spur_meldet": 0},
    {"art": "minuten", "liste": "voll", "aufgebraucht": 0, "eingaben": 150, "spur_meldet": 0},
    {"art": "minuten", "liste": "kurz", "aufgebraucht": 1, "eingaben": 150, "spur_meldet": 0},
]


@pytest.mark.parametrize("nie,erwartet", [
    (0, "jede der 19 Situationen dieser Liste kam mindestens einmal vor"),
    (1, "1 von 19 Situationen dieser Liste kam nie vor"),
    (5, "5 von 19 Situationen dieser Liste kamen nie vor"),
])
def test_satz_situationen(nie, erwartet):
    assert E.satz_situationen(nie, 19) == erwartet


@pytest.mark.parametrize("nie,erwartet", [(0, "keine Situation fehlt"), (1, "1 Situation kam nie vor"),
                                          (5, "5 Situationen kamen nie vor")])
def test_satz_nie(nie, erwartet):
    assert E.satz_nie(nie) == erwartet


def test_anzahl_und_zahlen():
    assert E.anzahl(1, "Eingabe", "Eingaben") == "1 Eingabe" and E.anzahl(0, "Eingabe", "Eingaben") == "0 Eingaben"
    assert E.zahl_de(1.25, 2) == "1,25"
    assert E.zeit_text(7, 1.0) == "7" and E.zeit_text(2_500_000, 1e-6) == "2,500000"


def test_verdikt_gruen_mit_luecken_ist_eine_warnung_und_sagt_nie_richtig():
    art, text = E.verdikt_kern([], ["Handfälle"], 5, 19, 0, 150, "Referenzprogramm")
    assert art == "warning" and "5 von 19 Situationen dieser Liste kamen nie vor" in text and "In den 150 Eingaben der Familie" in text
    assert "richtig" not in text and "weicht" not in text and "eigene Eingaben" in text


def test_verdikt_gruen_ohne_pruefung_der_familie_sagt_nur_dass_gezaehlt_wurde():
    art, text = E.verdikt_kern([], ["Handfälle"], 5, 19, 0, 150, "Referenzprogramm", familie_geprueft=False)
    assert art == "warning" and "nur zum Zählen" in text and "Prüfungen auf dieser Familie" not in text


def test_verdikt_gruen_ohne_luecken_bleibt_zurueckhaltend():
    art, text = E.verdikt_kern([], ["Handfälle"], 0, 19, 0, 150, "Referenzprogramm")
    assert art == "info" and "nur: nicht widerlegt" in text


def test_verdikt_meldung_nennt_die_pruefart_und_laesst_die_seite_offen():
    art, text = E.verdikt_kern(["zweite Umsetzung"], ["Handfälle", "zweite Umsetzung"], 1, 19, 67, 150, "Lesart A")
    assert art == "error" and "**Gemeldet hat:** zweite Umsetzung (gewählt: 2 Prüfarten)" in text
    assert "welche Seite falsch ist, sagt sie nicht" in text and "weicht in 67 von 150" in text
    assert "1 Prüfart)" in E.verdikt_kern(["x"], ["x"], 1, 19, 0, 4, "Referenzprogramm")[1]


def test_verdikt_ohne_pruefart():
    art, text = E.verdikt_kern([], [], 5, 19, 0, 150, "Referenzprogramm")
    assert art == "warning" and "nichts geprüft" in text and "Alle gewählten" not in text


def test_verdikt_programm_ohne_abweichung_meldet_keine_wirkung():
    _, text = E.verdikt_kern([], ["Handfälle"], 5, 19, 0, 150, "eingebauter Fehler f22")
    assert "in keiner der 150 Eingaben" in text


def test_verdikt_lesart():
    art, text = E.verdikt_lesart(0, 67, 150, [], 67, 67, 0)
    assert art == "warning" and "in 0 von 150" in text and "in 67 von 150" in text
    assert "weil ihr Autor an dieser Stelle wie die Referenz entschieden hat" in text
    assert "melden in allen 67 abweichenden Eingaben und in keiner anderen" in text
    einzahl = E.verdikt_lesart(0, 1, 10, [], 1, 1, 0)[1]
    assert "meldet 1 Eingabe in ganzen Minuten" in einzahl and "melden in der einen abweichenden Eingabe" in einzahl
    art, text = E.verdikt_lesart(0, 0, 150, [], 0, 0, 0)
    assert art == "info" and "ohne Wirkung" in text
    assert "meldet: Ablaufprüfer" in E.verdikt_lesart(0, 5, 150, ["Ablaufprüfer"], 0, 0, 0)[1]
    text = E.verdikt_lesart(1, 4, 150, [], 0, 3, 2)[1]
    assert "in 3 von 5 abweichenden Eingaben und in 2 nicht abweichenden" in text and "meldet nichts" in text


def test_verdikt_liste():
    art, text = E.verdikt_liste(ZEILEN_LISTE)
    assert art == "warning" and "feine Ticks: 0 → 116 von 150" in text and "ganze Minuten: 0 → 1 von 150" in text
    mit = [dict(z, spur_meldet=1 if i == 0 else 0) for i, z in enumerate(ZEILEN_LISTE)]
    art, text = E.verdikt_liste(mit)
    assert art == "error" and "1 Eingabe." in text
    mit = [dict(z, aufgebraucht=3) for z in ZEILEN_LISTE]
    assert E.verdikt_liste(mit)[0] == "info"


def test_verdikt_beziehung():
    art, text = E.verdikt_beziehung({"kuerzer": 419, "puffer": 0}, {"kuerzer": 0, "puffer": 0}, 4000)
    assert art == "warning" and "in 419 von 4000" in text and "Auch ein richtiges Programm verletzt die Beziehung" in text
    assert E.verdikt_beziehung({"kuerzer": 3, "puffer": 0}, {"kuerzer": 1, "puffer": 0}, 10)[0] == "error"
    art, text = E.verdikt_beziehung({"kuerzer": 0, "puffer": 0}, {"kuerzer": 0, "puffer": 0}, 10)
    assert art == "info" and "beweist die Beziehung nicht" in text


def test_verdikt_gegenprobe():
    art, text = E.verdikt_gegenprobe(0, 150, "Referenzprogramm")
    assert art == "success" and "alle 150" in text.replace("allen 150", "alle 150")
    art, text = E.verdikt_gegenprobe(3, 150, "Lesart A")
    assert art == "warning" and "in 3 von 150" in text and "nicht welche stimmt" in text
