"""Orakel: andere Rechenwege gegen den Simulator, jeweils aus den Annahmen der Beschreibung Fassung 2.

1. Eine Minutenschleife (Zeitschritt in ganzen Ticks): Der Kran arbeitet Minute für Minute, die Ausfalluhr zählt Arbeitsminuten
   herunter; Kennzahlen werden Minute für Minute gezählt (Zahl im System als Zeitmittel, Blockierminuten, Reparaturminuten).
2. Die zweite Umsetzung (`spr_zweite.py`, Aufbau ohne Ereignisliste, exakte Brüche) auf 200 Eingaben je Eingabeart und auf
   Eingaben mit vielen Gleichständen.
3. Die Kranbelegung aus den Ausfallschwellen der aufgelaufenen Arbeit.
4. Eine Rekursion aus Maximum und Summe für eine Spur und eine Klasse.
5. Die 19 Situationen allein aus Eingabe und Ausgabe, ohne den Beobachter im Simulator.
Alle stammen aus derselben Quelle wie der Simulator, außer dem Aufbau der zweiten Umsetzung.
"""

import numpy as np
import pytest

import spr_constants as C
import spr_eingaben as G
import spr_evaluation as E
import spr_pruefungen as P
import spr_situationen as S
import spr_simulator as M
import spr_zweite


def minutenschleife(cfg, trucks, failures):
    """Zeitschritt in ganzen Ticks nach Fassung 2."""
    n, spuren, plaetze = len(trucks), cfg["lanes"], cfg["buffer"]
    r = [dict.fromkeys(P.ALLE_FELDER) for _ in range(n)]
    belegt = [None] * spuren
    schlange, puffer, blockiert = [], [], []
    kran, arbeit, reparatur = None, 0, 0
    naechster = 0                                     # nächster noch nicht eingetretener Ausfall
    uhr = failures[0][0] if failures else None
    im_system = blockierminuten = reparaturminuten = 0
    t = angekommen = fertig = 0
    while fertig < n:
        enden = [s for s in range(spuren) if belegt[s] is not None and s not in blockiert and r[belegt[s]]["gate_end"] == t]

        def an_den_kran(i):
            nonlocal kran, arbeit
            kran, arbeit = i, trucks[i][3]
            r[i]["crane_start"] = t

        def raus(s):
            i, belegt[s] = belegt[s], None
            r[i]["gate_leave"] = t
            return i

        if kran is not None and arbeit == 0 and reparatur == 0:
            r[kran]["crane_end"] = t
            kran = None
            fertig += 1
            if puffer:
                an_den_kran(puffer.pop(0))
                if blockiert:
                    puffer.append(raus(blockiert.pop(0)))
            elif blockiert:
                an_den_kran(raus(blockiert.pop(0)))
        for s in enden:
            if kran is None and not puffer:
                an_den_kran(raus(s))
            elif len(puffer) < plaetze:
                puffer.append(raus(s))
            else:
                blockiert.append(s)
        while angekommen < n and trucks[angekommen][0] == t:
            schlange.append(angekommen)
            angekommen += 1
        for s in range(spuren):
            if belegt[s] is None and schlange:
                i = sorted(schlange, key=lambda j: (-trucks[j][1], trucks[j][0], j))[0]
                schlange.remove(i)
                belegt[s] = i
                r[i].update(gate_lane=s, gate_start=t, gate_end=t + trucks[i][2])
        if fertig == n:
            break
        # eine Zeiteinheit weiter: [t, t + 1)
        im_system += sum(1 for i in range(angekommen) if r[i]["crane_end"] is None)
        blockierminuten += len(blockiert)
        if kran is not None:
            if reparatur == 0 and arbeit > 0 and uhr == 0:          # Ausfall fällig und noch Arbeit offen
                reparatur = failures[naechster][1]
                naechster += 1
                uhr = failures[naechster][0] if naechster < len(failures) else None
            if reparatur > 0:
                reparatur -= 1
                reparaturminuten += 1
            elif arbeit > 0:
                arbeit -= 1
                if uhr is not None:
                    uhr -= 1
        t += 1
    ende = max((x["crane_end"] for x in r), default=0)
    ab_w = range(cfg["warmup"], n)
    kpi = {
        "makespan": ende,
        "mean_gate_wait": sum(r[i]["gate_start"] - trucks[i][0] for i in ab_w) / len(ab_w) if len(ab_w) else None,
        "mean_total": sum(r[i]["crane_end"] - trucks[i][0] for i in ab_w) / len(ab_w) if len(ab_w) else None,
        "blocked_share": blockierminuten / (spuren * ende) if ende else 0.0,
        "crane_down": reparaturminuten,
        "mean_in_system": im_system / ende if ende else 0.0,
    }
    return {"records": r, "kpi": kpi}


