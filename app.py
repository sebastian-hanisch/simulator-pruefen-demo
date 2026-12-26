"""Mein Simulator besteht alle Tests: Was sagt das? - interaktive Konzept-Demo
Sebastian Hanisch - Operations Research und Machine Learning

Linie „Ereignisdiskrete Simulation“: Ein grünes Prüfergebnis sagt nur etwas über die Situationen, die die Eingaben erzeugt haben, und
über die Eigenschaften, auf die eine Prüfung schaut; und eine Prüfung kann selbst falsch sein. Vehikel: Gate, Pufferplätze und ein
Kran mit Ausfällen. Absichtlich eingebaute Fehler sind Lehrinhalt mit offener Liste. Aufbau nach DEMO-PLAYBOOK.md (§2).

Lauffähig mit: streamlit run app.py
"""
# ruff: noqa: E402  (die Hilfsimporte stehen absichtlich hinter dem ersten Aufruf von modul_frisch)

import json
from pathlib import Path

import streamlit as st

import modul_frisch

modul_frisch.aktualisieren(__file__)      # vor den Hilfsimporten: nach einem Update neu laden, bevor einzelne Namen importiert werden

import spr_beschreibung as B
import spr_constants as C
import spr_evaluation as E
import spr_pruefungen as P
import spr_situationen as S
import spr_texte as T
import spr_visualization as V
from spr_layout import dunkles_design, kopf_css
from spr_lesarten import LESARTEN, TEXTE
from spr_presets import (
    aktuelle_einstellung,
    beim_fehlerwechsel,
    beim_lesartwechsel,
    hat_fehlerliste,
    init_session_state_defaults,
    load_permalink_settings,
    merke,
    randomize_seed,
    seed_widget,
    sidebar_presets,
    sync_query_params,
    wert,
)

modul_frisch.aktualisieren(__file__)      # zweiter Aufruf: Stand der eben erst geladenen Hilfsmodule merken

st.set_page_config(page_title="Simulator prüfen – Sebastian Hanisch", layout="wide")

FENSTER_LKW = 8
EXPERIMENT_GRENZE = 150                       # die Experimente zu Ausfallliste und Lesarten rechnen höchstens mit so vielen Eingaben
SYMBOL = {E.NICHT_ERREICHT: "–", E.GESEHEN: "○", E.BEMERKT: "●"}
SPALTENNAME = {"hand": "Handfälle", "spur": "Ablaufprüfer", "regeln": "Spurregeln", "formel": "Formeln", "bez": "Beziehungen",
               "zweit": "2. Umsetzung", "plaus": "Plausibel"}
ART_KURZ = {"fein": "feine Ticks", "minuten": "ganze Minuten"}
ART_TITEL = {"fein": "Feine Ticks", "minuten": "Ganze Minuten"}


def fehlerliste():
    if not hat_fehlerliste():
        return None
    import spr_fehler
    return spr_fehler


@st.cache_data(show_spinner=False)
def _vorgerechnet():
    return json.loads((Path(__file__).resolve().parent / "precomputed_sweep.json").read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False, max_entries=12)
def _analyse(e):
    return E.analyse(e)


@st.cache_data(show_spinner=False, max_entries=8)
def _spalten(e):
    spalten = E.spalten_der_matrix(e)
    return E.matrixzeilen(spalten), {k: len(d.eingaben) for k, d in spalten.items()}, {k: len(d.nie) for k, d in spalten.items()}, \
        {k: E.verlauf(d) for k, d in spalten.items() if k != "hand"}, {k: d.nie for k, d in spalten.items()}


@st.cache_data(show_spinner=False, max_entries=8)
def _listen(zahl, seed):
    from spr_eingaben import familie

    zeilen = E.listenvergleich(zahl, seed)
    arbeit = {art: E.groesste_arbeit_und_liste(familie(art, zahl, seed)) for art in C.ART_WAHL}
    return zeilen, arbeit


@st.cache_data(show_spinner=False, max_entries=12)
def _lesart(lesart, zahl, seed):
    from spr_eingaben import familie

    befunde, beispiel = {}, None
    for art in C.ART_WAHL:
        daten = E.familiendaten(familie(art, zahl, seed))
        befunde[art] = E.lesartbefund(lesart, art, daten, seed)
        if art == "minuten" and befunde[art].abweichend:
            beispiel = E.erste_abweichung(E.programm_von(LESARTEN[lesart]), daten, befunde[art].abweichend)
    return befunde, beispiel


@st.cache_data(show_spinner=False, max_entries=12)
def _gegenprobe(e):
    daten = E.familiendaten(E.familie_von(e))
    programm = E.programm_von(E.regeln_von(e.lesart, e.fehler))
    befund = P.vergleich(programm, daten.eingaben)
    detail = None
    if befund.erste is not None:
        x = daten.eingaben[befund.erste]
        a = E.ausgabe_oder_none(programm, x)
        b = E.ausgabe_oder_none(E.programm_von_zweite(), x)
        if a is not None and b is not None:
            detail = (befund.erste, x, a, b)
    return befund, detail


def lkw_tabelle(zeilen, x, namen=("Referenz", "geprüftes Programm")):
    """Je abweichendem Lkw eine Zeile je Programm: Spur und Zeiten in Minuten."""
    aus = []
    for z in zeilen:
        for name, schluessel in zip(namen, ("referenz", "programm")):
            r = z[schluessel]
            aus.append({"Lkw": z["lkw"], "eilig": "ja" if z["eilig"] else "nein", "Programm": name, "Spur": r["gate_lane"],
                        "Gate ab": E.zeit_text(r["gate_start"], x.tick_min), "Gate-Ende": E.zeit_text(r["gate_end"], x.tick_min),
                        "Spur frei": E.zeit_text(r["gate_leave"], x.tick_min),
                        "Kran ab": E.zeit_text(r["crane_start"], x.tick_min),
                        "Kran-Ende": E.zeit_text(r["crane_end"], x.tick_min)})
    return aus


def eingabe_beschreibung(x):
    return (f"{x.cfg['lanes']} Gate-Spur(en), K = {x.cfg['buffer']} Pufferplätze, w = {x.cfg['warmup']}, {len(x.trucks)} Lkw, "
            f"Ausfallliste mit {len(x.failures)} Einträgen")


# Fester Kopf: nur der Titel bleibt beim Scrollen oben (Stylesheet in spr_layout.py).
st.html(kopf_css(dunkles_design()))
with st.container(key="kopf"):
    st.title("🔍 Mein Simulator besteht alle Tests: Was sagt das?")
