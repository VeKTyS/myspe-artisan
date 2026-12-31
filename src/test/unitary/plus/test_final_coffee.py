"""« Café final » : la liste proposée, le code dans le titre, la courbe de référence."""

import ast
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import plus
from plus import final_coffee as fc

CURVE: fc.FinalCurve = {'id': '0b6e8a52-1d5a-4c55-9b7e-0a4c2f1d3e10', 'label': 'COLAUR1912D'}

AURORE: fc.FinalCoffee = {'id': 'f:aurore', 'label': 'Aurore', 'kind': 'blend', 'code': 'AUR', 'curve': CURVE}
PA: fc.FinalCoffee = {'id': 'f:pa', 'label': 'Café du Parc', 'kind': 'simple', 'code': 'PA'}
RN: fc.FinalCoffee = {'id': 'f:rn', 'label': 'Restaurant Nova', 'kind': 'simple', 'code': 'RN'}
PAPILLON: fc.FinalCoffee = {'id': 'f:papillon', 'label': 'Papillon', 'kind': 'simple', 'entity': 'myspresso'}
HUILA: fc.FinalCoffee = {'id': 'f:huila', 'label': 'Colombie Huila', 'kind': 'simple', 'entity': 'esperanza'}
FINALS = [PA, RN, PAPILLON, HUILA, AURORE]
CODES = {'PA', 'RN', 'AUR'}


@pytest.fixture(autouse=True)
def _dossier_temporaire(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fc, 'references_directory', lambda: str(tmp_path / 'references'))
    # d'autres tests remplacent artisanlib.util par une imitation pour toute la session
    monkeypatch.setattr(fc, 'encodeLocalStrict', lambda s: s)


def _reference(**extra: Any) -> dict[str, Any]:
    ref: dict[str, Any] = {
        'fichier': 'COLAUR1912D.alog', 'titre': 'Colombie Huila AUR', 'numero_broche': '412', 'kg': 60,
        'courbe': [{'t': t, 'bt': 100 + t / 10, 'et': 200} for t in range(0, 701, 10)],
        'reperes': {'dry': 304, 'fc': 505, 'drop': 696, 'tDrop': 212.4},
    }
    return ref | extra


class TestListe:
    def test_simple_propose_les_clients_et_le_cafe_tel_quel_de_la_societe(self) -> None:
        assert fc.options(FINALS, 'simple', 'myspresso') == [PA, RN, PAPILLON]
        assert fc.options(FINALS, 'simple', 'esperanza') == [PA, RN, HUILA]

    def test_societe_inconnue_ou_sans_cafe_tel_quel_on_montre_tout(self) -> None:
        assert fc.options(FINALS, 'simple', None) == [PA, RN, PAPILLON, HUILA]
        assert fc.options(FINALS, 'simple', 'autre') == [PA, RN, PAPILLON, HUILA]

    def test_blend(self) -> None:
        assert fc.options(FINALS, 'blend', 'myspresso') == [AURORE]

    def test_noms_affiches(self) -> None:
        assert [fc.label(f) for f in (PA, PAPILLON, AURORE)] == ['Café du Parc', 'Simple (Papillon)', 'Aurore']

    def test_codes_connus_malgre_un_ancien_cache_sans_finals(self) -> None:
        assert fc.known_codes([{'hr_id': 'C1'}, {'finals': None}, {'finals': FINALS}]) == CODES


