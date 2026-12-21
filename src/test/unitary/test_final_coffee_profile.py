"""Le café final doit faire l'aller-retour profil ↔ fichier (voir test_profile_entity.py)."""

from pathlib import Path

SRC = Path(__file__).resolve().parents[2]


def _read(rel: str) -> str:
    return (SRC / rel).read_text(encoding='utf-8')


def test_declare_sur_le_canvas_et_dans_le_type_de_profil() -> None:
    canvas = _read('artisanlib/canvas.py')
    assert 'self.plus_final:str|None = None' in canvas
    assert "'plus_final', 'plus_final_label'" in canvas
    atypes = _read('artisanlib/atypes.py')
    assert 'plus_final: str' in atypes
    assert 'plus_final_label: str' in atypes


def test_ecrit_et_relu() -> None:
    main = _read('artisanlib/main.py')
    assert "profile['plus_final'] = encodeLocalStrict(self.qmc.plus_final)" in main
    assert "decodeLocalStrict(profile['plus_final'])" in main


def test_ne_survit_pas_a_un_changement_de_cafe() -> None:
    assert 'self.plus_final = None' in _read('artisanlib/canvas.py')
    assert 'self.qmc.plus_final = None' in _read('artisanlib/main.py')
    assert 'self.aw.qmc.plus_final = None' in _read('plus/schedule.py')
