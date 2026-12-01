"""Permalink (Begrenzen), Presets und Zufalls-Seed-Button.

Bei den vier Handfällen sind Eingabeart, Ausfallliste und Zufalls-Seed ausgeblendet (`KEPT`): Ein Wert, den ein nicht gezeichneter
Regler im Session State hätte, geht verloren oder wird falsch angezeigt. Permalink und Presets legen ihn deshalb nur in `KEPT` ab;
`seed_widget` holt ihn unmittelbar vor dem Zeichnen zurück. Höchstens eine Regel wird ersetzt: Wer einen eingebauten Fehler wählt,
setzt die Lesart auf die Referenz zurück, und umgekehrt.
"""

import importlib.util
import random
from dataclasses import dataclass

import streamlit as st

import spr_constants as C
from spr_evaluation import Einstellung, normalisiere


def hat_fehlerliste() -> bool:
    """Gibt es die Datei mit den eingebauten Fehlern? Ohne sie läuft die Demo ohne Fehlerwahl, Fehler-Presets und Matrix."""
    return importlib.util.find_spec("spr_fehler") is not None


def presets() -> dict:
    if hat_fehlerliste():
        return C.PRESETS
    return {n: p for n, p in C.PRESETS.items() if p["fehler"] == C.KEIN_FEHLER}


def lies_pruefarten(text) -> tuple:
    if isinstance(text, str):
        text = text.split(",")
    return tuple(a for a in C.PRUEF_WAHL if a in text)


@dataclass(frozen=True)
class SettingSpec:
    url_param: str
    caster: type
    default: object
    lo: object = None
    hi: object = None
    options: tuple = ()          # feste Auswahl: andere Werte werden verworfen


def _auswahl(url_param, optionen, default, caster=str):
    optionen = tuple(optionen)
    return SettingSpec(url_param, caster, default, optionen[0], optionen[-1], optionen)


SETTING_SPECS = {
    "art_radio": _auswahl("art", C.ART_WAHL, "fein"),
    "zahl_slider": _auswahl("zahl", C.ZAHLEN, C.DEFAULT_ZAHL, int),
    "liste_radio": _auswahl("liste", C.LISTE_NAMEN, "voll"),
    "lesart_radio": _auswahl("lesart", C.LESART_NAMEN, "referenz"),
    "pruef_multi": SettingSpec("pruef", lies_pruefarten, list(C.PRUEF_STANDARD), [], list(C.PRUEF_WAHL)),
    "seed_input": SettingSpec("seed", int, C.DEFAULT_SEED, 0, C.SEED_MAX),
    "fehler_select": _auswahl("fehler", C.FEHLER_WAHL, C.KEIN_FEHLER),
}
PRESET_KEYS = {"art": "art_radio", "zahl": "zahl_slider", "liste": "liste_radio", "lesart": "lesart_radio",
               "pruef": "pruef_multi", "seed": "seed_input", "fehler": "fehler_select"}
FELD = {state_key: feld for feld, state_key in PRESET_KEYS.items()}
KEPT = {k: f"_kept_{k}" for k in ("art_radio", "liste_radio", "seed_input")}


def init_session_state_defaults():
    """Standardwerte nur für Regler, die in jedem Lauf gezeichnet werden."""
    for state_key, spec in SETTING_SPECS.items():
        if state_key not in KEPT and state_key not in st.session_state:
            st.session_state[state_key] = list(spec.default) if state_key == "pruef_multi" else spec.default


def seed_widget(state_key):
    """Vor dem Zeichnen eines ausblendbaren Reglers: fehlt sein Zustand, kommt der zuletzt gewählte (oder der Standard-)Wert."""
    if state_key not in st.session_state:
        st.session_state[state_key] = st.session_state.get(KEPT[state_key], SETTING_SPECS[state_key].default)


def merke(state_key):
    st.session_state[KEPT[state_key]] = st.session_state[state_key]