class TestTitre:
    @pytest.mark.parametrize('title', ['Colombie 00012 AUR', 'Colombie 00012 aur', 'Colombie 00012  AUR '])
    def test_code_reconnu(self, title: str) -> None:
        assert fc.split_title(title, CODES) == ('Colombie 00012', 'AUR')

    def test_code_ecrit_en_deux_morceaux(self) -> None:
        assert fc.split_title('Colombie R N', CODES) == ('Colombie', 'RN')

    @pytest.mark.parametrize('title', ['Colombie Huila', 'Prestige', 'AUR', 'Colombie AUR 2'])
    def test_pas_de_faux_positif(self, title: str) -> None:
        assert fc.split_title(title, CODES) == (title, None)

    def test_le_code_est_remplace_jamais_empile(self) -> None:
        assert fc.title_for('Colombie', AURORE, CODES) == 'Colombie AUR'
        assert fc.title_for('Colombie AUR', PA, CODES) == 'Colombie PA'
        assert fc.title_for('Colombie AUR', AURORE, CODES) == 'Colombie AUR'
        assert fc.title_for('Colombie pa', PAPILLON, CODES) == 'Colombie'
        assert fc.title_for('Colombie pa', None, CODES) == 'Colombie'


class TestPreselection:
    def test_le_titre_fait_foi(self) -> None:
        assert fc.resolve(FINALS, None, 'Colombie aur', CODES) == AURORE
        assert fc.resolve(FINALS, 'f:pa', 'Colombie AUR', CODES) == AURORE

    def test_sans_code_seul_un_cafe_tel_quel_enregistre_est_repris(self) -> None:
        assert fc.resolve(FINALS, 'f:papillon', 'Colombie', CODES) == PAPILLON
        assert fc.resolve(FINALS, 'f:aurore', 'Colombie', CODES) is None
        assert fc.resolve(FINALS, None, 'Colombie', CODES) is None

    def test_code_que_ce_cafe_n_a_pas(self) -> None:
        assert fc.resolve([PA], 'f:pa', 'Colombie AUR', CODES) is None


class TestProfil:
    def test_les_reperes_tombent_a_l_instant_exact(self) -> None:
        p = fc.profile_from_reference(_reference())
        at = [p['timex'][p['timeindex'][i]] for i in (0, 1, 2, 6)]
        assert at == [0, 304, 505, 696]
        assert p['temp2'][p['timeindex'][1]] == pytest.approx(130.4)
        assert p['temp2'][p['timeindex'][6]] == 212.4

    def test_temps_croissants_et_listes_alignees(self) -> None:
        p = fc.profile_from_reference(_reference())
        assert p['timex'] == sorted(set(p['timex']))
        assert len(p['timex']) == len(p['temp1']) == len(p['temp2'])

    def test_repere_absent_et_mesure_manquante(self) -> None:
        points = [{'t': t, 'bt': 100, 'et': None} for t in range(0, 200, 10)]
        p = fc.profile_from_reference(_reference(courbe=points, reperes={'drop': 190}))
        assert p['timeindex'][1] == p['timeindex'][2] == 0
        assert set(p['temp1']) == {-1.0}

    def test_courbe_vide_refusee(self) -> None:
        with pytest.raises(ValueError, match='vide'):
            fc.profile_from_reference(_reference(courbe=[]))


class TestFichier:
    def test_garde_le_nom_d_origine_et_se_relit(self) -> None:
        # ZABAWA.plus reconnaît la courbe suivie au nom du fichier de fond
        path = Path(fc.store_reference(CURVE, _reference()))
        assert path.name == 'COLAUR1912D.alog'
        assert ast.literal_eval(path.read_text(encoding='utf-8'))['timeindex'][6] > 0
        assert fc.is_reference_path(str(path))
        assert fc.cached_reference(CURVE) == str(path)

    def test_le_fichier_d_origine_passe_avant_la_courbe_simplifiee(self) -> None:
        original = "{'timex': [1.0, 2.0], 'title': 'original'}"
        path = Path(fc.store_reference(CURVE, _reference(alog=original)))
        assert path.read_text(encoding='utf-8') == original

    def test_un_nom_du_serveur_ne_sort_pas_du_dossier(self) -> None:
        path = fc.reference_file(CURVE, '..\\..\\../evil')
        assert fc.is_reference_path(str(path))
        assert path.suffix == '.alog'
        with pytest.raises(ValueError, match='invalide'):
            fc.reference_file({'id': '../x', 'label': 'x'})

    def test_un_fichier_du_torrefacteur_n_est_pas_a_nous(self, tmp_path: Path) -> None:
        assert not fc.is_reference_path(str(tmp_path / 'COLAUR1912D.alog'))
        assert not fc.is_reference_path(None)
        assert not fc.is_reference_path('')


