"""AppTest: Standard, jedes Preset mit seinem Kriterium und Verdikt, jeder Button, jeder Regler an beiden Enden, die Ecken aller
Regler (mit dem teuersten Fall am Reglermaximum), der Permalink, die Achsentypen und Legenden der Diagramme."""

import json
import os
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import spr_constants as C
import spr_evaluation as E
import spr_presets as P

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")
TIMEOUT = int(os.environ.get("APPTEST_TIMEOUT", "300"))
WAEHLER = ("selectbox", "radio", "select_slider", "multiselect", "number_input")


def ohne_fehler(at, wo=""):
    assert not at.exception, (wo, [str(e) for e in at.exception])
    for meldung in at.error:
        assert "Gemeldet hat" in meldung.value or "bricht auf dieser Eingabe ab" in meldung.value, (wo, meldung.value)


def frisch(**params) -> AppTest:
    at = AppTest.from_file(APP_PATH, default_timeout=TIMEOUT)
    for k, v in params.items():
        at.query_params[k] = v
    at.run()
    ohne_fehler(at, params)
    return at


def kernverdikt(at):
    treffer = [(art, x.value) for art in ("success", "info", "warning", "error") for x in getattr(at, art)
               if x.value.startswith("**Alle gewählten") or x.value.startswith("**Gemeldet hat")
               or x.value.startswith("**Keine Prüfart")]
    assert len(treffer) == 1, treffer
    return treffer[0]


def metrik(at, label):
    return next(m.value for m in at.metric if m.label == label)


def test_app_laedt_mit_den_standardwerten():
    at = frisch()
    assert at.title[0].value.endswith("Mein Simulator besteht alle Tests: Was sagt das?")
    assert metrik(at, "Gewählte Prüfarten bestanden") == "5 von 5"
    assert metrik(at, "Situationen vorgekommen") == "14 von 19"
    assert len(at.get("plotly_chart")) == 3                    # Ablauf, Verlauf, Handbeispiel


def kriterium(name, a, kurz=None):
    """Die Abnahmekriterien der Voreinstellungen, hier unabhängig vom Nachmess-Skript ausgeschrieben."""
    n = len(a.daten.eingaben)
    vor = 19 - len(a.daten.nie)
    gruen = all(b.bestanden for b in a.befunde.values())
    if name == "Alles grün":
        return gruen and vor == 14
    if name == "Nur die Handfälle":
        return gruen and vor <= 10
    if name == "Ganze Minuten":
        return gruen and vor == 18
    if name == "Kurze Ausfallliste":
        return gruen and a.daten.zaehlung["S16"] > n / 2
    if name == "Zwei Lesarten":
        return len(a.abweichend) >= 10 and a.befunde["spur"].gemeldet == 0 and a.befunde["zweit"].gemeldet > 0
    if name == "Zwei Lesarten, feine Zeiten":
        return gruen and not a.abweichend
    if name == "Eingebaut: gesehen, nicht bemerkt":
        return len(a.abweichend) >= 10 and a.befunde["spur"].gemeldet == 0
    if name == "Eingebaut: nie erreicht":
        return not a.abweichend and len(kurz.abweichend) >= n / 2
    raise AssertionError(f"kein Kriterium für {name}")


# Preset -> (Art des Kernverdikts, Textteil)
ERWARTET = {
    "Alles grün": ("warning", "5 von 19 Situationen dieser Liste kamen nie vor"),
    "Nur die Handfälle": ("warning", "11 von 19 Situationen dieser Liste kamen nie vor"),
    "Ganze Minuten": ("warning", "1 von 19 Situationen dieser Liste kam nie vor"),
    "Kurze Ausfallliste": ("info", "jede der 19 Situationen"),
    "Zwei Lesarten": ("error", "**Gemeldet hat:** zweite Umsetzung"),
    "Zwei Lesarten, feine Zeiten": ("warning", "in keiner der 150 Eingaben"),
    "Eingebaut: gesehen, nicht bemerkt": ("error", "**Gemeldet hat:** zweite Umsetzung"),
    "Eingebaut: nie erreicht": ("warning", "in keiner der 150 Eingaben"),
}


