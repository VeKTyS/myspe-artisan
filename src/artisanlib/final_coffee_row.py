#
# final_coffee_row.py
#
# La ligne « Café final » des Propriétés de la torréfaction : café simple ou
# blend, puis lequel. Une question à la fois : la seconde liste n'apparaît
# qu'après la première. Les règles sont dans plus/final_coffee.py.

import logging
import threading
from typing import Final

from PyQt6.QtCore import pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

import plus.final_coffee as fc
from artisanlib.myspresso_i18n import t
from artisanlib.widgets import MyQComboBox

_log: Final[logging.Logger] = logging.getLogger(__name__)


class FinalCoffeeRow(QWidget):
    changed = pyqtSignal()           # l'utilisateur a choisi un autre café final
    openFile = pyqtSignal()          # il veut ouvrir une courbe de son ordinateur
    _fetched = pyqtSignal(str, str)  # id de la courbe, chemin du fichier ('' : échec)

    def __init__(self, parent:QWidget|None = None, muted:str = '#666666', valid:str = '#2e7d32') -> None:
        super().__init__(parent)
        self.setObjectName('MysFinalCoffeeRow')
        self.setStyleSheet('#MysFinalCoffeeRow { background: transparent; }')
        self._finals:list[fc.FinalCoffee] = []
        self._entity:str|None = None
        self._shown:list[fc.FinalCoffee] = []
        self._kinds:list[fc.FinalKind] = []
        self.current:fc.FinalCoffee|None = None
        self.curve_path:str|None = None # fichier de la courbe de référence, une fois reçu
        self.pending = False            # téléchargement en cours
        self._own_name:str|None = None  # courbe de l'ordinateur prise à la place de celle qui manque

        self.kind_combo = MyQComboBox(self)
        self.final_combo = MyQComboBox(self)
        self.status = QLabel(self)
        self._muted, self._valid = muted, valid
        self.open_button = QPushButton(self)
        self.open_button.setProperty('role', 'secondary')
        self.open_button.setAutoDefault(False) # Entrée valide la fenêtre, pas ce bouton
        self.open_button.setText(t('Ouvrir une courbe…', 'Open a curve…'))
        self.open_button.setToolTip(t('Prendre une courbe enregistrée sur cet ordinateur', 'Use a curve saved on this computer'))

        choice = QHBoxLayout()
        choice.setSpacing(6)
        choice.addWidget(self.kind_combo)
        choice.addWidget(self.final_combo)
        choice.addStretch(1)
        # la courbe en dessous : à côté, le message et le bouton sortent de la fenêtre
        curve = QHBoxLayout()
        curve.setSpacing(6)
        curve.addWidget(self.status)
        curve.addWidget(self.open_button)
        curve.addStretch(1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addLayout(choice)
        layout.addLayout(curve)

        # activated : seulement les gestes de l'utilisateur, pas les remplissages
        self.kind_combo.activated.connect(self._kind_activated)
        self.final_combo.activated.connect(self._final_activated)
        self.open_button.clicked.connect(self.openFile)
        self._fetched.connect(self._on_fetched)
        self._refresh_status()

    def set_finals(self, finals:list[fc.FinalCoffee], entity:str|None, selected:fc.FinalCoffee|None) -> None:
        self._finals = finals
        self._entity = entity
        kinds:tuple[fc.FinalKind, ...] = ('simple', 'blend')
        self._kinds = [k for k in kinds if fc.options(finals, k, entity)]
        self.kind_combo.clear()
        self.kind_combo.addItem(t('Choisir…', 'Choose…'))
        for k in self._kinds:
            self.kind_combo.addItem(t('Café simple', 'Single coffee') if k == 'simple'
                else 'Blend')
        kind = None if selected is None else selected['kind']
        self.kind_combo.setCurrentIndex(0 if kind is None else self._kinds.index(kind) + 1)
        self._fill(kind, selected)
        self._select(selected)

    def _fill(self, kind:'fc.FinalKind|None', selected:fc.FinalCoffee|None) -> None:
        self._shown = [] if kind is None else fc.options(self._finals, kind, self._entity)
        if selected is not None and selected not in self._shown:
            self._shown.append(selected) # le café tel quel de l'autre société, déjà choisi
        self.final_combo.clear()
        self.final_combo.addItem(t('Lequel ?', 'Which one?'))
        self.final_combo.addItems([fc.label(f) for f in self._shown])
        self.final_combo.setCurrentIndex(0 if selected is None else self._shown.index(selected) + 1)
        self.final_combo.setVisible(kind is not None)

    @pyqtSlot(int)
    def _kind_activated(self, n:int) -> None:
        kind = None if n < 1 else self._kinds[n-1]
        if self.current is not None and self.current['kind'] == kind:
            return
        shown = [] if kind is None else fc.options(self._finals, kind, self._entity)
        # un seul choix possible : inutile de poser la question
        selected = shown[0] if len(shown) == 1 else None
        self._fill(kind, selected)
        self._select(selected)
        self.changed.emit()

    @pyqtSlot(int)
    def _final_activated(self, n:int) -> None:
        self._select(None if n < 1 else self._shown[n-1])
        self.changed.emit()

    def _select(self, final:fc.FinalCoffee|None) -> None:
        old = None if self.current is None else self.current.get('curve')
        curve = None if final is None else final.get('curve')
        if final is None or self.current is None or final['id'] != self.current['id']:
            self._own_name = None
        self.current = final
        if curve is None:
            self.curve_path = None
            self.pending = False
        elif old is None or old['id'] != curve['id'] or (self.curve_path is None and not self.pending):
            self.curve_path = None
            self.pending = True
            threading.Thread(target=self._fetch, args=(curve,), daemon=True).start()
        self._refresh_status()

    def _fetch(self, curve:fc.FinalCurve) -> None:
        path = fc.fetch_reference(curve)
        try:
            self._fetched.emit(curve['id'], path or '')
        except RuntimeError:
            pass # fenêtre fermée entre-temps

    @pyqtSlot(str, str)
    def _on_fetched(self, curve_id:str, path:str) -> None:
        curve = None if self.current is None else self.current.get('curve')
        if curve is None or curve['id'] != curve_id:
            return # réponse d'un choix précédent
        self.pending = False
        self.curve_path = path or None
        self._refresh_status()

    @staticmethod
    def _short(name:str) -> str:
        # certains fichiers portent tout le nom du café : la suite est dans l'infobulle
        return name if len(name) <= 26 else f'{name[:25].rstrip()}…'

    def _refresh_status(self) -> None:
        curve = None if self.current is None else self.current.get('curve')
        text = ''
        name = ''
        valid = False
        if self.current is not None:
            if self._own_name is not None:
                name = self._own_name
                text = t('Courbe {0}', 'Curve {0}').format(self._short(name))
            elif curve is None:
                text = t('Pas encore de courbe de référence', 'No reference curve yet')
            else:
                name = curve['label']
                if self.pending:
                    text = t('Courbe {0}, chargement…', 'Curve {0}, loading…')
                elif self.curve_path is None:
                    text = t('Courbe {0} indisponible', 'Curve {0} unavailable')
                elif curve.get('validated', False):
                    valid = True
                    text = t('Courbe {0}, validée par Thomas', 'Curve {0}, approved by Thomas')
                else:
                    text = t('Courbe {0}, pas encore validée par Thomas', 'Curve {0}, not yet approved by Thomas')
                text = text.format(self._short(name))
        self.status.setText(text)
        self.status.setToolTip(name)
        color = self._valid if valid else self._muted
        self.status.setStyleSheet(f'QLabel {{ color: {color}; background: transparent; font-size: 12px; }}')
        self.status.setVisible(bool(text))
        self.open_button.setVisible(self.current is not None and not self.pending and self.curve_path is None)

    def set_own_file(self, name:str) -> None:
        """Une courbe de l'ordinateur remplace celle qui manque."""
        self._own_name = name
        self._refresh_status()