def kleine_eingabe(rng):
    """Viele Gleichstände, kleine Puffer, oft kurze Ausfalllisten, auch leere Lkw-Liste und w >= n."""
    n = int(rng.integers(0, 14))
    spuren, puffer = int(rng.integers(1, 4)), int(rng.integers(0, 3))
    t = np.cumsum(rng.integers(0, int(rng.integers(1, 4)), n)).tolist()
    lkw = tuple((int(t[i]), int(rng.random() < 0.4), int(rng.integers(1, 5)), int(rng.integers(1, 5))) for i in range(n))
    ausfaelle = tuple((int(rng.integers(1, 6)), int(rng.integers(1, 4))) for _ in range(int(rng.integers(0, 6))))
    return G.Eingabe({"lanes": spuren, "buffer": puffer, "warmup": int(rng.integers(0, 16))}, lkw, ausfaelle, 1.0)


KLEINE = [kleine_eingabe(np.random.default_rng(1000 + i)) for i in range(400)]


def gleich(a, b):
    assert P.erster_unterschied(a, b) is None, P.erster_unterschied(a, b)


def test_minutenschleife_an_den_handfaellen():
    for fall in G.HANDFAELLE:
        assert P.pruefe_handfall(minutenschleife, fall) is None


def test_minutenschleife_gegen_simulator_auf_kleinen_eingaben():
    for e in KLEINE:
        gleich(M.simulate(e.cfg, e.trucks, e.failures), minutenschleife(e.cfg, e.trucks, e.failures))


def test_minutenschleife_gegen_simulator_auf_den_familien_in_ganzen_minuten():
    for e in G.familie("minuten", 120, 7) + G.familie("minuten", 60, 7, "kurz"):
        gleich(M.simulate(e.cfg, e.trucks, e.failures), minutenschleife(e.cfg, e.trucks, e.failures))


@pytest.mark.parametrize("art", C.ART_WAHL)
def test_zweite_umsetzung_auf_200_eingaben(art):
    for e in G.familie(art, 200, 3):
        gleich(M.simulate(e.cfg, e.trucks, e.failures), spr_zweite.simulate(e.cfg, e.trucks, e.failures))


def test_zweite_umsetzung_auf_kleinen_eingaben():
    for e in KLEINE:
        gleich(M.simulate(e.cfg, e.trucks, e.failures), spr_zweite.simulate(e.cfg, e.trucks, e.failures))


@pytest.mark.parametrize("lesart", ["A", "B"])
def test_gegenkontrolle_die_minutenschleife_widerspricht_den_lesarten(lesart):
    """Das Orakel ist empfindlich: Es weicht von beiden Lesarten auf mindestens einer kleinen Eingabe ab."""
    from spr_lesarten import LESARTEN

    abweichend = sum(P.erster_unterschied(M.simulate(e.cfg, e.trucks, e.failures, LESARTEN[lesart]),
                                          minutenschleife(e.cfg, e.trucks, e.failures)) is not None for e in KLEINE)
    assert abweichend > 0