@pytest.mark.parametrize("name", list(C.PRESETS))
def test_preset_erfuellt_kriterium_und_zeigt_das_passende_verdikt(name):
    e = E.Einstellung(**C.PRESETS[name])
    kurz = E.analyse(E.Einstellung(**dict(C.PRESETS[name], liste="kurz"))) if name == "Eingebaut: nie erreicht" else None
    assert kriterium(name, E.analyse(e), kurz)
    at = frisch()
    at.sidebar.button(key=f"preset_{name}").click().run()
    ohne_fehler(at, name)
    art, teil = ERWARTET[name]
    ist_art, text = kernverdikt(at)
    assert ist_art == art and teil in text, (ist_art, text)
    def markiert():
        return [b.label for b in at.sidebar.button if b.label in C.PRESETS and b.proto.type == "primary"]

    assert markiert() == [name]
    at.run()                                     # bleibt auch im nächsten Lauf markiert
    assert markiert() == [name]


def test_jedes_preset_hat_ein_erwartetes_verdikt():
    assert list(ERWARTET) == list(C.PRESETS)


def test_neue_eingabefamilie_aendert_den_seed():
    at = frisch()
    next(b for b in at.sidebar.button if b.label.startswith("🎲")).click().run()
    ohne_fehler(at)
    assert at.sidebar.number_input(key="seed_input").value != C.DEFAULT_SEED


def regler(at, key):
    for art in WAEHLER:
        try:
            return getattr(at.sidebar, art)(key=key)
        except KeyError:
            continue
    raise AssertionError(key)


ENDEN = {"art_radio": ("fein", "minuten"), "zahl_slider": (4, 500), "liste_radio": ("voll", "kurz"),
         "lesart_radio": ("referenz", "B"), "pruef_multi": ([], list(C.PRUEF_WAHL)), "seed_input": (0, C.SEED_MAX),
         "fehler_select": ("keiner", "f24")}


def test_enden_decken_jeden_regler_ab():
    assert set(ENDEN) == set(P.SETTING_SPECS)


@pytest.mark.parametrize("state_key,rand", [(k, r) for k in ENDEN for r in (0, 1)])
def test_jeder_regler_der_seitenleiste_an_beiden_enden(state_key, rand):
    at = frisch(zahl="10")                       # kleine Grundeinstellung: geprüft wird der eine Regler am Rand
    regler(at, state_key).set_value(ENDEN[state_key][rand]).run()
    ohne_fehler(at, (state_key, rand))


@pytest.mark.parametrize("params", [
    pytest.param({"art": "fein", "zahl": "10", "liste": "voll", "lesart": "referenz", "pruef": "keine", "seed": "0"},
                 id="alle-minima"),
    pytest.param({"art": "minuten", "zahl": "500", "liste": "kurz", "lesart": "B", "pruef": ",".join(C.PRUEF_WAHL),
                  "seed": "999"}, id="teuerster-fall"),
    pytest.param({"zahl": "4", "fehler": "f13", "pruef": ",".join(C.PRUEF_WAHL)}, id="handfaelle-mit-fehler"),
    pytest.param({"art": "minuten", "zahl": "10", "fehler": "f07", "pruef": "hand,spur,regeln,bez,zweit,plaus"},
                 id="fehler-mit-allen"),
])
def test_ecken_aller_regler(params):
    frisch(**params)


def test_schrittregler_im_hauptbereich_an_beiden_enden():
    at = frisch(art="minuten", zahl="10", lesart="A")
    nummer = next(x for x in at.main.number_input)
    for wert in (0, 9):
        at.main.number_input(key=nummer.key).set_value(wert).run()
        ohne_fehler(at, wert)
        nummer = next(x for x in at.main.number_input)
    for grenze in ("min", "max"):
        schieber = at.main.slider[0]
        schieber.set_value(int(getattr(schieber, grenze))).run()
        ohne_fehler(at, grenze)


