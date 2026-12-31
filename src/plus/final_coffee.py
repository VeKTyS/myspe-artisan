#
# final_coffee.py
#
# « Café final » : à quoi sert le café vert qu'on torréfie (Café du Parc,
# Restaurant Nova, le café tel quel, ou un blend comme le Aurore), et la courbe de
# référence qui va avec.
#
# Le torréfacteur l'écrivait à la main à la fin du titre (« AUR », « pa »,
# « R N »). ZABAWA.plus envoie maintenant, avec chaque café vert, la liste de
# ses cafés finaux (Coffee.finals dans /v1/acoffees).
#
# Pas de Qt ici : les règles (quelle liste, quel titre, quel fichier) se testent
# sans fenêtre. L'écran est dans artisanlib/final_coffee_row.py.

import ast
import logging
import os
import re
from pathlib import Path
from typing import Any, Final, Literal, NotRequired, TypedDict

from artisanlib.util import encodeLocalStrict, getDirectory
from plus import config

_log: Final[logging.Logger] = logging.getLogger(__name__)

FinalKind = Literal['simple', 'blend']


class FinalCurve(TypedDict):
    id: str      # courbes_references_torrefacteur.id
    label: str   # 'COLAUR1912D'
    validated: NotRequired[bool]  # validée par Thomas dans ZABAWA.plus


class FinalCoffee(TypedDict):
    id: str
    label: str
    kind: FinalKind
    code: NotRequired[str]          # ajouté à la fin du titre ; absent : café tel quel
    entity: NotRequired[str]        # société de l'article (slug)
    curve: NotRequired[FinalCurve]  # absent : pas de courbe de référence


_UUID: Final = re.compile(r'[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}', re.IGNORECASE)


#### Listes

def options(finals: list[FinalCoffee], kind: FinalKind, entity: str | None) -> list[FinalCoffee]:
    """Les choix d'un type, pour la société du café vert.

    Seul le café tel quel dépend de la société : le même Huila est « Colombie
    Huila » chez Esperanza et « Papillon » chez MySpresso. Les autres restent
    tous proposés, car une société torréfie parfois pour l'autre.
    """
    res = [f for f in finals if f['kind'] == kind]
    if entity is not None and any('code' not in f and f.get('entity') == entity for f in res):
        res = [f for f in res if 'code' in f or f.get('entity') == entity]
    return res


def label(final: FinalCoffee) -> str:
    """« Aurore », « Restaurant Nova », et « Simple (Papillon) » pour le café tel quel."""
    if final['kind'] == 'simple' and 'code' not in final:
        return f"Simple ({final['label']})"
    return final['label']


#### Titre

def known_codes(coffees: list[Any]) -> set[str]:
    return {f['code'] for c in coffees for f in (c.get('finals') or []) if 'code' in f}


def split_title(title: str, codes: set[str]) -> tuple[str, str | None]:
    """('… 00012 AUR') -> ('… 00012', 'AUR'). Accepte les « aur » et « R N » tapés à la main."""
    for code in sorted(codes, key=len, reverse=True):
        m = re.search(r'\s+' + r'\s?'.join(map(re.escape, code)) + r'\s*$', title, re.IGNORECASE)
        if m:
            return title[:m.start()].rstrip(), code
    return title, None


def title_for(title: str, final: FinalCoffee | None, codes: set[str]) -> str:
    """Le titre avec le code du café final, à la place de celui qui y était."""
    base = split_title(title, codes)[0]
    code = None if final is None else final.get('code')
    return base if code is None else f'{base} {code}'.strip()


def resolve(finals: list[FinalCoffee], saved_id: str | None, title: str, codes: set[str]) -> FinalCoffee | None:
    """Le café final à présélectionner : le titre fait foi.

    Un titre « … AUR » (torréfaction récente, ancien fichier) suffit à
    retrouver le Aurore. Sans code, le choix enregistré n'est repris que s'il
    n'en a pas non plus : sinon le titre a été changé depuis.
    """
    code = split_title(title, codes)[1]
    if code is not None:
        return next((f for f in finals if f.get('code') == code), None)
    return next((f for f in finals if f['id'] == saved_id and 'code' not in f), None)


#### Courbe de référence

def references_directory() -> str:
    return getDirectory('references')


def is_reference_path(path: str | None) -> bool:
    """La courbe de fond vient-elle d'ici, ou le torréfacteur l'a-t-il ouverte lui-même ?"""
    if not path:
        return False
    try:
        return Path(path).resolve().is_relative_to(Path(references_directory()).resolve())
    except OSError:
        return False


def validated_curve(final: FinalCoffee | None) -> FinalCurve | None:
    """La courbe à suivre : seulement si Thomas l'a validée. Sinon le torréfacteur ouvre la sienne."""
    curve = None if final is None else final.get('curve')
    return curve if curve is not None and curve.get('validated', False) else None


def keeps_followed_curve(drop_done: bool, recording: bool, chosen: bool) -> bool:
    """Une broche terminée garde en fond la courbe qu'elle a suivie.

    Cette courbe est enregistrée avec la broche et envoyée à ZABAWA.plus : la
    changer ferait croire qu'une autre a été suivie. Sauf quand l'enregistrement
    est arrêté et que le torréfacteur en choisit une lui-même (un autre café
    final, ou sa courbe) : il prépare la broche suivante.
    """
    return drop_done and (recording or not chosen)


