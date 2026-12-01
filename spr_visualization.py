"""Plotly-Abbildungen. Alle Achsen sind gesperrt (fixedrange), damit Touch-Geräte beim Scrollen nicht am Diagramm hängen bleiben."""

import plotly.graph_objects as go

import spr_constants as C

# Art eines Balkens -> (Legendenname, Farbe)
BALKEN = {"gate": ("am Gate", C.FARBE_GATE), "blockiert": ("blockiert", C.FARBE_BLOCKIERT),
          "puffer": ("im Puffer", C.FARBE_PUFFER), "arbeit": ("Kran arbeitet", C.FARBE_KRAN),
          "reparatur": ("Reparatur", C.FARBE_REPARATUR)}


def lock_axes(fig):
    fig.update_xaxes(fixedrange=True)
    fig.update_yaxes(fixedrange=True)
    return fig


def _legende(fig, hoehe, oben=90):
    """Mehrzeilige Legende am oberen Rand der ganzen Abbildung (sie darf das Diagramm auch in Handybreite nicht verdecken)."""
    fig.update_layout(height=hoehe, margin=dict(l=10, r=10, t=oben, b=40), plot_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", yref="container", y=1.0, yanchor="top", x=0, xanchor="left"))
    return lock_axes(fig)


def zeitfenster(ausgaben, lkw: range) -> tuple:
    """Von frühestem Gate-Beginn bis spätestem Kranende der ausgewählten Lkw (über alle gezeigten Ausgaben)."""
    beginn = min(a["records"][i]["gate_start"] for a in ausgaben for i in lkw)
    ende = max(a["records"][i]["crane_end"] for a in ausgaben for i in lkw)
    return beginn, ende


def balken(eingabe, ausgabe, reparaturen: dict, fenster: tuple) -> list:
    """Alle Balken im Zeitfenster als (Zeile, Art, Lkw, von, bis), auf das Fenster zugeschnitten."""
    liste = []
    records = ausgabe["records"]
    puffer_frei = []
    for i in sorted(range(len(records)), key=lambda j: (records[j]["gate_leave"], records[j]["crane_start"])):
        r = records[i]
        spur = f"Spur {r['gate_lane']}"
        liste.append((spur, "gate", i, r["gate_start"], r["gate_end"]))
        liste.append((spur, "blockiert", i, r["gate_end"], r["gate_leave"]))
        if r["crane_start"] > r["gate_leave"]:                        # Platz im Puffer: der erste, der wieder frei ist
            for platz, frei_ab in enumerate(puffer_frei):
                if frei_ab <= r["gate_leave"]:
                    break
            else:
                platz = len(puffer_frei)
                puffer_frei.append(0)
            puffer_frei[platz] = r["crane_start"]
            liste.append((f"Puffer {platz + 1}", "puffer", i, r["gate_leave"], r["crane_start"]))
        stelle = r["crane_start"]
        for von, dauer in reparaturen.get(i, []):
            liste.append(("Kran", "arbeit", i, stelle, von))
            liste.append(("Kran", "reparatur", i, von, von + dauer))
            stelle = von + dauer
        liste.append(("Kran", "arbeit", i, stelle, r["crane_end"]))
    t0, t1 = fenster
    return [(z, a, i, max(v, t0), min(b, t1)) for z, a, i, v, b in liste if min(b, t1) > max(v, t0)]


def zeilenfolge(teile: list, spuren: int) -> list:
    """Zeilen von oben nach unten: Gate-Spuren, belegte Pufferplätze, Kran."""
    puffer = sorted({z for z, *_ in teile if z.startswith("Puffer")}, key=lambda z: int(z.split()[1]))
    return [f"Spur {s}" for s in range(spuren)] + puffer + ["Kran"]


def build_ablauf(eingabe, ausgabe, reparaturen: dict, fenster: tuple, markiert=frozenset()):
    """Ablaufbild eines Laufs im Zeitfenster; markierte Lkw (abweichende) haben einen roten Rand."""
    teile = balken(eingabe, ausgabe, reparaturen, fenster)
    zeilen = zeilenfolge(teile, eingabe.cfg["lanes"])
    m = eingabe.tick_min
    fig = go.Figure()
    for art, (name, farbe) in BALKEN.items():
        wahl = [t for t in teile if t[1] == art]
        if not wahl:
            continue
        texte = [f"{i}{'E' if eingabe.trucks[i][1] else ''}" for _, _, i, _, _ in wahl]
        fig.add_trace(go.Bar(
            orientation="h", name=name, y=[t[0] for t in wahl], base=[t[3] * m for t in wahl],
            x=[(t[4] - t[3]) * m for t in wahl], text=texte, textposition="inside", insidetextanchor="middle",
            textangle=0, constraintext="inside",
            marker=dict(color=farbe, line=dict(color=[C.FARBE_ABWEICHEND if t[2] in markiert else "rgba(255,255,255,0.9)"
                                                      for t in wahl],
                                               width=[3 if t[2] in markiert else 1 for t in wahl])),
            customdata=[(texte[k], t[3] * m, t[4] * m) for k, t in enumerate(wahl)],
            hovertemplate="Lkw %{customdata[0]}: %{customdata[1]:.2f} bis %{customdata[2]:.2f} min<extra>" + name + "</extra>"))
    fig.update_layout(barmode="overlay")
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=zeilen[::-1])
    fig.update_xaxes(title_text="Zeit in min", range=[fenster[0] * m, fenster[1] * m])
    return _legende(fig, 150 + 30 * len(zeilen))


