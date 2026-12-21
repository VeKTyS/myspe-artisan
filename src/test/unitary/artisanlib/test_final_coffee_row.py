"""La ligne « Café final » : une question à la fois, et jamais la courbe d'un autre café."""

import time
from collections.abc import Callable, Generator

import pytest
from PyQt6.QtWidgets import QApplication

from artisanlib import final_coffee_row as row_module
from artisanlib.final_coffee_row import FinalCoffeeRow
from artisanlib.myspresso_i18n import set_locale
from plus import final_coffee as fc

PA: fc.FinalCoffee = {'id': 'f:pa', 'label': 'Café du Parc', 'kind': 'simple', 'code': 'PA',
    'curve': {'id': '0b6e8a52-1d5a-4c55-9b7e-0a4c2f1d3e11', 'label': 'COLPA2010D', 'validated': True}}
RN: fc.FinalCoffee = {'id': 'f:rn', 'label': 'Restaurant Nova', 'kind': 'simple', 'code': 'RN'}
AURORE: fc.FinalCoffee = {'id': 'f:aurore', 'label': 'Aurore', 'kind': 'blend', 'code': 'AUR',
    'curve': {'id': '0b6e8a52-1d5a-4c55-9b7e-0a4c2f1d3e10', 'label': 'COLAUR1912D', 'validated': True}}
FINALS = [PA, RN, AURORE]
# la même, que Thomas n'a pas encore validée
DRAFT: fc.FinalCoffee = {**AURORE, 'curve': {**AURORE['curve'], 'validated': False}}


@pytest.fixture(scope='module')
def app() -> Generator[QApplication, None, None]:
    instance = QApplication.instance() or QApplication([])
    assert isinstance(instance, QApplication)
    yield instance


@pytest.fixture
def row(app: QApplication, monkeypatch: pytest.MonkeyPatch) -> FinalCoffeeRow:
    del app
    monkeypatch.setattr(row_module.fc, 'fetch_reference', lambda curve: f"/ref/{curve['label']}.alog")
    res = FinalCoffeeRow()
    res.set_finals(FINALS, None, None)
    return res


def _wait(condition: Callable[[], bool]) -> None:
    end = time.monotonic() + 5
    while not condition() and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.005)
    assert condition()


def test_la_seconde_liste_attend_la_premiere(row: FinalCoffeeRow) -> None:
    assert row.final_combo.isHidden()
    assert row.open_button.isHidden()
    row.kind_combo.activated.emit(1) # café simple
    assert not row.final_combo.isHidden()
    assert [row.final_combo.itemText(i) for i in range(row.final_combo.count())] == ['Lequel ?', 'Café du Parc', 'Restaurant Nova']
    assert row.current is None


def test_un_seul_blend_est_choisi_sans_question(row: FinalCoffeeRow) -> None:
    changes: list[int] = []
    row.changed.connect(lambda: changes.append(1))
    row.kind_combo.activated.emit(2)
    assert row.current == AURORE
    assert changes == [1]
    _wait(lambda: not row.pending)
    assert row.curve_path == '/ref/COLAUR1912D.alog'
    assert row.status.text() == 'Courbe COLAUR1912D, validée par Thomas'
    assert row.open_button.isHidden() # validée : rien d'autre à choisir


def test_pas_validee_elle_n_est_ni_chargee_ni_proposee(row: FinalCoffeeRow) -> None:
    row.set_finals([PA, RN, DRAFT], None, DRAFT)
    assert not row.pending
    assert row.curve_path is None
    assert row.status.text() == 'Pas encore de courbe validée par Thomas'
    assert row.status.toolTip() == ''
    assert not row.open_button.isHidden()


def test_thomas_valide_pendant_que_la_fenetre_est_ouverte(row: FinalCoffeeRow) -> None:
    row.set_finals([PA, RN, DRAFT], None, DRAFT)
    grey = row.status.styleSheet()
    # le stock rafraîchi apporte la nouvelle courbe, au nom de fichier très long
    label = '20001 30-11-2026 15h42 ALTURA WASHED 2026 - Futs de Cafe Bio'
    new: fc.FinalCoffee = {**AURORE, 'curve': {'id': '0b6e8a52-1d5a-4c55-9b7e-0a4c2f1d3e99', 'label': label, 'validated': True}}
    row.set_finals([PA, RN, new], None, new)
    _wait(lambda: not row.pending)
    assert row.curve_path == f'/ref/{label}.alog'
    assert row.status.text() == 'Courbe 20001 30-11-2026 15h42 AL…, validée par Thomas'
    assert row.status.toolTip() == label
    assert row.status.styleSheet() != grey


def test_sans_courbe_on_le_dit_et_on_oublie_la_precedente(row: FinalCoffeeRow) -> None:
    row.kind_combo.activated.emit(1)
    row.final_combo.activated.emit(1)
    _wait(lambda: row.curve_path is not None)
    row.final_combo.activated.emit(2)
    assert row.current == RN
    assert row.curve_path is None
    assert row.status.text() == 'Pas encore de courbe validée par Thomas'
    assert not row.open_button.isHidden()


def test_la_reponse_d_un_choix_precedent_est_ignoree(row: FinalCoffeeRow) -> None:
    row.set_finals(FINALS, None, AURORE)
    row._on_fetched(PA['curve']['id'], '/ref/COLPA2010D.alog')
    assert row.curve_path != '/ref/COLPA2010D.alog'


def test_echec_du_telechargement(row: FinalCoffeeRow, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(row_module.fc, 'fetch_reference', lambda _curve: None)
    row.set_finals(FINALS, None, AURORE)
    _wait(lambda: not row.pending)
    assert row.status.text() == 'Courbe COLAUR1912D indisponible'
    assert not row.open_button.isHidden()


def test_la_courbe_de_l_ordinateur_survit_a_l_arrivee_du_stock(row: FinalCoffeeRow) -> None:
    row.set_finals(FINALS, None, RN)
    row.set_own_file('Ma courbe')
    row.set_finals(FINALS, None, RN)
    assert row.status.text() == 'Courbe Ma courbe'
    row.set_finals(FINALS, None, None)
    assert row.status.text() == ''


def test_rechoisir_le_cafe_oublie_la_courbe_de_l_ordinateur(row: FinalCoffeeRow) -> None:
    row.kind_combo.activated.emit(1)
    row.final_combo.activated.emit(2)
    row.set_own_file('Ma courbe')
    row.final_combo.activated.emit(2)
    assert row.status.text() == 'Pas encore de courbe validée par Thomas'


def test_en_anglais(row: FinalCoffeeRow) -> None:
    set_locale('en')
    try:
        row.set_finals(FINALS, None, RN)
        assert row.kind_combo.currentText() == 'Single coffee'
        assert row.status.text() == 'No curve approved by Thomas yet'
    finally:
        set_locale('fr')