st.markdown(
    """
**Was sagt ein grünes Prüfergebnis?** Nur etwas über (a) die **Situationen**, die die Eingaben erzeugt haben, und (b) die
**Eigenschaften**, auf die eine Prüfung schaut. Und (c): Eine **Prüfung selbst kann falsch** sein oder Lücken haben. Diese Seite zeigt
alle drei Fälle an einem kleinen Umschlaghof mit angenommenen Werten. Geprüft wird nur, ob ein Programm zu seiner Beschreibung passt
(**Verifikation**), nicht, ob die Beschreibung zur Wirklichkeit passt (**Validierung**). Die Seite gehört zur Linie
„Ereignisdiskrete Simulation“, neben „Gleichzeitige Ereignisse“, „Schadet „schneller“ nie?“ und „Die unterbrochene Uhr“.

Weiter unten: der Abschnitt **🚧 Wo die Annahmen enden**, der Ausklapper **⚠️ Annahmen, Grenzen und bekannte Probleme** und die
**📐 Mathematische Formulierung**.
"""
)

# erklaerseite:einfach:start (erzeugt von tools/set_demo_explainer.py (Website-Repo) aus tools/content/explainers/simulator-pruefen-erklaert.json, nicht von Hand ändern)
with st.expander("💬 In einfachen Worten"):
    st.markdown(
        """
Man baut einen kleinen Umschlaghof im Rechner nach und prüft ihn. Alle Prüfungen melden nichts, das Licht ist grün. Heißt das, dass der Nachbau stimmt? **Nicht unbedingt.** Grün sagt nur etwas über die Lagen, die in den Testfällen vorkamen, und über die Dinge, auf die eine Prüfung schaut. Kommt eine Lage nie vor, etwa zwei Ereignisse im selben Augenblick, bleibt ein Fehler darin versteckt. Kommt sie vor, aber niemand schaut hin, bleibt er ebenfalls unbemerkt. Auch eine Prüfung selbst kann eine Lücke haben. Die Demo zählt, welche Lagen die Testfälle erzeugen, und zeigt absichtlich eingebaute Fehler. Alle Werte sind angenommen.

[Ausführlich und verständlich erklärt, mit Fachteil](https://sebastianhanisch.net/simulator-pruefen-erklaert.html)
        """
    )
# erklaerseite:einfach:end

with st.expander("So funktioniert die Prüfung", expanded=True):
    st.markdown(
        """
1. **Eingaben:** Eine Familie zufälliger Eingaben (oder vier von Hand gerechnete) beschreibt Lkw-Ankünfte, Dauern und Ausfälle.
2. **Prüfarten:** Jede lässt das geprüfte Programm auf Eingaben laufen und meldet, wenn etwas nicht passt.
3. **Situationen:** Unabhängig davon zählt die Seite, welche Situationen aus den Regeln der Beschreibung in den Läufen des
   Referenzprogramms überhaupt vorkamen. Eine erzeugte Situation ist **erreicht**, damit noch nicht **geprüft**.

Der geprüfte Simulator und seine Beschreibung sind in zwei Fassungen offengelegt (weiter unten).
"""
    )
    st.markdown("| Prüfart | Was sie kennt | Worauf sie nicht schaut |\n|---|---|---|\n" + "\n".join(
        f"| **{name}** | {kennt} | {nicht} |" for name, kennt, nicht in P.PRUEFARTEN.values()))

st.caption("🔗 Die Adresszeile oben spiegelt Ihre aktuelle Konfiguration wider – einfach kopieren, um ein Szenario zu teilen.")

load_permalink_settings()
init_session_state_defaults()
FEHLER = fehlerliste()

with st.sidebar:
    sidebar_presets()
    st.header("⚙️ Einstellungen")
    st.markdown("**Eingaben**")
    zahl = st.select_slider("Zahl der Eingaben", options=list(C.ZAHLEN), format_func=C.ZAHL_NAMEN.get, key="zahl_slider",
                            help="Wie viele Eingaben die Familie hat; „4 Handfälle“ sind die von Hand gerechneten.")
    if zahl != 4:
        seed_widget("art_radio")
        st.radio("Eingabeart", list(C.ART_WAHL), format_func=C.ART_NAMEN.get, key="art_radio",
                 help="Ob Zeiten fein (praktisch nie gleich) oder ganze Minuten (oft gleich) sind.")
        merke("art_radio")
        seed_widget("liste_radio")
        st.radio("Länge der Ausfallliste", list(C.LISTE_NAMEN), format_func=C.LISTE_NAMEN.get, key="liste_radio",
                 help="Auf 2 Einträge gekürzt, ist die Liste nach zwei Ausfällen aufgebraucht.")
        merke("liste_radio")
    st.markdown("**Prüfung**")
    st.radio("Lesart der offenen Stellen", list(C.LESART_NAMEN), format_func=C.LESART_NAMEN.get, key="lesart_radio",
             on_change=beim_lesartwechsel,
             help="Eine zweite Lesart ersetzt genau eine Regel des Programms. Wählt man sie, ist kein Fehler eingebaut.")
    st.multiselect("Prüfarten", list(C.PRUEF_WAHL), format_func=lambda a: P.PRUEFARTEN[a][0], key="pruef_multi",
                   help="Welche Prüfarten hinschauen. Die Formel-Spezialfälle brauchen einige Sekunden.")
    if FEHLER is not None:
        st.markdown("**Eingebaute Fehler (Lehrstoff)**")
        st.selectbox("Eingebauter Fehler", list(C.FEHLER_WAHL), key="fehler_select", on_change=beim_fehlerwechsel,
                     format_func=lambda k: "keiner" if k == C.KEIN_FEHLER else f"{k}: {FEHLER.NACH_KENNUNG[k].beschreibung}",
                     help="Ersetzt genau eine Regel des Programms; die Lesart steht dann auf der Referenz.")
    if zahl != 4:
        seed_widget("seed_input")
        st.number_input("Zufalls-Seed", 0, C.SEED_MAX, step=1, key="seed_input", help=C.SEED_HINWEIS)
        merke("seed_input")
        st.button("🎲 Neue Eingabefamilie erzeugen", width="stretch", on_click=randomize_seed)

e = aktuelle_einstellung()
sync_query_params({k: wert(k) for k in ("art_radio", "zahl_slider", "liste_radio", "lesart_radio", "pruef_multi", "seed_input",
                                        "fehler_select")})
name_programm = E.programm_name(e.lesart, e.fehler)
spinner_text = "Prüfe die Eingabefamilie …"
if e.zahl == 500 or "formel" in e.pruef:
    spinner_text = "Prüfe die Eingabefamilie; 500 Eingaben oder die Formel-Spezialfälle brauchen einige Sekunden …"
with st.spinner(spinner_text):
    a = _analyse(e)
n = len(a.daten.eingaben)
eingaben_wort = "Handfälle" if e.art == "hand" else f"Eingaben ({ART_KURZ[e.art]}, Ausfallliste {C.LISTE_NAMEN[e.liste]})"
signatur = f"{e.art}_{e.zahl}_{e.liste}_{e.lesart}_{e.fehler}_{e.seed}"

# --- Ergebnis ------------------------------------------------------------------------------------------------------------------------------

