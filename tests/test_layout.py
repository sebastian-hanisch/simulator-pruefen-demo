"""Layout (DEMO-PLAYBOOK §2): fester Kopf, Schnellstart oben in der Seitenleiste, aktives Preset hervorgehoben.

Die Hervorhebung ist zustandslos (`aktives_preset` vergleicht die wirksamen Werte mit jedem Preset). Der Test unten stellt sicher,
dass wirklich jeder Regler der Seitenleiste in SETTING_SPECS steht."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

import spr_constants as C
import spr_presets as P

APP = str(Path(__file__).resolve().parent.parent / "app.py")
REGLER_ARTEN = ("slider", "number_input", "select_slider", "selectbox", "radio", "multiselect", "toggle", "checkbox",
                "text_input")


def _app() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=300)
    at.run()
    assert not at.exception, [str(e) for e in at.exception]
    return at


def _typen(at) -> dict:
    return {b.label: b.proto.type for b in at.sidebar.button if b.label in C.PRESETS}


def _markiert(at) -> list:
    return [name for name, typ in _typen(at).items() if typ == "primary"]


def _regler(at, key):
    for art in REGLER_ARTEN:
        try:
            return getattr(at.sidebar, art)(key=key)
        except KeyError:
            continue
    raise AssertionError(f"Regler {key} steht nicht in der Seitenleiste")


def test_presets_stehen_in_der_seitenleiste_und_der_titel_im_festen_kopf():
    at = _app()
    assert [b.label for b in at.sidebar.button][: len(C.PRESETS)] == list(C.PRESETS)
    assert not [b for b in at.main.button if b.label in C.PRESETS]
    assert "st-key-kopf" in " ".join(h.proto.body for h in at.get("html"))
    assert _markiert(at) == [next(iter(C.PRESETS))]


def test_jeder_regler_der_seitenleiste_steht_in_setting_specs():
    at = _app()
    schluessel = {w.key for art in REGLER_ARTEN for w in getattr(at.sidebar, art) if w.key}
    assert schluessel == set(P.SETTING_SPECS), schluessel ^ set(P.SETTING_SPECS)


def _passendes_preset(at) -> list:
    """Welches Preset passt nach dem Stand der Regler? (Höchstens eines, sonst keines.)"""
    import spr_evaluation as E

    werte = {}
    for state_key, spec in P.SETTING_SPECS.items():
        wert = at.session_state[state_key] if state_key in at.session_state else at.session_state[P.KEPT[state_key]]
        werte[P.FELD[state_key]] = tuple(wert) if state_key == "pruef_multi" else wert
    jetzt = E.normalisiere(E.Einstellung(**werte))
    return [n for n, p in C.PRESETS.items() if E.normalisiere(E.Einstellung(**p)) == jetzt]


AENDERUNGEN = (("art_radio", "minuten"), ("zahl_slider", 10), ("liste_radio", "kurz"), ("lesart_radio", "B"),
               ("pruef_multi", ["hand"]), ("seed_input", 8), ("fehler_select", "f01"))


def test_jede_aenderung_hebt_die_alte_markierung_auf():
    """Eine Sitzung, damit die 150er-Rechnung nicht für jeden Regler neu anfällt: ändern, prüfen, Preset wieder anklicken."""
    at = _app()
    alt = next(iter(C.PRESETS))
    for state_key, wert in AENDERUNGEN:
        _regler(at, state_key).set_value(wert).run()
        assert not at.exception, state_key
        assert alt not in _markiert(at) and _markiert(at) == _passendes_preset(at), state_key
        at.sidebar.button(key=f"preset_{alt}").click().run()
        assert _markiert(at) == [alt], state_key


def test_die_regler_decken_alle_aenderungen_ab():
    assert {k for k, _ in AENDERUNGEN} == set(P.SETTING_SPECS)


def test_handfaelle_blenden_drei_regler_aus_und_behalten_ihre_werte():
    at = _app()
    at.sidebar.radio(key="art_radio").set_value("minuten").run()
    at.sidebar.number_input(key="seed_input").set_value(123).run()
    at.sidebar.select_slider(key="zahl_slider").set_value(4).run()
    assert not at.exception
    assert [r.key for r in at.sidebar.radio] == ["lesart_radio"] and not at.sidebar.number_input
    at.sidebar.select_slider(key="zahl_slider").set_value(50).run()
    assert at.sidebar.radio(key="art_radio").value == "minuten" and at.sidebar.number_input(key="seed_input").value == 123


def test_fehler_und_lesart_schliessen_sich_aus():
    at = _app()
    at.sidebar.radio(key="lesart_radio").set_value("A").run()
    at.sidebar.selectbox(key="fehler_select").set_value("f09").run()
    assert at.sidebar.radio(key="lesart_radio").value == "referenz"
    at.sidebar.radio(key="lesart_radio").set_value("B").run()
    assert at.sidebar.selectbox(key="fehler_select").value == "keiner" and not at.exception
