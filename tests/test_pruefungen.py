"""Die Prüfarten: je Invariante und Spurregel eine gültige und eine verletzte Ausgabe von Hand, jede Prüfbeziehung mit ihren
Voraussetzungen, und der Nachweis, dass jede Prüfart überhaupt melden kann."""

import copy

import pytest

import spr_constants as C
import spr_eingaben as G
import spr_pruefungen as P
import spr_simulator as M
from conftest import ein, rechne, zeilen

# Gültige Grundlage: 1 Spur, K = 1, ein Ausfall nach 3 Minuten Arbeit.
#   Lkw 0 (0, normal, Gate 1, Kran 4): Gate 0-1, Kran 1-7 (Ausfall bei 4, Reparatur 2)
#   Lkw 1 (0, normal, Gate 1, Kran 1): Gate 1-2, Puffer 2-7, Kran 7-8
#   Lkw 2 (1, eilig,  Gate 1, Kran 1): Gate 2-3, blockiert 3-7, Puffer 7-8, Kran 8-9
E = ein(1, 1, [(0, 0, 1, 4), (0, 0, 1, 1), (3, 1, 1, 1)], [(3, 2)])
GUELTIG = rechne(E)


def verfaelscht(**aenderungen):
    """Kopie der gültigen Ausgabe mit geänderten Feldern, z. B. r1_gate_leave=3 oder kpi_crane_down=0."""
    aus = copy.deepcopy(GUELTIG)
    for name, wert in aenderungen.items():
        wo, feld = name.split("_", 1)
        if wo == "kpi":
            aus["kpi"][feld] = wert
        else:
            aus["records"][int(wo[1:])][feld] = wert
    return aus


def test_die_grundlage_ist_die_von_hand_gerechnete():
    assert [tuple(r[f] for f in P.ZEITFELDER) for r in GUELTIG["records"]] == [
        (0, 1, 1, 1, 7), (1, 2, 2, 7, 8), (3, 4, 7, 8, 9)]
    assert P.pruefe_spur(E.cfg, E.trucks, E.failures, GUELTIG) is None
    assert P.pruefe_spurregeln(E.cfg, E.trucks, E.failures, GUELTIG) is None


# je Invariante eine Verfälschung, die genau sie (neben anderen) verletzt
VERLETZUNGEN = {
    "I1": dict(r1_crane_end=None),
    "I2": dict(r0_gate_end=2),
    "I3": dict(r1_gate_leave=5, r1_crane_start=7, r2_gate_start=2),      # zwei Lkw zugleich in der einen Spur
    "I4": dict(r2_gate_start=4, r2_gate_end=5),                            # Spur bei 3 frei, Lkw 2 wartet
    "I5": dict(r1_crane_start=8, r1_crane_end=9, r2_crane_start=9, r2_crane_end=10),
    "I6": dict(r1_gate_leave=3),                                          # blockiert, obwohl der Puffer frei ist
    "I7": dict(r0_gate_start=1, r1_gate_start=0),
    "I8": dict(r1_crane_start=8, r2_crane_start=7),
    "I9": dict(r1_gate_leave=7, r2_gate_leave=6),
    "I10": dict(r0_crane_end=6),
    "I11": dict(kpi_crane_down=0),
}


def test_jede_invariante_hat_eine_verletzung():
    assert [k for k, *_ in P.INVARIANTEN] == list(VERLETZUNGEN)


@pytest.mark.parametrize("kennung", list(VERLETZUNGEN))
def test_invariante_meldet_die_verfaelschte_ausgabe(kennung):
    aus = verfaelscht(**VERLETZUNGEN[kennung])
    assert kennung in P.verletzte_invarianten(P.INVARIANTEN, E.cfg, E.trucks, E.failures, aus)


def test_spurpruefer_nennt_die_erste_verletzung():
    meldung = P.pruefe_spur(E.cfg, E.trucks, E.failures, verfaelscht(**VERLETZUNGEN["I10"]))
    assert meldung.startswith("I10:") or meldung.startswith("I5:")