st.markdown("## 🎯 Ergebnis")
st.caption(f"Geprüft wird: **{name_programm}** auf {n} {eingaben_wort}.")
bestanden = sum(b.bestanden for b in a.befunde.values())
m1, m2, m3 = st.columns(3)
m1.metric("Gewählte Prüfarten bestanden", f"{bestanden} von {len(a.befunde)}" if a.befunde else "keine gewählt")
m2.metric("Situationen vorgekommen", f"{len(S.KENNUNGEN) - len(a.daten.nie)} von {len(S.KENNUNGEN)}")
if name_programm == "Referenzprogramm":
    m3.metric("Eingaben mit Ausfallliste", f"{sum(bool(x.failures) for x in a.daten.eingaben)} von {n}")
else:
    m3.metric("Eingaben mit anderer Ausgabe", f"{len(a.abweichend)} von {n}")

links, rechts = st.columns([3, 2], gap="large")
with rechts:
    st.markdown("**Prüfampeln über die ganze Familie**")
    if not a.befunde:
        st.info("Keine Prüfart gewählt.")
    for art, b in a.befunde.items():
        einheit = {"hand": "Handfälle", "formel": "Formeln"}.get(art, "Eingaben")
        if b.bestanden:
            st.markdown(f"🟢 **{P.PRUEFARTEN[art][0]}:** keine Meldung ({b.geprueft} {einheit})")
        else:
            wovon = {"hand": "Handfällen"}.get(art, einheit)          # Dativ
            st.markdown(f"🔴 **{P.PRUEFARTEN[art][0]}:** Meldung in {b.gemeldet} von {b.geprueft} {wovon}")
            nummer = "" if art in E.OHNE_ART else f"Eingabe {b.erste}: "
            st.caption(f"Erste Meldung: {nummer}{b.meldung}")

with links:
    st.markdown("**Ablauf einer Eingabe**")
    standard = a.abweichend[0] if a.abweichend else 0
    nummer = st.number_input(f"Gezeigte Eingabe (0 bis {n - 1})", 0, n - 1, standard, key=f"eingabe_{signatur}",
                             help="Voreingestellt ist die erste Eingabe mit anderer Ausgabe, sonst die erste.") if n > 1 else 0
    x = a.daten.eingaben[int(nummer)]
    regeln = E.regeln_von(e.lesart, e.fehler)
    ref_aus, ref_rep = E.lauf_mit_reparaturen(E.REFERENZ, x)
    prog_aus, prog_rep = E.lauf_mit_reparaturen(regeln, x) if name_programm != "Referenzprogramm" else (ref_aus, ref_rep)
    anzahl_lkw = len(x.trucks)
    if anzahl_lkw > FENSTER_LKW:
        vor = E.fenster_start(ref_aus, prog_aus, anzahl_lkw, FENSTER_LKW)
        start = st.slider("Ausschnitt ab Lkw", 0, anzahl_lkw - FENSTER_LKW, vor, key=f"fenster_{signatur}_{nummer}")
    else:
        start = 0
    auswahl = range(start, min(anzahl_lkw, start + FENSTER_LKW))
    ausgaben = [ref_aus] + ([prog_aus] if prog_aus is not None and prog_aus is not ref_aus else [])
    fenster = V.zeitfenster(ausgaben, auswahl)
    markiert = frozenset()
    if prog_aus is not None and prog_aus is not ref_aus:
        markiert = frozenset(z["lkw"] for z in E.unterschiede(ref_aus, prog_aus, x.trucks))
    st.caption(eingabe_beschreibung(x))
    if name_programm != "Referenzprogramm":
        st.markdown("Referenzprogramm")
    st.plotly_chart(V.build_ablauf(x, ref_aus, ref_rep, fenster, markiert), width="stretch", key="ablauf_referenz")
    if name_programm != "Referenzprogramm":
        st.markdown(f"Geprüftes Programm: {name_programm}")
        if prog_aus is None:
            st.error("Das geprüfte Programm bricht auf dieser Eingabe ab.")
        else:
            st.plotly_chart(V.build_ablauf(x, prog_aus, prog_rep, fenster, markiert), width="stretch", key="ablauf_programm")
    st.caption(f"Zahlen in den Balken: Lkw-Nummer, E = eilig. Gezeigt: das Zeitfenster der Lkw {auswahl.start} bis "
               f"{auswahl.stop - 1}."
               + (f" Roter Rand: Lkw mit anderen Zeiten oder anderer Spur ({len(markiert)} in dieser Eingabe)."
                  if name_programm != "Referenzprogramm" else ""))

st.markdown("---")

# --- Kernabschnitt -------------------------------------------------------------------------------------------------------------------------

st.markdown("## ❓ Alles grün: Was wurde geprüft?")
gemeldet = [P.PRUEFARTEN[k][0] for k, b in a.befunde.items() if not b.bestanden]
kind, text = E.verdikt_kern(gemeldet, [P.PRUEFARTEN[k][0] for k in a.befunde], len(a.daten.nie), len(S.KENNUNGEN),
                            len(a.abweichend), n, name_programm,
                            familie_geprueft=bool(set(a.befunde) - {"hand", "formel"}) or (e.art == "hand" and "hand" in a.befunde))
getattr(st, kind)(text)

zeilen, anzahlen, nie_anzahl, verlaeufe, nie_listen = _spalten(e)
st.markdown("**Welche Situationen erzeugen die Eingaben?** Je Zelle: in wie vielen Eingaben die Situation mindestens einmal "
            "vorkommt (am Lauf des Referenzprogramms). **Erzeugt heißt nicht geprüft.**")
kopf = {"hand": "erzeugt: 4 Handfälle", "fein": f"erzeugt: {ART_KURZ['fein']} ({anzahlen['fein']})",
        "minuten": f"erzeugt: {ART_KURZ['minuten']} ({anzahlen['minuten']})"}
st.dataframe([{"Nr.": z["kennung"], "Situation": z["situation"],
               **{kopf[s]: ("nie" if z[s] == 0 else str(z[s])) for s in ("hand", "fein", "minuten")}} for z in zeilen],
             hide_index=True, width="stretch")
st.caption("Die Liste ist grob: S01 und S05 kommen immer zusammen vor; S09 (mindestens 2 Spuren), S15 (Ausfallliste vorhanden) und S17 (w größer "
           "als 0) folgen allein aus der Eingabe.")
st.caption(f"Nie vorgekommen: {nie_anzahl['hand']} in den Handfällen, {nie_anzahl['fein']} bei feinen Ticks, "
           f"{nie_anzahl['minuten']} bei ganzen Minuten (je von {len(S.KENNUNGEN)}; Ausfallliste "
           f"{C.LISTE_NAMEN['voll' if e.art == 'hand' else e.liste]}, Zufalls-Seed {C.DEFAULT_SEED if e.art == 'hand' else e.seed}).")
