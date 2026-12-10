#
# outbox_panel.py
#
# Interface de la file d'envoi : étiquette d'état du header, panneau détaillé,
# et boîte de choix de la société.
#
# Raison d'être : jusqu'ici, un échec d'envoi était TOTALEMENT silencieux. Le
# torréfacteur n'avait aucun moyen de savoir qu'une cuisson n'était pas remontée
# — il le découvrait en consultant le web des jours plus tard. L'état de la file
# doit donc être lisible d'un coup d'œil depuis le poste, sans ouvrir de menu.

import logging
from artisanlib.myspresso_i18n import is_french, t
import time
from typing import TYPE_CHECKING, Any, Final

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from plus.outbox import STATE_FAILED, STATE_PENDING, STATE_SENT, STATE_VERIFIED

if TYPE_CHECKING:
    from artisanlib.main import ApplicationWindow

_log: Final[logging.Logger] = logging.getLogger(__name__)

_STATE_LABELS_FR: Final[dict[str, str]] = {
    STATE_PENDING: 'en attente',
    STATE_SENT: 'envoyé, non confirmé',
    STATE_VERIFIED: 'confirmé',
    STATE_FAILED: 'échec',
}
_STATE_LABELS_EN: Final[dict[str, str]] = {
    STATE_PENDING: 'pending',
    STATE_SENT: 'sent, not confirmed',
    STATE_VERIFIED: 'confirmed',
    STATE_FAILED: 'failed',
}


def _state_label(state: str) -> str:
    return (_STATE_LABELS_FR if is_french() else _STATE_LABELS_EN).get(state, state)


def _format_roast_date(epoch: float | None) -> str:
    """Date et heure de la torréfaction, format court français."""
    if not epoch:
        return '—'
    try:
        return time.strftime('%d/%m/%Y %H:%M', time.localtime(epoch))
    except (ValueError, OSError, OverflowError):
        return '—'


def error_report(item: Any) -> str:
    """Rapport d'erreur copiable, destiné à être collé tel quel dans un message.

    On y met tout ce qu'il faut pour diagnostiquer sans accès au poste :
    identifiant, lot, grain, société, état, code HTTP et message complet.
    """
    if not is_french():
        lines = [
            f'Roast: {item.batch_label or "—"} — {item.bean_label or "unknown bean"}',
            f'Date: {_format_roast_date(item.roast_at)}',
            f'Company: {item.entity_slug or "—"}',
            f'ID: {item.uuid}',
            f'Status: {_state_label(item.state)} ({item.attempts} attempt(s))',
        ]
        if item.last_http_status:
            lines.append(f'HTTP code: {item.last_http_status}')
        lines.append(f'Error: {item.last_error or "none"}')
        return '\n'.join(lines)
    lines = [
        f'Torréfaction : {item.batch_label or "—"} — {item.bean_label or "grain inconnu"}',
        f'Date : {_format_roast_date(item.roast_at)}',
        f'Société : {item.entity_slug or "—"}',
        f'Identifiant : {item.uuid}',
        f'État : {_state_label(item.state)} '
        f'({item.attempts} tentative(s))',
    ]
    if item.last_http_status:
        lines.append(f'Code HTTP : {item.last_http_status}')
    lines.append(f'Erreur : {item.last_error or "aucune"}')
    return '\n'.join(lines)


def badge_text(counts: dict[str, int], to_review: int) -> str:
    """Étiquette compacte de l'état de la file.

    Les échecs passent en premier : c'est ce qui demande une action. « à
    vérifier » compte les torréfactions livrées dont le grain a été créé
    automatiquement côté serveur.
    """
    parts: list[str] = []
    failed = counts.get(STATE_FAILED, 0)
    waiting = counts.get(STATE_PENDING, 0) + counts.get(STATE_SENT, 0)
    if not is_french():
        if failed:
            parts.append(f'{failed} failed')
        if waiting:
            parts.append(f'{waiting} pending')
        if to_review:
            parts.append(f'{to_review} to check')
        return ', '.join(parts) if parts else '✓ up to date'
    if failed:
        parts.append(f'{failed} échec' + ('s' if failed > 1 else ''))
    if waiting:
        parts.append(f'{waiting} en attente')
    if to_review:
        parts.append(f'{to_review} à vérifier')
    return ', '.join(parts) if parts else '✓ à jour'