def test_zustaende_halboffen():
    lagen = {t: rest for t, *rest in P.zustaende(E.trucks, GUELTIG["records"])}
    # Anzahlen: am Gate, im Puffer, am Kran, wartend vor dem Gate, wartend nach dem Gate, blockierend
    assert lagen[3] == [1, 1, 1, 0, 1, 0]       # Lkw 2 beginnt am Gate, Lkw 1 wartet im Puffer
    assert lagen[4] == [1, 1, 1, 0, 2, 1]       # Lkw 2 ist fertig und blockiert die Spur
    assert lagen[7] == [0, 1, 1, 0, 1, 0]       # Lkw 1 am Kran, Lkw 2 rückt in den Puffer


def test_ausfallschwellen_und_grenzen():
    s = P.ausfallschwellen(((3, 2), (4, 1)))
    assert s == [(3, 2), (7, 1)]
    assert P.reparaturen_zwischen(s, 0, 3) == 0          # genau am Ende: nächste Arbeit
    assert P.reparaturen_zwischen(s, 3, 4) == 2          # genau am Anfang: diese Arbeit
    assert P.reparaturen_zwischen(s, 0, 20) == 3


# ---------------------------------------------------------------------- Spurnummern-Regeln: jede meldet allein


def nur_diese(kennung, e, aus):
    assert P.pruefe_spur(e.cfg, e.trucks, e.failures, aus) is None, "Ablaufprüfer soll schweigen"
    assert P.verletzte_invarianten(P.SPURREGELN, e.cfg, e.trucks, e.failures, aus) == [kennung]


def test_r1_allein():
    """K = 0, zwei Spuren enden bei 5; falsch rückt zuerst die höhere Spur (kleinere Lkw-Nummer) nach."""
    e = ein(2, 0, [(0, 0, 1, 10), (0, 0, 5, 1), (0, 0, 4, 1)])
    richtig = rechne(e)
    from spr_lesarten import LESARTEN

    falsch = rechne(e, LESARTEN["A"])
    assert falsch != richtig
    nur_diese("R1", e, falsch)


def test_r2_allein():
    """Zwei freie Spuren, der Lkw bekommt die höhere."""
    e = ein(2, 5, [(0, 0, 3, 1)])
    aus = rechne(e)
    aus["records"][0]["gate_lane"] = 1
    nur_diese("R2", e, aus)


def test_r3_allein():
    """Beide verlassen das Gate bei 5 in den Puffer; falsch kommt die höhere Spur zuerst an den Kran."""
    e = ein(2, 1, [(0, 0, 1, 1), (0, 0, 5, 1), (0, 0, 4, 1)])
    richtig = rechne(e)
    # bei 1 folgt Lkw 2 in Spur 0; Lkw 2 (Spur 0) und Lkw 1 (Spur 1) enden beide bei 5, der Kran ist frei
    assert zeilen(richtig) == [(0, 0, 1, 1, 1, 2), (1, 0, 5, 5, 6, 7), (0, 1, 5, 5, 5, 6)]
    falsch = copy.deepcopy(richtig)
    r = falsch["records"]
    r[1]["crane_start"], r[1]["crane_end"], r[2]["crane_start"], r[2]["crane_end"] = 5, 6, 6, 7
    falsch["kpi"] = P.soll_kennzahlen(e.cfg, e.trucks, e.failures, r)
    nur_diese("R3", e, falsch)


def test_die_alte_i9_uebersieht_das_vordraengeln():
    import spr_evaluation as Ev

    befund = Ev.luecke_befund()
    assert befund["richtig"] == {"alt": None, "neu": None, "regeln": None}
    assert befund["falsch"]["alt"] is None and befund["falsch"]["regeln"] is None
    assert befund["falsch"]["neu"].startswith("I9:")
    richtig, falsch = Ev.luecke_ausgaben()
    assert [r["crane_end"] for r in richtig["records"]] == [11, 12, 13]
    assert [r["crane_end"] for r in falsch["records"]] == [11, 13, 12]


# ---------------------------------------------------------------------- Prüfbeziehungen mit Voraussetzungen

ZUFALL_ALLES = [0.0] * 200          # jede Dauer wird halbiert


def test_kuerzen_halbiert_abgerundet_mindestens_eins():
    assert P.gekuerzt([(0, 1, 5, 1), (2, 0, 4, 3)], [0.1, 0.9, 0.9, 0.2]) == ((0, 1, 2, 1), (2, 0, 4, 1))