st.markdown(
    """
**Die Liste der 19 Situationen entstand nachträglich:** Wer sie schrieb, kannte die Liste der eingebauten Fehler. Zur Kontrolle hat ein
zweiter Prüfer (ein KI-Modell derselben Familie) ohne die Fehlerliste allein aus Fassung 2 eine eigene Liste abgeleitet: **96
Situationen.** Jede der 19 hat darin
mindestens einen passenden oder engeren Eintrag (Zuordnung von Hand); wortgleich sind nicht alle. Seine Liste ist
viel feiner. Manches daraus **kann diese Eingabeerzeugung nie liefern**, etwa eine leere Lkw-Liste oder eine Einschwingzahl w, die
mindestens so groß ist wie die Zahl der Lkw: Jede erzeugte Eingabe hat 60 Lkw, und w ist 0 oder 5. Auch „19 von 19“ hieße also nur:
nicht widerlegt.
"""
)

st.markdown("---")

# --- Experimente ---------------------------------------------------------------------------------------------------------------------------

st.markdown("## 🔬 Experimente")
n_exp = C.DEFAULT_ZAHL if e.zahl == 4 else min(e.zahl, EXPERIMENT_GRENZE)
seed_exp = C.DEFAULT_SEED if e.zahl == 4 else e.seed

st.subheader("🔬 Was die Eingaben erzeugen")
st.markdown("Wie viele verschiedene Situationen nach den ersten m Eingaben vorgekommen sind, in beiden Eingabearten "
            "(Ausfallliste und Zufalls-Seed wie in der Seitenleiste).")
st.plotly_chart(V.build_verlauf(verlaeufe, len(S.KENNUNGEN)), width="stretch", key="verlauf_chart")
for art in C.ART_WAHL:
    nie = nie_listen[art]
    namen = f" ({'; '.join(S.NAME[k] for k in nie)})" if nie else ""
    st.markdown(f"* **{ART_TITEL[art]}**, {anzahlen[art]} Eingaben: {E.satz_nie(len(nie))}{namen}.")
st.caption("Nachgemessen mit Zufalls-Seed 7 und voller Ausfallliste: Mit 500 statt 150 Eingaben bleiben in beiden Arten dieselben "
           "Situationen aus, und die letzte neue kommt jeweils schon mit der 4. Eingabe. Bei feinen Ticks fallen zwei Zeitpunkte "
           "praktisch nie zusammen; mehr Eingaben derselben Art ändern daran wenig.")

st.subheader("🔬 Der Zustand, den keine Eingabe erreicht")
with st.spinner("Vergleiche volle und gekürzte Ausfallliste …"):
    listen, arbeit = _listen(n_exp, seed_exp)
st.dataframe([{"Eingabeart": ART_KURZ[z["art"]], "Ausfallliste": C.LISTE_NAMEN[z["liste"]], "Eingaben": z["eingaben"],
               "mit Ausfallliste": z["mit_liste"], "Liste aufgebraucht, Kran arbeitet weiter": z["aufgebraucht"],
               "Situationen nie": z["nie"], "Ablaufprüfer meldet am Referenzprogramm": z["spur_meldet"]} for z in listen],
             hide_index=True, width="stretch")
kind, text = E.verdikt_liste(listen)
getattr(st, kind)(text)
grenze_f, brauch_f = E.arbeit_gegen_liste("fein")
grenze_m, brauch_m = E.arbeit_gegen_liste("minuten")
st.markdown(
    f"**Warum:** 80 Einträge sind im Mittel erst nach {grenze_f:.0f} min Kranarbeit (feine Ticks) bzw. {grenze_m:.0f} min (ganze "
    f"Minuten) aufgebraucht; 60 Lkw bringen im Mittel {brauch_f:.0f} bzw. {brauch_m:.0f} min Arbeit. In dieser Familie ist die größte "
    f"Arbeit einer Eingabe {E.zahl_de(arbeit['fein'][0], 0)} bzw. {E.zahl_de(arbeit['minuten'][0], 0)} min, die kleinste Summe der "
    f"Laufzeiten einer vorhandenen Liste {E.zahl_de(arbeit['fein'][1], 0)} bzw. {E.zahl_de(arbeit['minuten'][1], 0)} min. Mit diesen "
    "Zahlen im Kopf ist der blinde Fleck leicht vorherzusagen; im Prüfergebnis selbst steht er nicht."
    if arbeit["fein"][1] is not None else "Keine Eingabe dieser Familie hat eine Ausfallliste.")
if FEHLER is not None:
    mat = _vorgerechnet()["matrix"]["fehler"]
    st.markdown(
        f"Der eingebaute Fehler **f22** (die Liste beginnt von vorn) ändert mit voller Liste in 150 Eingaben je Art nichts; mit 2 "
        f"Einträgen ändert er {mat['f22']['kurz']['abweichend']['fein']} (feine Ticks) bzw. "
        f"{mat['f22']['kurz']['abweichend']['minuten']} (ganze Minuten) Eingaben. **Kürzen ist aber kein reiner Gewinn:** Bei f02 "
        f"(crane_down zählt auch nie eingetretene Ausfälle) ist es umgekehrt, {mat['f02']['voll']['abweichend']['fein']} bzw. "
        f"{mat['f02']['voll']['abweichend']['minuten']} abweichende Eingaben mit voller Liste und "
        f"{mat['f02']['kurz']['abweichend']['fein']} bzw. {mat['f02']['kurz']['abweichend']['minuten']} mit 2 Einträgen (beide treten "
        "dann in jeder Eingabe mit Liste ein). Vorgerechnet mit Zufalls-Seed 7.")

st.subheader("🔬 Zwei Lesarten, beide grün")
st.markdown("Die erste Beschreibung (Fassung 1) ließ Stellen offen. Zwei Lesarten zu Stellen, die der zweite Entwickler als offen nannte (bei B ist das "
            "strittig), geben **verschiedene Ergebnisse**, und alle Prüfarten ohne Spurnummer und ohne zweite Umsetzung bleiben grün (auch die "
            "Formel-Spezialfälle). Fassung 2 entscheidet die Stellen.")
vorwahl = e.lesart if e.lesart != "referenz" else "A"
gewaehlt = st.radio("Lesart in diesem Experiment", ["A", "B"], index=["A", "B"].index(vorwahl), horizontal=True,
                    format_func=C.LESART_NAMEN.get, key=f"e3_lesart_{vorwahl}")
nummer_frage, stelle, andere, entscheidung = TEXTE[gewaehlt]
st.markdown(f"* **Offene Stelle** (Rückfrage {nummer_frage}): {stelle}\n* **Lesart {gewaehlt}:** {andere}\n* **Fassung 2:** "
            f"{entscheidung}")
if gewaehlt == "B":
    st.caption("Ob Lesart B noch zum Wortlaut passt, lässt sich bestreiten: Fassung 1 ordnet gleichzeitige Gate-Enden nach "
               "Spurnummer. Der zweite Entwickler hat die Stelle trotzdem als offen genannt.")
with st.spinner(f"Prüfe die Lesart auf {n_exp} Eingaben je Art …"):
    befunde_l, beispiel = _lesart(gewaehlt, n_exp, seed_exp)