def wert(state_key):
    """Der geltende Wert eines Reglers, auch wenn er gerade ausgeblendet ist."""
    spec = SETTING_SPECS[state_key]
    if state_key in st.session_state:
        return st.session_state[state_key]
    if state_key in KEPT:
        return st.session_state.get(KEPT[state_key], spec.default)
    return spec.default


def aktuelle_einstellung() -> Einstellung:
    felder = {FELD[k]: wert(k) for k in SETTING_SPECS}
    felder["pruef"] = tuple(felder["pruef"])
    if not hat_fehlerliste():
        felder["fehler"] = C.KEIN_FEHLER
    return normalisiere(Einstellung(**felder))


def bounds(state_key):
    spec = SETTING_SPECS[state_key]
    return spec.lo, spec.hi


def lies_wert(spec: SettingSpec, text: str):
    """Ein Wert aus der Adresszeile: begrenzt, oder None, wenn er unbrauchbar ist."""
    try:
        value = spec.caster(text)
    except (ValueError, TypeError, OverflowError):
        return None
    if spec.options:
        return value if value in spec.options else None
    if isinstance(value, tuple):
        return list(value)
    return min(spec.hi, max(spec.lo, value))


def load_permalink_settings():
    """Einmal je Sitzung: Werte aus der Adresszeile übernehmen."""
    if "permalink_loaded" in st.session_state:
        return
    qp = st.query_params
    for state_key, spec in SETTING_SPECS.items():
        if spec.url_param in qp:
            value = lies_wert(spec, qp[spec.url_param])
            if value is not None:
                st.session_state[KEPT.get(state_key, state_key)] = value
    fehler = st.session_state.get("fehler_select", C.KEIN_FEHLER)
    if fehler != C.KEIN_FEHLER:
        st.session_state["lesart_radio"] = "referenz"
    st.session_state["permalink_loaded"] = True


def sync_query_params(values):
    """`values`: {state_key: aktueller Wert}; die Adresszeile spiegelt die Konfiguration."""
    try:
        for state_key, value in values.items():
            if state_key == "pruef_multi":
                value = ",".join(value) if value else "keine"
            st.query_params[SETTING_SPECS[state_key].url_param] = str(value)
    except Exception:
        pass


def beim_fehlerwechsel():
    if st.session_state.get("fehler_select", C.KEIN_FEHLER) != C.KEIN_FEHLER:
        st.session_state["lesart_radio"] = "referenz"


def beim_lesartwechsel():
    if st.session_state.get("lesart_radio", "referenz") != "referenz":
        st.session_state["fehler_select"] = C.KEIN_FEHLER


def apply_preset(name):
    for key, state_key in PRESET_KEYS.items():
        value = C.PRESETS[name][key]
        if state_key == "pruef_multi":
            value = list(value)
        if state_key in KEPT:
            st.session_state[KEPT[state_key]] = value
            st.session_state.pop(state_key, None)          # der Regler nimmt den Wert aus KEPT, sobald er gezeichnet wird
        else:
            st.session_state[state_key] = value


def aktives_preset():
    """Name des Presets, dessen wirksame Werte GENAU den aktuellen Einstellungen entsprechen, sonst None."""
    jetzt = aktuelle_einstellung()
    for name, preset in presets().items():
        if normalisiere(Einstellung(**preset)) == jetzt:
            return name
    return None


def sidebar_presets():
    """Schnellstart oben in der Seitenleiste; das aktive Preset ist hervorgehoben (`type="primary"`)."""
    st.header("🎯 Schnellstart")
    st.caption("Ein Beispielszenario laden:")
    aktiv = aktives_preset()
    for name in presets():
        st.button(
            name, width="stretch", on_click=apply_preset, args=(name,), help=C.PRESET_HELP.get(name, ""), key=f"preset_{name}",
            type="primary" if aktiv == name else "secondary",
        )


def randomize_seed():
    neu = random.randint(0, C.SEED_MAX)
    st.session_state["seed_input"] = neu
    st.session_state[KEPT["seed_input"]] = neu