def test_spurpruefer_und_spurregeln_schweigen_auf_allen_kleinen_eingaben():
    for e in KLEINE:
        aus = minutenschleife(e.cfg, e.trucks, e.failures)
        assert P.pruefe_spur(e.cfg, e.trucks, e.failures, aus) is None
        assert P.pruefe_spurregeln(e.cfg, e.trucks, e.failures, aus) is None


def test_zweite_umsetzung_benutzt_keinen_teil_der_demo():
    import ast
    from pathlib import Path

    baum = ast.parse((Path(__file__).resolve().parent.parent / "spr_zweite.py").read_text(encoding="utf-8"))
    importe = [k.module if isinstance(k, ast.ImportFrom) else k.names[0].name for k in ast.walk(baum)
               if isinstance(k, (ast.Import, ast.ImportFrom))]
    assert importe == ["fractions"]


def test_kranbelegung_aus_den_ausfallschwellen():
    rng = np.random.default_rng(5)
    for _ in range(300):
        liste = tuple((int(rng.integers(1, 6)), int(rng.integers(1, 5))) for _ in range(int(rng.integers(0, 9))))
        arbeiten = rng.integers(1, 12, int(rng.integers(1, 8))).tolist()
        uhr, soll = M.uhr_start(liste, M.REFERENZ), E.belegzeiten_aus_arbeit([(0, 0, 1, a) for a in arbeiten], liste)
        for arbeit, belegt in zip(arbeiten, soll):
            ende, uhr, _ = M.kranzeit_mit_ausfaellen(uhr, arbeit, 100, liste, M.REFERENZ)
            assert ende - 100 == belegt


@pytest.mark.parametrize("mit_ausfaellen", [False, True])
def test_rekursion_eine_spur_eine_klasse(mit_ausfaellen):
    eingaben = KLEINE + list(G.familie("minuten", 60, 9)) + list(G.familie("fein", 60, 9))
    for e in eingaben:
        cfg, lkw, ausfaelle = P.vereinfacht(e, True, True, not mit_ausfaellen)
        belegt = E.belegzeiten_aus_arbeit(lkw, ausfaelle)
        if not mit_ausfaellen:
            assert belegt == [t[3] for t in lkw]
        assert E.rekursion_eine_spur(lkw, cfg["buffer"], belegt) == P.zeiten(M.simulate(cfg, lkw, ausfaelle))


def test_folgerungen_der_rekursion():
    """Ohne Ausfälle macht Verkürzen nichts später; ein Pufferplatz mehr macht auch mit Ausfällen nichts später."""
    rng = np.random.default_rng(9)
    for e in KLEINE + list(G.familie("minuten", 100, 4)):
        lkw = tuple((t, 0, g, k) for t, _, g, k in e.trucks)
        kuerzer = tuple((t, u, int(rng.integers(1, g + 1)), int(rng.integers(1, k + 1))) for t, u, g, k in lkw)
        puffer = e.cfg["buffer"]
        ohne = E.rekursion_eine_spur(lkw, puffer, [t[3] for t in lkw])
        for a, b in zip(ohne, E.rekursion_eine_spur(kuerzer, puffer, [t[3] for t in kuerzer])):
            assert all(y <= x for x, y in zip(a, b))
        belegt = E.belegzeiten_aus_arbeit(lkw, e.failures)
        mehr = E.rekursion_eine_spur(lkw, puffer + 1, belegt)
        assert all(y[4] <= x[4] for x, y in zip(E.rekursion_eine_spur(lkw, puffer, belegt), mehr))


# ---------------------------------------------------------------------- zweite Zählung der Situationen