st.dataframe([{"Eingabeart": ART_KURZ[art], "abweichende Eingaben": f"{len(b.abweichend)} von {b.eingaben}",
               **{P.PRUEFARTEN[k][0]: ("grün" if f.bestanden else f"meldet {f.gemeldet}") for k, f in b.alt.items()},
               "zweite Umsetzung": "grün" if b.zweit.bestanden else f"meldet {b.zweit.gemeldet}",
               "Spurregeln (neu)": f"melden in {b.regeln_gemeldet_in} abweichenden"} for art, b in befunde_l.items()],
             hide_index=True, width="stretch")
fein_l, min_l = befunde_l["fein"], befunde_l["minuten"]
alt_gemeldet = sorted({P.PRUEFARTEN[k][0] for b in befunde_l.values() for k, f in b.alt.items() if not f.bestanden})
kind, text = E.verdikt_lesart(len(fein_l.abweichend), len(min_l.abweichend), n_exp, alt_gemeldet, min_l.zweit.gemeldet,
                              fein_l.regeln_gemeldet_in + min_l.regeln_gemeldet_in,
                              fein_l.regeln_gemeldet_sonst + min_l.regeln_gemeldet_sonst)
getattr(st, kind)(text)
if beispiel is not None:
    i, x_b, ref_b, aus_b = beispiel
    st.markdown(f"**Erste abweichende Eingabe in ganzen Minuten:** Nummer {i} ({eingabe_beschreibung(x_b)}). Die ersten Lkw mit "
                "Unterschied:")
    st.dataframe(lkw_tabelle(E.unterschiede(ref_b, aus_b, x_b.trucks)[:4], x_b, ("Referenz", f"Lesart {gewaehlt}")),
                 hide_index=True, width="stretch")
else:
    st.caption("In ganzen Minuten weicht diese Familie nicht ab.")
st.markdown("**Neu in Fassung 2:** Die Ausgabe nennt die Gate-Spur, und der Ablaufprüfer bekommt drei Regeln dazu (als Prüfart "
            "„Spurnummern-Regeln“ wählbar):")
st.markdown("| Regel | Prüft | Satz der Beschreibung |\n|---|---|---|\n" + "\n".join(
    f"| {k} | {name} | {satz} |" for k, name, satz, _ in P.SPURREGELN))
st.caption("Diese Regeln wurden in Kenntnis beider Lesarten und der betroffenen eingebauten Fehler geschrieben. Dass sie dort melden, "
           "ist deshalb kein unabhängiger Befund, sondern zeigt, was eine Prüfung sehen kann, wenn die Ausgabe es nennt und jemand "
           "danach fragt.")
with st.expander("Die erste Beschreibung (Fassung 1, im Wortlaut)"):
    st.markdown(B.FASSUNG_1)
with st.expander("Die berichtigte Beschreibung (Fassung 2)"):
    st.markdown(B.FASSUNG_2)
with st.expander("Die elf Rückfragen des zweiten Entwicklers"):
    st.markdown("| Nr. | Unklare Stelle | Entscheidung in Fassung 2 | Auf dieser Seite |\n|---|---|---|---|\n" + "\n".join(
        f"| {nr} | {frage} | {antwort} | {ort or '–'} |" for nr, frage, antwort, ort in B.UNKLARHEITEN))
    st.markdown("Zu Rückfrage 5 nannte der zweite Entwickler als Beispiel, dass ein nachrückender blockierter und ein im selben "
                "Zeitpunkt am Gate fertiger Lkw gleichzeitig in den Puffer kommen. Das **kann nicht eintreten:** Solange jemand "
                "blockiert, ist der Puffer nach dem Nachrücken wieder voll. Offen bleibt die Frage für zwei gleichzeitige "
                "Gate-Enden. Bemerkt hat das der zweite Prüfer beim Ableiten seiner Situationsliste.")

st.subheader("🔬 Eine Prüfung, die am richtigen Programm anschlägt")
st.markdown("Naheliegende Prüfbeziehung: **„Kürzere Zeiten machen keinen Lkw später fertig.“** Zwei Lkw (Ankunft 0 und 10 min, "
            "Gate je 1 min), ein Kran, der nach 2,5 min Arbeit einmal 5 min ausfällt. Der erste Kranauftrag dauert 3 oder 2 min, der "
            "zweite 3 min.")
beispiel_bez = E.handbeispiel()
_, rep_lang = E.lauf_mit_reparaturen(E.REFERENZ, E.beispiel_eingabe(C.BEISPIEL_LKW))
_, rep_kurz = E.lauf_mit_reparaturen(E.REFERENZ, E.beispiel_eingabe(C.BEISPIEL_LKW_KURZ))
st.plotly_chart(V.build_beispiel(beispiel_bez["lang"], beispiel_bez["kurz"], rep_lang, rep_kurz), width="stretch",
                key="beispiel_chart")
ende = {k: [E.zahl_de(r["crane_end"] * 1e-6, 0) for r in v["records"]] for k, v in beispiel_bez.items()}
st.markdown(f"Fertig am Kran: mit 3 min nach **{ende['lang'][0]}** und **{ende['lang'][1]} min**, mit 2 min nach "
            f"**{ende['kurz'][0]}** und **{ende['kurz'][1]} min.** Der erste Lkw wird früher fertig, der zweite 5 min später: Beim "
            "kürzeren ersten Auftrag ist die Ausfalluhr noch nicht abgelaufen, und der Ausfall trifft den zweiten.")
haeufig = _vorgerechnet()["haeufigkeit"]
st.dataframe([{"Eingabeart": ART_KURZ[art], "Eingaben": h["eingaben"], "davon mit Ausfallliste": h["mit_liste"],
               "kürzer → ein Lkw später, mit Ausfällen": h["mit_ausfaellen"]["kuerzer"],
               "dasselbe ohne Ausfälle": h["ohne_ausfaelle"]["kuerzer"],
               "ein Pufferplatz mehr → später, mit Ausfällen": h["mit_ausfaellen"]["puffer"],
               "dasselbe ohne Ausfälle ": h["ohne_ausfaelle"]["puffer"]} for art, h in haeufig.items()],
             hide_index=True, width="stretch")