def build_beispiel(lang, kurz, reparaturen_lang: dict, reparaturen_kurz: dict, namen=("1. Auftrag 3 min", "1. Auftrag 2 min")):
    """Die Kranbelegung beider Läufe des Handbeispiels untereinander (Zeit in Minuten)."""
    fig = go.Figure()
    teile = []
    for zeile, ausgabe, rep in ((namen[0], lang, reparaturen_lang), (namen[1], kurz, reparaturen_kurz)):
        for i, r in enumerate(ausgabe["records"]):
            stelle = r["crane_start"]
            for von, dauer in rep.get(i, []):
                teile.append((zeile, "arbeit", i, stelle, von))
                teile.append((zeile, "reparatur", i, von, von + dauer))
                stelle = von + dauer
            teile.append((zeile, "arbeit", i, stelle, r["crane_end"]))
    m = 1e-6
    for art in ("arbeit", "reparatur"):
        wahl = [t for t in teile if t[1] == art and t[4] > t[3]]
        fig.add_trace(go.Bar(
            orientation="h", name=BALKEN[art][0], y=[t[0] for t in wahl], base=[t[3] * m for t in wahl],
            x=[(t[4] - t[3]) * m for t in wahl], text=[f"Lkw {t[2]}" for t in wahl], textposition="inside",
            insidetextanchor="middle", textangle=0, constraintext="inside",
            marker=dict(color=BALKEN[art][1], line=dict(color="white", width=1)),
            customdata=[(t[3] * m, t[4] * m) for t in wahl],
            hovertemplate="%{customdata[0]:.1f} bis %{customdata[1]:.1f} min<extra></extra>"))
    fig.update_layout(barmode="overlay")
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=list(namen)[::-1])
    fig.update_xaxes(title_text="Zeit in min", range=[0, 20])
    return _legende(fig, 230, oben=70)


def build_verlauf(verlaeufe: dict, gesamt: int):
    """Wie viele verschiedene Situationen nach den ersten m Eingaben vorkamen, je Eingabeart."""
    fig = go.Figure()
    stil = {"fein": (C.ART_NAMEN["fein"].split(" (")[0], C.FARBE_FEIN, "solid"),
            "minuten": (C.ART_NAMEN["minuten"], C.FARBE_MINUTEN, "dash")}
    for art, werte in verlaeufe.items():
        name, farbe, strich = stil[art]
        fig.add_trace(go.Scatter(x=list(range(1, len(werte) + 1)), y=werte, mode="lines", name=name,
                                 line=dict(color=farbe, width=3, dash=strich),
                                 hovertemplate="nach %{x} Eingaben: %{y} Situationen<extra></extra>"))
    fig.add_hline(y=gesamt, line=dict(color="gray", width=1, dash="dot"))
    fig.update_xaxes(title_text="Eingaben")
    fig.update_yaxes(title_text="Situationen", range=[0, gesamt + 1])
    return _legende(fig, 320, oben=60)
