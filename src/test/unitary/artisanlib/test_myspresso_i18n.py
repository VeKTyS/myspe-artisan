"""Textes bilingues de Zabawa Roast : français par défaut, anglais sinon."""

from artisanlib.myspresso_i18n import display, is_french, set_locale, t


def test_francais_par_defaut() -> None:
    set_locale(None)
    assert is_french()
    assert t('Fermer', 'Close') == 'Fermer'


def test_toute_autre_langue_passe_en_anglais() -> None:
    try:
        for locale in ('en', 'de', 'pt_BR'):
            set_locale(locale)
            assert t('Fermer', 'Close') == 'Close'
    finally:
        set_locale('fr')


def test_messages_roastguard_traduits_a_l_affichage() -> None:
    message = 'BT stagnante depuis 30 s (décrochage ?)'
    assert display(message) == message
    try:
        set_locale('en')
        assert display(message) == 'BT flat for 30 s (stall?)'
        assert display('ET au-dessus du plafond (260°)') == 'ET above the ceiling (260°)'
        assert display('message inconnu') == 'message inconnu'
    finally:
        set_locale('fr')