mit = {k: sum(h["mit_ausfaellen"][k] for h in haeufig.values()) for k in ("kuerzer", "puffer")}
ohne = {k: sum(h["ohne_ausfaelle"][k] for h in haeufig.values()) for k in ("kuerzer", "puffer")}
kind, text = E.verdikt_beziehung(mit, ohne, sum(h["eingaben"] for h in haeufig.values()))
getattr(st, kind)(text)
st.markdown(
    """
Vorgerechnet, je Eingabeart 2 000 Eingaben (Zufalls-Seed 100), jede auf **eine Spur und eine Klasse** umgeformt; jede Dauer am Gate und
am Kran wird mit Wahrscheinlichkeit 0,3 halbiert (abgerundet, mindestens 1 Tick; eine 1 bleibt 1). Welcher Auftrag den Ausfall abbekommt, hängt an der **Summe der Arbeit davor**. Ohne
Ausfälle folgt „kürzer schadet nie“ bei einer Spur und einer Klasse aus einer Rechnung aus Maximum und Summe (siehe 📐). Mit Ausfällen
ist die Zeit am Kran keine eigene Eigenschaft des Auftrags mehr. Bei einer Spur und einer Klasse bleibt „ein Pufferplatz mehr“ dagegen auch mit Ausfällen richtig, weil
die Reihenfolge am Kran dann nicht am Puffer hängt (eigene elementare Herleitung, nicht von außen gegengelesen). Die Prüfart
„Prüfbeziehungen“ dieser Seite verlangt für beide Beziehungen: keine Ausfälle. Wann Verkürzen allgemein nicht schadet, behandelt
„Schadet „schneller“ nie?“, was ein Ausfall mit dem angefangenen Auftrag macht, „Die unterbrochene Uhr“.
"""
)
st.markdown("**Gleitkomma:** Diese Seite rechnet in ganzen Ticks, damit „zum selben Zeitpunkt“ eindeutig ist. Mit Gleitkommazahlen ist "
            "0,1 + 0,2 nicht gleich 0,3; zwei rechnerisch gleichzeitige Ereignisse können dann auseinanderfallen, und die Regel für "
            "Gleichzeitiges greift nicht. Was daran hängt und mit welchen Eingaben man es sieht, behandelt „Gleichzeitige "
            "Ereignisse“.")

if FEHLER is not None:
    st.subheader("🔬 24 eingebaute Fehler, offen gelegt")
    st.info(T.FEHLER_SATZ)
    liste_tab, matrix_tab = st.tabs(["Fehlerliste", "Fehler mal Prüfart"])
    with liste_tab:
        st.dataframe([{"Fehler": f.kennung, "Kategorie": f.kategorie, "Was falsch ist": f.beschreibung,
                       "Stelle (ersetzte Funktion)": f.stelle, "Kann nur wirken, wenn": f.wirkt} for f in FEHLER.LISTE],
                     hide_index=True, width="stretch")
        st.caption("Jeder Fehler ersetzt genau eine Funktion des Simulators; sie stehen in der Datei spr_fehler.py.")
    with matrix_tab:
        vor = _vorgerechnet()["matrix"]
        mliste = st.radio("Ausfallliste der Matrix", list(C.LISTE_NAMEN), format_func=C.LISTE_NAMEN.get, horizontal=True,
                          key="matrix_liste")
        schluessel = []
        for art in E.MATRIX_ARTEN:
            for art_e in ((None,) if art in E.OHNE_ART else C.ART_WAHL):
                kurz = "" if art_e is None else (" · fein" if art_e == "fein" else " · Min.")
                schluessel.append((SPALTENNAME[art] + kurz, E.zellenschluessel(art, art_e)))
        st.dataframe([{"Fehler": f.kennung, **{kopfzeile: SYMBOL[vor["fehler"][f.kennung][mliste]["zellen"][k]]
                                                for kopfzeile, k in schluessel},
                       "abweichend fein / Min.": f"{vor['fehler'][f.kennung][mliste]['abweichend']['fein']} / "
                                                  f"{vor['fehler'][f.kennung][mliste]['abweichend']['minuten']}"}
                      for f in FEHLER.LISTE], hide_index=True, width="stretch")
        st.markdown("**–** nicht erreicht: Bei allen Eingaben, mit denen diese Prüfart das Programm aufruft, ist die Ausgabe wie die "
                    "der Referenz. **○** erreicht, nicht bemerkt: Die Ausgabe ist irgendwo anders, die Prüfart meldet nichts. "
                    "**●** bemerkt.")
        st.caption(f"Vorgerechnet: {vor['zahl']} Eingaben je Art, Zufalls-Seed {vor['seed']} (unabhängig von den Reglern links); "
                   "Handfälle und Formeln haben eigene Eingaben. „Abweichend“ zählt die Eingaben der Familie mit anderer Ausgabe.")
    mat = _vorgerechnet()["matrix"]["fehler"]
    st.markdown(
        f"""
**Drei Fälle zum Nachsehen** (als Voreinstellung oder Fehlerwahl links):
* **f09** (gleichzeitig fertige Spuren in der Reihenfolge des Einplanens): Mit ganzen Minuten ist die Ausgabe in
  {mat['f09']['voll']['abweichend']['minuten']} von 150 Eingaben anders. Der Ablaufprüfer sieht diese Läufe und meldet nichts, denn
  keine seiner Eigenschaften sagt, **welche** von zwei gleichzeitig fertigen Spuren zuerst an die Reihe kommt. In den 150 Eingaben
  mit feinen Ticks wird der Fehler nicht erreicht.
* **f16** (am längsten freie Spur zuerst): Bei feinen Ticks ändert er **nur die Spurnummer** ({mat['f16']['voll']['nur_spur']['fein']}
  von {mat['f16']['voll']['abweichend']['fein']} abweichenden Eingaben), die in Fassung 1 nicht zur Ausgabe gehörte. Mit ganzen Minuten
  ändern sich in den meisten abweichenden Eingaben auch Zeiten
  ({mat['f16']['voll']['abweichend']['minuten'] - mat['f16']['voll']['nur_spur']['minuten']} von
  {mat['f16']['voll']['abweichend']['minuten']}). Der Ablaufprüfer meldet in beiden Fällen nichts: Er schaut nicht auf die Spur, und
  auch die geänderten Zeiten erfüllen jede seiner Eigenschaften.
* **f22** (die Ausfallliste beginnt von vorn): In den vorgerechneten Eingaben mit voller Liste **nie erreicht**, bei keiner Prüfart.
  Mit 2 Einträgen weicht er in {mat['f22']['kurz']['abweichend']['minuten']} von 150 Eingaben ab (ganze Minuten), und der Ablaufprüfer
  meldet ihn.

„Nicht erreicht“ und „erreicht, nicht bemerkt“ sind **verschiedene Gründe** für dasselbe grüne Ergebnis: Dort fehlt die Eingabe, hier
die Eigenschaft, auf die jemand schaut.
"""
    )

st.markdown("---")

# --- Gegenprobe ----------------------------------------------------------------------------------------------------------------------------

st.markdown("## 🧮 Gegenprobe")
zweit_tab, luecke_tab, eigen_tab, formel_tab = st.tabs(
    ["Zweite Umsetzung", "Auch die Prüfung hatte eine Lücke", "Eigenschaften und Beziehungen", "Formel-Spezialfälle"])