def ask_entity_dialog(aw: 'ApplicationWindow') -> tuple[str, str] | None:
    """Demande la société de rattachement. Renvoie (slug, libellé) ou None.

    N'apparaît que si ni le magasin ni les Propriétés ne donnent la société :
    mieux vaut une question que laisser le serveur deviner (il attribue alors la
    torréfaction au magasin fourre-tout, sans décrément de stock).
    """
    try:
        import plus.stock
        stores = plus.stock.getStores()
        entities = plus.stock.getEntities(stores)
    except Exception as e:  # pylint: disable=broad-except
        _log.exception(e)
        entities = []

    if not entities:
        QMessageBox.warning(
            aw, 'ZABAWA.plus',
            t("Aucune société connue : ouvrez Propriétés de torréfaction pour "
              "choisir un magasin, puis relancez l'envoi.",
              'No company known: open Roast Properties to choose a store, '
              'then send again.'))
        return None

    dlg = QDialog(aw)
    dlg.setWindowTitle(t('Société de la torréfaction', 'Roast company'))
    layout = QVBoxLayout(dlg)
    layout.addWidget(QLabel(t('À quelle société rattacher cette torréfaction ?',
                            'Which company does this roast belong to?')))

    chosen: dict[str, tuple[str, str]] = {}

    def _pick(slug: str, label: str) -> None:
        chosen['value'] = (slug, label)
        dlg.accept()

    import plus.stock as _stock
    for entity in entities:
        label = _stock.getEntityLabel(entity)
        slug = _stock.getEntityId(entity)
        btn = QPushButton(label)
        btn.setMinimumHeight(34)
        btn.clicked.connect(lambda _checked=False, s=slug, l=label: _pick(s, l))
        layout.addWidget(btn)

    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
    buttons.rejected.connect(dlg.reject)
    layout.addWidget(buttons)

    dlg.exec()
    return chosen.get('value')


