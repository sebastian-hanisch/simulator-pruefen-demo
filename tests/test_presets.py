"""Presets: Vollständigkeit, gültige Werte, Standard-Preset gleich Standardeinstellung, Permalink-Werte."""

import spr_constants as C
import spr_evaluation as E
import spr_presets as P


def test_jedes_preset_hat_hilfe_und_alle_schluessel():
    assert set(C.PRESETS) == set(C.PRESET_HELP)
    for name, preset in C.PRESETS.items():
        assert set(preset) == set(P.PRESET_KEYS), name
        assert C.PRESET_HELP[name]


def test_preset_werte_liegen_in_den_reglergrenzen():
    for name, p in C.PRESETS.items():
        assert p["art"] in C.ART_WAHL and p["zahl"] in C.ZAHLEN and p["liste"] in C.LISTE_NAMEN, name
        assert p["lesart"] in C.LESART_NAMEN and p["fehler"] in C.FEHLER_WAHL and set(p["pruef"]) <= set(C.PRUEF_WAHL)
        assert 0 <= p["seed"] <= C.SEED_MAX
        assert p["fehler"] == "keiner" or p["lesart"] == "referenz"


def test_standard_preset_ist_die_standardeinstellung():
    erster = next(iter(C.PRESETS))
    assert E.Einstellung(**C.PRESETS[erster]) == E.Einstellung()


def test_setting_specs_decken_jedes_feld_ab():
    assert set(P.PRESET_KEYS.values()) == set(P.SETTING_SPECS)
    assert set(P.PRESET_KEYS) == set(E.Einstellung.__dataclass_fields__)


def test_permalink_werte_werden_begrenzt_oder_verworfen():
    s = P.SETTING_SPECS
    assert P.lies_wert(s["seed_input"], "5000") == C.SEED_MAX and P.lies_wert(s["seed_input"], "-3") == 0
    assert P.lies_wert(s["seed_input"], "x") is None
    assert P.lies_wert(s["zahl_slider"], "150") == 150 and P.lies_wert(s["zahl_slider"], "77") is None
    assert P.lies_wert(s["fehler_select"], "f99") is None and P.lies_wert(s["fehler_select"], "f22") == "f22"
    assert P.lies_wert(s["pruef_multi"], "zweit,hand,quatsch") == ["hand", "zweit"]
    assert P.lies_wert(s["pruef_multi"], "keine") == []


def test_ohne_fehlerdatei_fallen_die_fehler_presets_weg(monkeypatch):
    monkeypatch.setattr(P, "hat_fehlerliste", lambda: False)
    assert all(p["fehler"] == "keiner" for p in P.presets().values()) and len(P.presets()) == len(C.PRESETS) - 2