def is_curve_path(path: str | None, curve: FinalCurve | None) -> bool:
    """Le fond affiché est-il cette courbe-là, et pas une référence remplacée depuis ?"""
    return bool(path) and curve is not None and Path(str(path)).parent.name == curve['id'].lower()


def profile_from_reference(ref: dict[str, Any]) -> dict[str, Any]:
    """Un profil Artisan à partir de la courbe gardée dans ZABAWA.plus.

    Elle n'a qu'un point toutes les 5 à 10 s. La fin de séchage, le premier
    crack et la sortie tombent entre deux points : on en ajoute un à l'instant
    exact, sinon le développement affiché serait faux de plusieurs secondes.
    """
    points = sorted((dict(p) for p in ref['courbe'] if isinstance(p.get('t'), (int, float))), key=lambda p: p['t'])
    if len(points) < 10:
        raise ValueError('courbe de référence vide')
    marks = ref.get('reperes') or {}
    for name in ('dry', 'fc', 'drop'):
        t = marks.get(name)
        if not isinstance(t, (int, float)) or t <= 0 or any(p['t'] == t for p in points):
            continue
        after = next((i for i, p in enumerate(points) if p['t'] > t), len(points))
        new = {'t': t}
        for k in ('bt', 'et'):
            a = points[after - 1].get(k)
            b = points[after].get(k) if after < len(points) else a
            if a is not None and b is not None:
                t0, t1 = points[after - 1]['t'], points[min(after, len(points) - 1)]['t']
                new[k] = a if t1 == t0 else a + (b - a) * (t - t0) / (t1 - t0)
        if name == 'drop' and isinstance(marks.get('tDrop'), (int, float)):
            new['bt'] = marks['tDrop']
        points.insert(after, new)

    start = points[0]['t']
    timex = [float(p['t'] - start) for p in points]

    def index(t: Any, missing: int) -> int:
        if not isinstance(t, (int, float)) or (missing == 0 and t <= 0):
            return missing
        return min(range(len(points)), key=lambda i: abs(points[i]['t'] - t))

    def temps(k: str) -> list[float]:
        return [-1.0 if p.get(k) is None else float(p[k]) for p in points]

    number = str(ref.get('numero_broche') or '')
    return {
        'mode': 'C',
        'title': encodeLocalStrict(Path(str(ref.get('fichier') or 'reference')).stem),
        'beans': encodeLocalStrict(ref.get('titre') or ''),
        'weight': [float(ref.get('kg') or 0), 0.0, 'Kg'],
        'roastbatchnr': int(number) if number.isdecimal() else 0,
        'roastbatchprefix': '',
        'roastbatchpos': 1,
        'timeindex': [index(0, -1), index(marks.get('dry'), 0), index(marks.get('fc'), 0), 0, 0, 0, index(marks.get('drop'), 0), 0],
        'timex': timex,
        'temp1': temps('et'),
        'temp2': temps('bt'),
        'samplinginterval': round(timex[-1] / (len(timex) - 1), 2),
        'specialevents': [], 'specialeventstype': [], 'specialeventsvalue': [], 'specialeventsStrings': [],
        'flavors': [5.0] * 9,
    }


def reference_file(curve: FinalCurve, filename: str | None = None) -> Path:
    """Un dossier par courbe, et dedans le nom d'origine du fichier.

    ZABAWA.plus reconnaît la courbe suivie pendant une broche au nom du fichier
    de fond : le changer couperait Courbes › Courbes utilisées.
    """
    if not _UUID.fullmatch(curve['id']):
        raise ValueError('identifiant de courbe invalide')
    # le nom vient du serveur : jamais un chemin
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', '_', filename or f"{curve['label']}.alog").strip(' .')
    if not name.lower().endswith('.alog'):
        name += '.alog'
    return Path(references_directory()) / curve['id'].lower() / name


def cached_reference(curve: FinalCurve) -> str | None:
    # on cherche dans le dossier : le nom du fichier n'est pas toujours le libellé affiché
    files = sorted(reference_file(curve).parent.glob('*.alog'), key=lambda f: f.stat().st_mtime)
    return str(files[-1]) if files else None


def store_reference(curve: FinalCurve, ref: dict[str, Any]) -> str:
    original = ref.get('alog')
    content: str
    if original:
        profile = ast.literal_eval(original)
        if not isinstance(profile, dict) or not profile.get('timex'):
            raise ValueError('fichier de référence illisible')
        content = original
    else:
        content = repr(profile_from_reference(ref))
    path = reference_file(curve, ref.get('fichier'))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(content, encoding='utf-8')
    os.replace(tmp, path)  # jamais de fichier à moitié écrit
    return str(path)


def fetch_reference(curve: FinalCurve) -> str | None:
    """Télécharge la courbe et rend le chemin du .alog. Bloquant : hors du fil de l'interface.

    Sans réseau, on garde la dernière copie : l'atelier doit pouvoir torréfier.
    """
    # plus.connection exige l'application ouverte : chargé ici, les règles restent testables seules
    from plus import connection  # pylint: disable=import-outside-toplevel
    try:
        r = connection.getData(f"{config.api_base_url}/areference/{curve['id']}")
        if r is not None and r.status_code == 200:
            return store_reference(curve, r.json()['result'])
        _log.error('courbe de référence %s : réponse %s', curve['id'], None if r is None else r.status_code)
    except Exception as e:  # pylint: disable=broad-except
        _log.exception(e)
    try:
        return cached_reference(curve)
    except ValueError:
        return None