with zweit_tab:
    st.markdown("Die **zweite Umsetzung** rechnet ohne Ereignisliste und mit exakten Brüchen. Aufbau und Entscheidungen an den offenen "
                "Stellen stammen von einem zweiten Entwickler (KI-Modell derselben Familie), der nur Fassung 1 kannte. Für Fassung 2 "
                "wurde sie **in Kenntnis des ersten Simulators** angepasst (Spurnummer in der Ausgabe, ganze Zahlen). Verglichen wird "
                "das oben gewählte Programm auf der oben gewählten Familie.")
    with st.spinner("Vergleiche mit der zweiten Umsetzung …"):
        befund_z, detail = _gegenprobe(e)
    kind, text = E.verdikt_gegenprobe(befund_z.gemeldet, befund_z.geprueft, name_programm)
    getattr(st, kind)(text)
    if detail is not None:
        i, x_z, aus_z, zweite_z = detail
        st.markdown(f"Erste Abweichung in Eingabe {i} ({eingabe_beschreibung(x_z)}): {befund_z.meldung}.")
        unter = E.unterschiede(aus_z, zweite_z, x_z.trucks)[:4]
        if unter:
            st.dataframe(lkw_tabelle(unter, x_z, ("geprüftes Programm", "zweite Umsetzung")), hide_index=True, width="stretch")
    st.caption("Eine Meldung hier heißt nur: verschieden. In „Zwei Lesarten“ meldet der Vergleich, weil der zweite Entwickler an "
               "dieser Stelle wie die Referenz entschieden hat; hätte er anders gelesen, wäre die Meldung bei der Referenz gekommen.")
with luecke_tab:
    st.markdown("Die Eigenschaft I9 des Ablaufprüfers hieß zuerst: **Unter den blockierten Lkw** rückt der länger blockierte nicht "
                "später nach. Ein Gegenleser ohne die Fehlerliste fand von Hand eine falsche Ausgabe, die damit und mit allen anderen "
                "Eigenschaften und den drei Spurregeln besteht: Ein gerade am Gate fertiger Lkw nimmt dem länger wartenden den Kran "
                "weg. Er war nie blockiert, also wurde er nicht verglichen.")
    st.markdown("Eingabe: 2 Spuren, kein Puffer, keine Ausfälle; (Ankunft, Gate, Kran) in Minuten: Lkw 0 (0, 1, 10), Lkw 1 "
                "(0, 2, 1), Lkw 2 (0, 10, 1).")
    richtig, falsch = E.luecke_ausgaben()
    x_l = E.beispiel_eingabe(E.LUECKE_LKW, E.LUECKE_CFG, (), 1.0)
    st.dataframe(lkw_tabelle(E.unterschiede(richtig, falsch, E.LUECKE_LKW), x_l, ("richtig", "vorgedrängt")), hide_index=True,
                 width="stretch")
    befund_l = E.luecke_befund()
    st.dataframe([{"Ausgabe": {"richtig": "richtig", "falsch": "vorgedrängt"}[k],
                   "Ablaufprüfer, alte I9": "grün" if v["alt"] is None else v["alt"],
                   "Spurregeln R1 bis R3": "grün" if v["regeln"] is None else v["regeln"],
                   "Ablaufprüfer, neue I9": "grün" if v["neu"] is None else v["neu"]} for k, v in befund_l.items()],
                 hide_index=True, width="stretch")
    st.markdown("Jetzt vergleicht I9 **alle** Lkw: Wer früher am Gate fertig war, kommt nicht später weg. In keiner der 16 200 "
                "Ausgaben, mit denen die alte und die neue Fassung verglichen wurden (Referenz, beide Lesarten und die eingebauten "
                "Fehler auf je 600 Eingaben), ändert sich dadurch, ob der Ablaufprüfer meldet. Die Lücke war also ohne Folgen für die "
                "Zahlen dieser Seite, aber sie war da, und kein grünes Ergebnis hatte sie angezeigt.")
with eigen_tab:
    st.markdown("**Die 11 Eigenschaften des Ablaufprüfers**")
    st.markdown("| | Eigenschaft | Satz der Beschreibung |\n|---|---|---|\n" + "\n".join(
        f"| {k} | {name} | {satz} |" for k, name, satz, _ in P.INVARIANTEN))
    st.markdown("**Die 7 Prüfbeziehungen und ihre Voraussetzungen**")
    st.markdown("| | Beziehung | Voraussetzung |\n|---|---|---|\n" + "\n".join(
        f"| {k} | {satz} | {vor} |" for k, satz, vor, _ in P.BEZIEHUNGEN))
with formel_tab:
    if a.formelzeilen is None:
        st.info("Die Formel-Spezialfälle laufen, wenn sie links unter „Prüfarten“ gewählt sind.")
    else:
        st.dataframe([{"Fall": z["name"], "Formel in min": E.zahl_de(z["formel"], 3), "Mittel in min": E.zahl_de(z["mittel"], 3),
                       "Standardfehler": E.zahl_de(z["fehler"], 3), "im Band": "ja" if z["im_band"] else "nein"}
                      for z in a.formelzeilen], hide_index=True, width="stretch")
        st.caption("10 Wiederholungen mit festen eigenen Zufallszahlen, je 12 000 Lkw (die ersten 1 200 zählen nicht), beim Takt "
                   "3 000. Band: 4 Standardfehler plus ein Anteil des Formelwerts (0,5 bis 3 %). Wo der Kran keine Rolle spielen soll, "
                   "dauert seine Arbeit 1 Tick.")

st.markdown("---")

# --- Grenzen -------------------------------------------------------------------------------------------------------------------------------

st.subheader("🚧 Wo die Annahmen enden")
st.markdown(
    """
| Annahme | Was offen bleibt |
|---|---|
| **Die Beschreibung ist richtig** | Geprüft wird nur das Programm gegen die Beschreibung. Ob die Anlage so arbeitet, prüft keine dieser Prüfungen. |
| **Prüfung und Programm irren unabhängig** | Hier stammen Beschreibung, Programme, Prüfungen und Fehlerliste aus derselben Modellfamilie. Teilen Programm und Prüfung dieselbe falsche Annahme, bleibt diese Prüfung grün; [Markov-Warteschlangen](https://github.com/sebastian-hanisch/markov-queue-demo) berichtet einen Fall, in dem Formel, Simulation und Test dieselbe falsche Definition teilten. |
| **Eine zweite Umsetzung findet Fehler** | Nur wo beide verschieden entscheiden. Wo beide dieselbe falsche Lesart haben, ist sie grün. |
| **Die Situationsliste ist vollständig** | Sie ist es nicht: Ein zweiter Prüfer (KI-Modell derselben Familie) ohne Fehlerliste und ohne die 19er-Liste leitete 96 Situationen ab; in den 19 fehlen etwa gleichzeitige Ankünfte. |
| **Dieselben Zahlen in jedem Lauf** | Die Zählungen hängen an Eingabeart, Zahl, Zufalls-Seed und Länge der Ausfallliste. |
"""
)
st.caption("Verwandt: Das Prüfen eines einzelnen Servers mit Handrechnung, Little und Lindley zeigt "
           "[M/M/1](https://github.com/sebastian-hanisch/mm1-queue-demo); Testpläne, die alle Paare von Einstellungen abdecken, "
           "[Paarweises Testen](https://github.com/sebastian-hanisch/paarweises-testen-demo).")

with st.expander("⚠️ Annahmen, Grenzen und bekannte Probleme"):
    st.markdown(T.ANNAHMEN_MARKDOWN)