def test_kuerzer_schadet_nie_gilt_nur_mit_den_voraussetzungen():
    """Handbeispiel: Mit Ausfall wird der zweite Lkw 5 min später fertig, wenn der erste kürzer ist."""
    e = G.Eingabe(dict(C.BEISPIEL_CFG), C.BEISPIEL_LKW, C.BEISPIEL_AUSFAELLE, 1e-6)
    # nur der erste Kranauftrag wird verkürzt: 3 min auf 2 min
    kurz = M.simulate(C.BEISPIEL_CFG, C.BEISPIEL_LKW_KURZ, C.BEISPIEL_AUSFAELLE)
    lang = M.simulate(C.BEISPIEL_CFG, C.BEISPIEL_LKW, C.BEISPIEL_AUSFAELLE)
    assert [r["crane_end"] for r in lang["records"]] == [9_000_000, 14_000_000]
    assert [r["crane_end"] for r in kurz["records"]] == [3_000_000, 19_000_000]
    assert P.spaeter_fertig(lang, kurz) == [1]
    assert P.bez_kuerzer(M.simulate, e, [0.9, 0.9, 0.9, 0.9]) is None


@pytest.mark.parametrize("name", ["bez_kuerzer", "bez_pufferplatz"])
def test_voraussetzungen_werden_hergestellt(name):
    aufrufe = []

    def spion(cfg, trucks, failures):
        aufrufe.append((cfg, trucks, failures))
        return M.simulate(cfg, trucks, failures)

    e = G.ziehe("minuten", 1, 3)
    getattr(P, name)(spion, e, ZUFALL_ALLES)
    for cfg, trucks, failures in aufrufe:
        assert cfg["lanes"] == 1 and not any(t[1] for t in trucks) and failures == ()
    aufrufe.clear()
    getattr(P, name)(spion, e._replace(failures=((3, 1),)), ZUFALL_ALLES, ohne_ausfaelle=False)
    assert all(f == ((3, 1),) for _, _, f in aufrufe)


def test_jede_beziehung_kann_melden():
    """Je Beziehung ein Programm, das sie verletzt."""
    e = G.ziehe("minuten", 7, 1)._replace(failures=((4, 2),))

    def kaputt(art):
        def sim(cfg, trucks, failures):
            aus = copy.deepcopy(M.simulate(cfg, trucks, failures))
            r = aus["records"]
            if art == "B1" and trucks[0][2] % 2 == 0:
                r[0]["crane_end"] += 1
            if art == "B2" and trucks[0][0] >= 64:
                r[0]["crane_end"] += 1
            if art == "B3" and all(t[1] for t in trucks):
                r[0]["crane_end"] += 1
            if art == "B4":
                r[0]["crane_end"] += sum(1 for _ in trucks) * (10 - trucks[0][3]) * 1000
            if art == "B5":
                r[0]["crane_end"] += 1000 * cfg["buffer"]
            if art == "B6" and cfg["buffer"] > 1000:
                aus["kpi"]["blocked_share"] = 0.1
            if art == "B7" and failures == P.NIE:
                r[0]["crane_end"] += 1
            return aus

        return sim

    lang = e._replace(trucks=((0, 0, 3, 4),) + tuple((t[0], t[1], t[2], 4) for t in e.trucks[1:]))
    zufall = ZUFALL_ALLES
    for kennung, _, _, funktion in P.BEZIEHUNGEN:
        eingabe = lang
        if kennung == "B1":
            eingabe = lang._replace(trucks=((0, 0, 1, 4),) + lang.trucks[1:])
        assert funktion(M.simulate, eingabe, zufall) is None, kennung
        assert funktion(kaputt(kennung), eingabe, zufall) is not None, kennung


# ---------------------------------------------------------------------- jede Prüfart kann melden


def test_plausibilitaet_meldet_unsinn():
    """Die Plausibilität meldet in der Fehlermatrix nie; dass sie melden kann, zeigt eine Zeit vor der Ankunft."""
    def vor_der_ankunft(cfg, trucks, failures):
        aus = copy.deepcopy(M.simulate(cfg, trucks, failures))
        aus["records"][-1]["gate_start"] = -1
        return aus

    def absturz(cfg, trucks, failures):
        raise ZeroDivisionError

    familie = G.familie("minuten", 5, 7)
    assert P.plausibel(M.simulate, familie).bestanden
    for programm in (vor_der_ankunft, absturz):
        b = P.plausibel(programm, familie)
        assert not b.bestanden and b.gemeldet == 5 and b.erste == 0