def situationen_aus_ein_und_ausgabe(e, aus):
    """Jede Situation allein aus Eingabe und Ausgabe nach ihrer Definition."""
    cfg, lkw, ausfaelle, r = e.cfg, e.trucks, e.failures, aus["records"]
    n, k = len(lkw), cfg["buffer"]
    gesehen = set()
    blockierte = [i for i in range(n) if r[i]["gate_leave"] > r[i]["gate_end"]]
    if blockierte:
        gesehen |= {"S01", "S05"} if k == 0 else {"S02"}
    gate_enden = [r[i]["gate_end"] for i in range(n)]
    kran_enden = sorted(r[i]["crane_end"] for i in range(n))
    ankuenfte = [t[0] for t in lkw]
    if len(set(gate_enden)) < len(gate_enden):
        gesehen.add("S06")
    if set(gate_enden) & set(kran_enden):
        gesehen.add("S07")
    if set(ankuenfte) & (set(gate_enden) | set(kran_enden)):
        gesehen.add("S08")
    for t in kran_enden:
        davor = sorted((i for i in blockierte if r[i]["gate_end"] < t <= r[i]["gate_leave"]),
                       key=lambda i: (r[i]["gate_end"], r[i]["gate_lane"]))
        if len(davor) >= 2:
            gesehen.add("S03")
            if not lkw[davor[0]][1] and any(lkw[i][1] for i in davor[1:]):
                gesehen.add("S04")
        puffer = sorted((i for i in range(n) if r[i]["gate_leave"] < t <= r[i]["crane_start"]),
                        key=lambda i: r[i]["crane_start"])
        if any(not lkw[a][1] and lkw[b][1] for x, a in enumerate(puffer) for b in puffer[x + 1:]):
            gesehen.add("S18")
        if puffer != sorted(puffer):
            gesehen.add("S19")
    for t in {r[i]["gate_start"] for i in range(n)}:
        frei = cfg["lanes"] - sum(r[i]["gate_start"] < t < r[i]["gate_leave"] for i in range(n))
        wartend = [lkw[i][1] for i in range(n) if lkw[i][0] <= t <= r[i]["gate_start"]]
        if frei >= 2:
            gesehen.add("S09")
        if sum(wartend) >= 2:
            gesehen.add("S10")
        if 0 < sum(wartend) < len(wartend):
            gesehen.add("S11")
    schwellen = [c for c, _ in P.ausfallschwellen(ausfaelle)]
    gearbeitet, frei_seit = 0, 0
    for i in sorted(range(n), key=lambda j: r[j]["crane_start"]):
        arbeit = lkw[i][3]
        eingetreten_davor = sum(c < gearbeitet for c in schwellen)
        in_dieser = sum(gearbeitet <= c < gearbeitet + arbeit for c in schwellen)
        if ausfaelle:
            if r[i]["crane_start"] > frei_seit and eingetreten_davor < len(schwellen):
                gesehen.add("S15")
            if eingetreten_davor == len(schwellen):
                gesehen.add("S16")
        if in_dieser:
            gesehen.add("S12")
        if in_dieser >= 2:
            gesehen.add("S13")
        if gearbeitet + arbeit in schwellen:
            gesehen.add("S14")
        gearbeitet += arbeit
        frei_seit = r[i]["crane_end"]
    if cfg["warmup"] > 0:
        gesehen.add("S17")
    return gesehen


@pytest.mark.parametrize("art,liste", [("fein", "voll"), ("fein", "kurz"), ("minuten", "voll"), ("minuten", "kurz")])
def test_zweite_zaehlung_der_situationen_je_eingabe(art, liste):
    for i, e in enumerate(G.familie(art, 150, 7, liste)):
        gesehen, aus = S.situationen(e)
        assert set(gesehen) == situationen_aus_ein_und_ausgabe(e, aus), i


def test_zweite_zaehlung_auf_kleinen_eingaben():
    summe = dict.fromkeys(S.KENNUNGEN, 0)
    for e in KLEINE:
        gesehen, aus = S.situationen(e)
        assert set(gesehen) == situationen_aus_ein_und_ausgabe(e, aus), e
        for k in gesehen:
            summe[k] += 1
    assert all(summe.values()), summe          # jede Situation kommt in diesen Eingaben vor