def _connexion(monkeypatch: pytest.MonkeyPatch, get: Any) -> None:
    monkeypatch.setattr(plus, 'connection', SimpleNamespace(getData=get), raising=False)


class TestCourbeRemplacee:
    def test_reconnait_la_courbe_affichee(self) -> None:
        path = fc.store_reference(CURVE, _reference())
        assert fc.is_curve_path(path, CURVE)
        assert not fc.is_curve_path(path, {'id': '0b6e8a52-1d5a-4c55-9b7e-0a4c2f1d3e99', 'label': 'COLAUR1912D'})
        assert not fc.is_curve_path(path, None)
        assert not fc.is_curve_path('', CURVE)


class TestTelechargement:
    def test_recu(self, monkeypatch: pytest.MonkeyPatch) -> None:
        urls: list[str] = []

        def get(url: str) -> Any:
            urls.append(url)
            return SimpleNamespace(status_code=200, json=lambda: {'success': True, 'result': _reference()})
        _connexion(monkeypatch, get)
        path = fc.fetch_reference(CURVE)
        assert path is not None
        assert Path(path).is_file()
        assert urls[0].endswith(f"/areference/{CURVE['id']}")

    def test_hors_ligne_on_reprend_la_derniere_copie_meme_renommee(self, monkeypatch: pytest.MonkeyPatch) -> None:
        # le libellé affiché peut différer du nom du fichier
        stored = fc.store_reference(CURVE, _reference(fichier='Col AUR 19-12.alog'))

        def get(_url: str) -> Any:
            raise OSError('réseau coupé')
        _connexion(monkeypatch, get)
        assert fc.fetch_reference(CURVE) == stored

    def test_hors_ligne_sans_copie(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _connexion(monkeypatch, lambda _url: None)
        assert fc.fetch_reference(CURVE) is None


def test_seule_une_courbe_validee_compte() -> None:
    curve: fc.FinalCurve = {'id': '0b6e8a52-1d5a-4c55-9b7e-0a4c2f1d3e10', 'label': 'COLAUR1912D'}
    final: fc.FinalCoffee = {'id': 'f:aurore', 'label': 'Aurore', 'kind': 'blend'}
    assert fc.validated_curve(None) is None
    assert fc.validated_curve(final) is None
    assert fc.validated_curve({**final, 'curve': curve}) is None # vieux serveur, qui ne dit rien
    assert fc.validated_curve({**final, 'curve': {**curve, 'validated': False}}) is None
    ok: fc.FinalCurve = {**curve, 'validated': True}
    assert fc.validated_curve({**final, 'curve': ok}) == ok


class TestBrocheTerminee:
    """Une broche terminée garde la courbe qu'elle a suivie, sauf quand on prépare la suivante."""

    def test_sans_vidage_rien_n_est_garde(self) -> None:
        assert not fc.keeps_followed_curve(drop_done=False, recording=True, chosen=False)
        assert not fc.keeps_followed_curve(drop_done=False, recording=False, chosen=True)

    def test_tant_que_l_enregistrement_tourne_elle_garde_sa_courbe(self) -> None:
        # refroidissement : ce qu'on change dans Propriétés corrige encore cette broche
        assert fc.keeps_followed_curve(drop_done=True, recording=True, chosen=True)

    def test_enregistrement_arrete_un_choix_prepare_la_broche_suivante(self) -> None:
        assert not fc.keeps_followed_curve(drop_done=True, recording=False, chosen=True)

    def test_enregistrement_arrete_sans_choix_on_ne_touche_a_rien(self) -> None:
        assert fc.keeps_followed_curve(drop_done=True, recording=False, chosen=False)