with st.expander("📐 Mathematische Formulierung"):
    # erklaerseite:lesehilfe:start (erzeugt von tools/set_demo_explainer.py (Website-Repo) aus tools/content/explainers/simulator-pruefen-erklaert.json, nicht von Hand ändern)
    st.markdown(
        r"""
**Lesehilfe.** Gegeben sind die Zahl der Spuren $c$, die Pufferplätze $K$, je Lkw Ankunft und Arbeitszeiten und eine Ausfallliste. Gesucht sind je Lkw die Spur und die Zeiten. Die Formeln beschreiben die Ausfalluhr, eine Reihenfolge-Eigenschaft und eine Rekursion für eine Spur.

| Symbol | Bedeutung |
|---|---|
| $c$, $K$ | Zahl der Gate-Spuren und der Pufferplätze |
| $a_i$, $u_i$ | Ankunft des Lkw $i$ und sein Eil-Kennzeichen |
| $g_i$, $k_i$ | Gate-Dauer und Kranarbeit des Lkw $i$ in Ticks |
| $(U_j, R_j)$ | Ausfall $j$: Arbeitszeit bis zum Ausfall und Reparaturzeit |
| $S_j$ | Summe $U_1 + \dots + U_j$: aufgelaufene Arbeit, bei der Ausfall $j$ fällig ist |
| $W$ | Arbeit aller früher am Kran bedienten Lkw |
| $\ell_i$ | Spur des Lkw $i$ |
| $s_i$, $e_i$ | Gate-Beginn und Gate-Ende |
| $v_i$ | Zeitpunkt, zu dem die Spur frei wird |
| $b_i$, $f_i$ | Kranbeginn und Kranende |
| $d_i$ | Belegzeit des Krans durch Lkw $i$ |

[Schritt für Schritt erklärt, mit Herleitung und Literatur](https://sebastianhanisch.net/simulator-pruefen-erklaert.html#fachleute)
        """
    )
    # erklaerseite:lesehilfe:end
    st.markdown(
        r"""
**Gegeben:** Spurzahl $c$, Puffer $K$, je Lkw $i = 0, \dots, n-1$ Ankunft $a_i$, Eil-Kennzeichen $u_i$, Gate-Dauer $g_i \ge 1$ und
Kranarbeit $k_i \ge 1$ (ganze Ticks), dazu Ausfälle $(U_j, R_j)$. **Gesucht:** je Lkw Spur $\ell_i$ und die Zeiten
$s_i$ (Gate-Beginn), $e_i = s_i + g_i$, $v_i$ (Spur frei), $b_i$ (Kranbeginn), $f_i$ (Kranende).

**Ausfalluhr in Arbeitszeit.** Ausfall $j$ ist fällig, wenn der Kran insgesamt $S_j$ Ticks gearbeitet hat:
"""
    )
    st.latex(r"S_j = U_1 + U_2 + \dots + U_j")
    st.markdown(r"Sei $W$ die Arbeit aller früher am Kran bedienten Lkw. Dann belegt Lkw $i$ den Kran so lange:")
    st.latex(r"f_i - b_i = k_i + \sum_{j \,:\, W \le S_j < W + k_i} R_j")
    st.markdown(r"""Ein Ausfall genau am Arbeitsende ($S_j = W + k_i$) gehört zum nächsten Beginn.

**Eigenschaften (Ablaufprüfer).** Etwa I9: Wer früher am Gate fertig war, verlässt es nicht später:""")
    st.latex(r"e_i < e_j \;\Rightarrow\; v_i \le v_j")
    st.markdown(r"""Die übrigen stehen im Reiter „Eigenschaften und Beziehungen“. R1 und R3 (Spurnummern), für $\ell_i < \ell_j$ und
$e_i = e_j$:""")
    st.latex(r"v_i \le v_j \quad\text{und, falls } v_i = v_j\text{,}\quad b_i < b_j")
    st.markdown(r"""**Eine Spur, eine Klasse** (die Lkw bleiben in Nummernfolge), $d_i$ = Belegzeit des Krans. Mit $e_i = s_i + g_i$ gilt""")
    st.latex(r"s_i = \max(a_i,\; v_{i-1})")
    st.latex(r"v_i = \max(e_i,\; b_{i-K}) \quad (K \ge 1), \qquad v_i = \max(e_i,\; f_{i-1}) \quad (K = 0)")
    st.latex(r"b_i = \max(v_i,\; f_{i-1}), \qquad f_i = b_i + d_i")
    st.markdown(r"""(Glieder mit negativem Index entfallen.) **Ohne Ausfälle** ist $d_i = k_i$: Alle Zeiten entstehen aus Maximum und Summe
und werden mit kleineren $g_i, k_i$ nie größer. Mehr Puffer ersetzt $b_{i-K}$ durch das nie spätere $b_{i-K-1}$ (und bei $K=0$ das
$f_{i-1}$ durch $b_{i-1} \le f_{i-1}$). **Mit Ausfällen** ist $d_i$ die Summe oben. Sie hängt an $W = k_0 + \dots + k_{i-1}$ und ist
**nicht** monoton in den $k$: Deshalb gilt „kürzer schadet nie“ nicht mehr. Bei festen $k$ hängt $d_i$ nicht am Puffer, also bleibt „ein
Pufferplatz mehr schadet nie“. Eigene elementare Herleitung, nicht von außen gegengelesen; die Tests vergleichen diese Rechnung mit dem
Simulator.

**Voraussetzungen der Prüfbeziehungen:** B4 und B5 laufen auf eine Spur, eine Klasse, ohne Ausfälle umgeformt; B2 gilt, weil die
Ausfalluhr nur Arbeit zählt; B1 braucht keine Voraussetzung (Verdoppeln ist auch in binärer Gleitkommarechnung exakt, solange nichts überläuft).

**Literatur** (in Teilen gelesen): Sargent, R. G. (2015), An Introductory Tutorial on Verification and Validation of Simulation Models,
Winter Simulation Conference, nennt das Neuprogrammieren kritischer Teile zum Vergleich als Verifikationstechnik. Balci, O. (1997),
Verification, Validation and Accreditation of Simulation Models, Winter Simulation Conference, führt Zusicherungen (assertion checking)
und das Einbauen von Fehlern (fault insertion testing) in seiner Übersicht der Techniken auf und hält vollständiges Testen für
unmöglich. Beziehungen zwischen Läufen als Prüfung heißen metamorphes Testen: Chen, T. Y., Cheung, S. C. und Yiu, S. M. (1998),
Metamorphic Testing: A New Approach for Generating Next Test Cases, Bericht HKUST-CS98-01 (arXiv 2002.12543), leiten aus bestandenen
Testfällen neue ab und kommen dabei ohne Prüforakel aus. Nichts davon ist hier neu.
"""
    )

st.markdown("---")
st.caption(
    "Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – "
    "Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). "
    "Mehr zur Reihe: [Ereignisdiskrete Simulation: Uhr, Stau, Prüfung](https://sebastianhanisch.net/konzepte-ereignissimulation.html)."
)
