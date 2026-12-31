"""Propriétés, au OK : quelle courbe de référence va en fond (_apply_final_coffee)."""

from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock

import pytest

from artisanlib.roast_properties import editGraphDlg
from plus import final_coffee as fc

AURORE: fc.FinalCoffee = {'id': 'f:aurore', 'label': 'Aurore', 'kind': 'blend', 'code': 'AUR',
    'curve': {'id': '0b6e8a52-1d5a-4c55-9b7e-0a4c2f1d3e10', 'label': 'COLAUR1912D', 'validated': True}}
REFERENCE = '/references/0b6e8a52-1d5a-4c55-9b7e-0a4c2f1d3e10/COLAUR1912D.alog'
SUIVIE = '/references/0b6e8a52-1d5a-4c55-9b7e-0a4c2f1d3e11/COLPA2010D.alog'  # la courbe de la broche d'avant
OUVERTE = '/courbes/ma_courbe.alog'


@pytest.fixture(autouse=True)
def _dossier_des_references(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fc, 'references_directory', lambda: '/references')


def _ok(*, vidage: bool, enregistre: bool, choisi: bool = True, ouverte: str|None = None) -> Any:
    """Le OK de la fenêtre. Rend la fenêtre : template_file est la courbe qu'elle va charger."""
    aw = Mock()
    aw.qmc.timeindex = [0, 0, 0, 0, 0, 0, 237 if vidage else 0, 0]
    aw.qmc.flagstart = enregistre
    aw.qmc.backgroundpath = SUIVIE
    dlg = SimpleNamespace(
        aw=aw,
        final_row=SimpleNamespace(current=AURORE, curve_path=REFERENCE, pending=False),
        final_changed=choisi, final_own_file=ouverte,
        plus_coffee_selected='c1', _final_coffee_at_start='c1',
        _final_curve_at_start=AURORE['curve']['id'],
        template_file=None, template_uuid=None)
    dlg._final_curve_id = lambda: editGraphDlg._final_curve_id(dlg)  # type: ignore[arg-type]
    editGraphDlg._apply_final_coffee(dlg)  # type: ignore[arg-type]
    return dlg


def test_avant_la_broche_la_courbe_du_cafe_choisi_se_charge() -> None:
    assert _ok(vidage=False, enregistre=False).template_file == REFERENCE


def test_broche_terminee_a_l_ecran_la_courbe_du_cafe_choisi_se_charge() -> None:
    """Enregistrement arrêté : le torréfacteur prépare la broche suivante."""
    assert _ok(vidage=True, enregistre=False).template_file == REFERENCE


def test_broche_terminee_a_l_ecran_la_courbe_ouverte_a_la_main_se_charge() -> None:
    assert _ok(vidage=True, enregistre=False, ouverte=OUVERTE).template_file == OUVERTE


def test_pendant_le_refroidissement_la_broche_garde_sa_courbe() -> None:
    """L'enregistrement tourne encore : ce qu'on change corrige la broche en cours."""
    assert _ok(vidage=True, enregistre=True).template_file is None
    assert _ok(vidage=True, enregistre=True, ouverte=OUVERTE).template_file is None


def test_broche_terminee_sans_rien_choisir_le_fond_ne_bouge_pas() -> None:
    dlg = _ok(vidage=True, enregistre=False, choisi=False)
    assert dlg.template_file is None
    dlg.aw.clearbackgroundRedraw.assert_not_called()


def test_le_cafe_final_est_toujours_enregistre() -> None:
    dlg = _ok(vidage=True, enregistre=True)
    assert dlg.aw.qmc.plus_final == 'f:aurore'
    assert dlg.aw.qmc.plus_final_label == 'Aurore'