def test_lesart_im_experiment_umschalten():
    at = frisch(zahl="10")
    wahl = next(r for r in at.main.radio if r.key.startswith("e3_lesart"))
    wahl.set_value("B").run()
    ohne_fehler(at)
    assert any("Lesart B noch zum Wortlaut passt" in c.value for c in at.caption)


def test_matrix_umschalten_zeigt_die_kurze_liste():
    at = frisch(zahl="10")
    at.main.radio(key="matrix_liste").set_value("kurz").run()
    ohne_fehler(at)


def test_permalink_wird_uebernommen_begrenzt_und_gespiegelt():
    at = frisch(art="minuten", zahl="50", liste="kurz", lesart="A", pruef="spur,zweit", seed="12")
    assert at.sidebar.radio(key="art_radio").value == "minuten"
    assert at.sidebar.select_slider(key="zahl_slider").value == 50
    assert at.sidebar.multiselect(key="pruef_multi").value == ["spur", "zweit"]
    assert at.sidebar.number_input(key="seed_input").value == 12
    assert at.query_params["lesart"] in ("A", ["A"]) and at.query_params["pruef"] in ("spur,zweit", ["spur,zweit"])
    kaputt = frisch(art="x", zahl="abc", seed="-7", fehler="f77")
    assert kaputt.sidebar.radio(key="art_radio").value == "fein"
    assert kaputt.sidebar.number_input(key="seed_input").value == 0
    assert kaputt.sidebar.selectbox(key="fehler_select").value == "keiner"
    beides = frisch(lesart="A", fehler="f09", zahl="10")
    assert beides.sidebar.radio(key="lesart_radio").value == "referenz"


def test_ausklapper_in_der_vorgesehenen_reihenfolge():
    labels = [e.label for e in frisch().expander]
    wichtig = ["So funktioniert die Prüfung", "Die erste Beschreibung (Fassung 1, im Wortlaut)",
               "Die berichtigte Beschreibung (Fassung 2)", "⚠️ Annahmen, Grenzen und bekannte Probleme",
               "📐 Mathematische Formulierung"]
    assert [x for x in labels if x in wichtig] == wichtig and labels[-1] == wichtig[-1]


def test_der_feste_satz_steht_vor_der_fehlerliste():
    from spr_texte import FEHLER_SATZ

    assert any(x.value == FEHLER_SATZ for x in frisch().info)


def test_ampeltext_bei_den_handfaellen_steht_im_dativ():
    at = frisch(zahl="4", fehler="f13")
    texte = [m.value for m in at.main.markdown]
    assert any(t.startswith("🔴 **Handfälle:** Meldung in 1 von 4 Handfällen") for t in texte), [t for t in texte if "🔴" in t]


def test_achsen_sind_kategorien_und_legenden_oben():
    """Gantt-Diagramme: y als Kategorienachse (sonst bleiben Zeilen leer), Legende am oberen Rand der Abbildung."""
    at = frisch(art="minuten", zahl="10", lesart="A")
    karten = [json.loads(c.proto.spec) for c in at.get("plotly_chart")]
    assert len(karten) == 4
    gantt = [k for k in karten if any(t.get("type") == "bar" for t in k["data"])]
    assert len(gantt) == 3
    for k in gantt:
        assert k["layout"]["yaxis"]["type"] == "category" and k["layout"]["yaxis"]["categoryorder"] == "array"
    for k in karten:
        legende = k["layout"]["legend"]
        assert legende["yref"] == "container" and legende["yanchor"] == "top" and k["layout"]["margin"]["t"] >= 60
        assert all(len(k["layout"][a].get("title", {}).get("text", "")) <= 15 for a in ("xaxis", "yaxis"))
        assert k["layout"]["xaxis"]["fixedrange"] and k["layout"]["yaxis"]["fixedrange"]