def test_plausibilitaet_meldet_kennzahl_ausserhalb():
    def anteil(cfg, trucks, failures):
        aus = copy.deepcopy(M.simulate(cfg, trucks, failures))
        aus["kpi"]["blocked_share"] = 1.5
        return aus

    assert not P.plausibel(anteil, G.familie("minuten", 3, 7)).bestanden


def test_handfaelle_und_vergleich_melden_ein_anderes_programm():
    from spr_simulator import programm

    ohne_vorrang = programm(M.REFERENZ.mit(waehle_lkw=lambda eilige, normale: (normale or eilige).popleft()))
    assert not P.handfaelle(ohne_vorrang).bestanden
    assert not P.vergleich(ohne_vorrang, G.familie("minuten", 20, 7)).bestanden


def test_formeln_bestehen_am_referenzprogramm_und_melden_falsches():
    zeilen = P.formeltabelle(M.simulate)
    assert [z["im_band"] for z in zeilen] == [True] * 6

    def doppelt(cfg, trucks, failures):
        aus = copy.deepcopy(M.simulate(cfg, trucks, failures))
        for r, t in zip(aus["records"], trucks):
            r["crane_end"] = r["crane_start"] + 2 * (r["crane_end"] - r["crane_start"]) + t[3] * 0
        aus["kpi"]["makespan"] = max(r["crane_end"] for r in aus["records"])
        return aus

    assert not P.befund_formeln(P.formeltabelle(doppelt, wiederholungen=3)).bestanden


def test_im_band():
    mittel, fehler, gut = P.im_band([1.0, 1.0, 1.0], 1.0, 0.0)
    assert (mittel, fehler, gut) == (1.0, 0.0, True)
    assert not P.im_band([1.1, 1.1, 1.1], 1.0, 0.05)[2]
    assert P.im_band([1.04, 1.04, 1.04], 1.0, 0.05)[2]


def test_befund_aus():
    assert P.befund_aus([None, None]) == P.Befund(True, 2, 0)
    assert P.befund_aus([None, "x", "y"]) == P.Befund(False, 3, 2, 1, "x")


def test_pruefarten_vollstaendig():
    assert list(P.PRUEFARTEN) == list(C.PRUEF_WAHL)
    for art in C.PRUEF_WAHL:
        if art != "formel":
            assert P.pruefe(art, M.simulate, G.familie("minuten", 10, 7)).bestanden, art
    with pytest.raises(ValueError):
        P.pruefe("x", M.simulate, ())


@pytest.mark.parametrize("art", C.ART_WAHL)
def test_referenzprogramm_besteht_alle_pruefarten_ohne_formeln_auf_der_familie(art):
    familie = G.familie(art, 150, 7)
    for pruefart in ("spur", "regeln", "bez", "zweit", "plaus"):
        assert P.pruefe(pruefart, M.simulate, familie, 7).bestanden, pruefart


# ---------------------------------------------------------------------- Randfälle der Beschreibung


@pytest.mark.parametrize("e", [
    ein(1, 0, []),
    ein(2, 3, [], [(3, 1)], w=5),
    ein(1, 0, [(0, 0, 1, 1)], w=1),
    ein(3, 0, [(0, 1, 1, 1)] * 7, [(1, 1)] * 3),
    ein(1, 0, [(0, 0, 1, 1), (0, 0, 1, 1), (0, 0, 1, 1)], [], w=9),
    ein(2, 50, [(5, 0, 1, 1)] * 6, []),
], ids=["leer", "leer-mit-liste", "w-gleich-n", "alle-zugleich", "K0-w-groesser", "alle-zugleich-gross"])
def test_randfaelle_referenz_gleich_zweite_und_spurpruefer_gruen(e):
    from spr_zweite import simulate as zweite

    aus = rechne(e)
    assert P.erster_unterschied(aus, zweite(e.cfg, e.trucks, e.failures)) is None
    assert P.pruefe_spur(e.cfg, e.trucks, e.failures, aus) is None
    assert P.pruefe_spurregeln(e.cfg, e.trucks, e.failures, aus) is None
    if not e.trucks:
        assert aus["kpi"] == {"makespan": 0, "mean_gate_wait": None, "mean_total": None, "blocked_share": 0.0,
                              "crane_down": 0, "mean_in_system": 0.0}
    if e.cfg["warmup"] >= len(e.trucks):
        assert aus["kpi"]["mean_gate_wait"] is None and aus["kpi"]["mean_total"] is None