class OutboxDialog(QDialog):
    """Détail de la file : une ligne par torréfaction, avec relance manuelle."""

    COLUMNS: Final[tuple[str, ...]] = (
        'Lot', 'Torréfaction', 'Grain', 'Société', 'État', 'Tentatives', 'Dernière erreur')
    COLUMNS_EN: Final[tuple[str, ...]] = (
        'Batch', 'Roast', 'Bean', 'Company', 'Status', 'Attempts', 'Last error')

    def __init__(self, aw: 'ApplicationWindow', worker: Any) -> None:
        super().__init__(aw)
        self._aw = aw
        self._worker = worker
        # Vue courante : les torréfactions encore en chemin, ou celles déjà
        # confirmées. Les mélanger noyait les rares lignes qui demandent une
        # action sous la masse de celles qui n'en demandent aucune.
        self._show_past = False
        self.setWindowTitle(t("File d'envoi ZABAWA.plus", 'ZABAWA.plus upload queue'))
        self.resize(880, 400)

        layout = QVBoxLayout(self)

        tabs = QHBoxLayout()
        self._tab_current = QPushButton(t('En cours', 'In progress'))
        self._tab_current.setCheckable(True)
        self._tab_current.setChecked(True)
        self._tab_current.clicked.connect(lambda: self._set_view(False))
        self._tab_past = QPushButton(t('Torréfactions passées', 'Past roasts'))
        self._tab_past.setCheckable(True)
        self._tab_past.setToolTip(t('Torréfactions confirmées, conservées 24 h.', 'Confirmed roasts, kept for 24 h.'))
        self._tab_past.clicked.connect(lambda: self._set_view(True))
        tabs.addWidget(self._tab_current)
        tabs.addWidget(self._tab_past)
        tabs.addStretch()
        self._summary = QLabel()
        tabs.addWidget(self._summary)
        layout.addLayout(tabs)
        self._table = QTableWidget(0, len(self.COLUMNS), self)
        self._table.setHorizontalHeaderLabels(list(self.COLUMNS if is_french() else self.COLUMNS_EN))
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self._table.horizontalHeader()
        if header is not None:
            # La colonne d'erreur prend la place restante : c'est elle qu'on
            # vient lire quand quelque chose bloque.
            header.setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self._table)

        actions = QHBoxLayout()
        retry_btn = QPushButton(t('Réessayer la sélection', 'Retry selection'))
        retry_btn.clicked.connect(self._retry_selected)
        retry_all_btn = QPushButton(t('Tout réessayer', 'Retry all'))
        retry_all_btn.clicked.connect(self._retry_all)
        copy_btn = QPushButton(t("Copier l'erreur", 'Copy error'))
        copy_btn.setToolTip(t('Copie le détail complet de la ligne sélectionnée '
                              '(lot, grain, société, code HTTP, message).',
                              'Copies the full details of the selected row '
                              '(batch, bean, company, HTTP code, message).'))
        copy_btn.clicked.connect(self._copy_error)
        ack_btn = QPushButton(t('Marquer comme vérifié', 'Mark as checked'))
        ack_btn.setToolTip(t('Retire le rappel « grain créé automatiquement » '
                             'une fois la fiche complétée côté web.',
                             'Clears the "bean created automatically" reminder '
                             'once the bean is completed on the web.'))
        ack_btn.clicked.connect(self._acknowledge_selected)
        # La poubelle ne s'active que sur des torréfactions confirmées : un
        # bouton actif qui refuse ensuite d'agir est plus déroutant qu'un bouton
        # grisé, et l'opérateur voit tout de suite ce qui est effaçable.
        self._delete_btn = QPushButton('🗑')
        self._delete_btn.setToolTip(t('Retire de la liste les torréfactions confirmées.\n'
                                      'Disponible uniquement pour celles dont '
                                      "l'arrivée est confirmée.",
                                      'Removes confirmed roasts from the list.\n'
                                      'Only available for roasts whose arrival is confirmed.'))
        self._delete_btn.setFixedWidth(40)
        self._delete_btn.setEnabled(False)
        self._delete_btn.clicked.connect(self._delete_verified)
        delete_btn = self._delete_btn
        actions.addWidget(retry_btn)
        actions.addWidget(retry_all_btn)
        actions.addWidget(copy_btn)
        actions.addWidget(ack_btn)
        actions.addWidget(delete_btn)
        actions.addStretch()
        close_btn = QPushButton(t('Fermer', 'Close'))
        close_btn.clicked.connect(self.accept)
        actions.addWidget(close_btn)
        layout.addLayout(actions)

        self._table.itemSelectionChanged.connect(self._update_delete_state)
        self.refresh()
        try:
            worker.changed.connect(self.refresh)
        except Exception:  # pylint: disable=broad-except
            pass

    def _set_view(self, past: bool) -> None:
        self._show_past = past
        self._tab_current.setChecked(not past)
        self._tab_past.setChecked(past)
        self.refresh()

    def _visible_items(self) -> list[Any]:
        items = self._worker.store.all_items()
        if self._show_past:
            return [i for i in items if i.state == STATE_VERIFIED]
        return [i for i in items if i.state != STATE_VERIFIED]

    def _update_delete_state(self) -> None:
        """La poubelle n'est active que si du confirmé est visé."""
        store_items = {i.uuid: i for i in self._worker.store.all_items()}
        selected = self._selected_uuids()
        if selected:
            targets = [store_items[u] for u in selected if u in store_items]
        else:
            targets = self._visible_items()
        self._delete_btn.setEnabled(any(i.state == STATE_VERIFIED for i in targets))

    def refresh(self) -> None:
        items = self._visible_items()
        total = self._worker.store.counts()
        pending = sum(n for s, n in total.items() if s != STATE_VERIFIED)
        confirmed = total.get(STATE_VERIFIED, 0)
        self._summary.setText(t(f'{pending} en cours · {confirmed} confirmée(s)',
                                  f'{pending} in progress · {confirmed} confirmed'))
        self._table.setRowCount(len(items))
        for row, item in enumerate(items):
            state = _state_label(item.state)
            if item.state == STATE_VERIFIED and item.bean_created and not item.review_ack:
                state += t(' — grain créé, à vérifier', ' — bean created, to check')
            values = (item.batch_label or '—', _format_roast_date(item.roast_at),
                      item.bean_label or '—', item.entity_slug or '—', state,
                      str(item.attempts), item.last_error or '')
            for col, value in enumerate(values):
                cell = QTableWidgetItem(value)
                cell.setData(Qt.ItemDataRole.UserRole, item.uuid)
                # Message d'erreur complet en infobulle : la colonne le tronque
                # visuellement, or c'est souvent la fin qui porte la cause.
                if col == 6 and value:
                    cell.setToolTip(value)
                self._table.setItem(row, col, cell)
        self._update_delete_state()

    def _selected_uuids(self) -> list[str]:
        uuids: list[str] = []
        for index in self._table.selectionModel().selectedRows() if self._table.selectionModel() else []:
            cell = self._table.item(index.row(), 0)
            if cell is not None:
                uuid = cell.data(Qt.ItemDataRole.UserRole)
                if uuid:
                    uuids.append(str(uuid))
        return uuids

    def _retry_selected(self) -> None:
        store = self._worker.store
        for uuid in self._selected_uuids():
            store.retry(uuid, now=time.time())
        self._worker.wake()
        self.refresh()

    def _retry_all(self) -> None:
        store = self._worker.store
        for item in store.all_items():
            if item.state != STATE_VERIFIED:
                store.retry(item.uuid, now=time.time())
        self._worker.wake()
        self.refresh()

    def _copy_error(self) -> None:
        """Copie le rapport des lignes sélectionnées dans le presse-papier.

        Sans sélection, on prend toutes les lignes en erreur : c'est le geste
        attendu quand on veut simplement transmettre « ce qui ne passe pas ».
        """
        store = self._worker.store
        uuids = self._selected_uuids()
        items = [i for i in store.all_items() if i.uuid in uuids] if uuids else [
            i for i in store.all_items() if i.last_error]
        if not items:
            QMessageBox.information(self, 'ZABAWA.plus', t('Aucune erreur à copier.', 'No error to copy.'))
            return
        text = '\n\n'.join(error_report(i) for i in items)
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(text)
        QMessageBox.information(
            self, 'ZABAWA.plus',
            t(f'{len(items)} erreur(s) copiée(s) — collez-les où vous voulez.',
              f'{len(items)} error(s) copied, paste them wherever you like.'))

    def _delete_verified(self) -> None:
        """Retire de la liste les torréfactions confirmées.

        Le magasin refuse de supprimer autre chose que du confirmé ; on prévient
        ici l'opérateur quand sa sélection contient des lignes non livrées,
        plutôt que de les ignorer en silence.
        """
        store = self._worker.store
        selected = self._selected_uuids()
        items = store.all_items()
        if selected:
            targets = [i for i in items if i.uuid in selected]
            verified = [i.uuid for i in targets if i.state == STATE_VERIFIED]
            blocked = len(targets) - len(verified)
        else:
            # Sans sélection : tout ce qui est confirmé dans la vue affichée.
            verified = [i.uuid for i in self._visible_items() if i.state == STATE_VERIFIED]
            blocked = 0

        if not verified:
            QMessageBox.information(
                self, 'ZABAWA.plus',
                t('Aucune torréfaction confirmée à retirer.\n\n'
                  'Les torréfactions non confirmées restent dans la liste tant que '
                  "leur arrivée n'est pas prouvée — c'est ce qui garantit qu'aucune "
                  'ne se perd.',
                  'No confirmed roast to remove.\n\n'
                  'Unconfirmed roasts stay in the list until their arrival is proven: '
                  'that is how none gets lost.'))
            return

        answer = QMessageBox.question(
            self, 'ZABAWA.plus',
            t(f'Retirer {len(verified)} torréfaction(s) confirmée(s) de la liste ?\n\n'
              'Elles restent enregistrées sur ZABAWA.plus : seule la trace locale '
              'est effacée.',
              f'Remove {len(verified)} confirmed roast(s) from the list?\n\n'
              'They stay saved on ZABAWA.plus: only the local copy is deleted.'))
        if answer != QMessageBox.StandardButton.Yes:
            return

        removed = store.delete_verified(verified)
        if blocked:
            QMessageBox.information(
                self, 'ZABAWA.plus',
                t(f'{removed} retirée(s). {blocked} conservée(s) : leur arrivée '
                  "n'est pas encore confirmée.",
                  f'{removed} removed. {blocked} kept: their arrival is not confirmed yet.'))
        self.refresh()
        try:
            self._aw._refresh_outbox_badge()  # pylint: disable=protected-access
        except Exception:  # pylint: disable=broad-except
            pass

    def _acknowledge_selected(self) -> None:
        store = self._worker.store
        for uuid in self._selected_uuids():
            store.acknowledge_review(uuid)
        self.refresh()
        try:
            self._aw._refresh_outbox_badge()  # pylint: disable=protected-access
        except Exception:  # pylint: disable=broad-except
            pass


def open_outbox_dialog(aw: 'ApplicationWindow') -> None:
    worker = getattr(aw, 'outbox_worker', None)
    if worker is None:
        QMessageBox.information(aw, 'ZABAWA.plus', t("La file d'envoi n'est pas démarrée.",
                                                        'The upload queue is not running.'))
        return
    OutboxDialog(aw, worker).exec()
