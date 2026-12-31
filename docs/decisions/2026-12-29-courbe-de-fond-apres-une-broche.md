# Changer la courbe de fond quand une broche terminée est à l'écran

Date : 29/12/2026.

## Contexte

Depuis la 4.5.5, Propriétés met en fond la courbe de référence du café final choisi. Une règle l'interdisait dès qu'une broche terminée (VIDAGE fait) était à l'écran : cette broche garde la courbe qu'elle a suivie, parce que la courbe de fond est enregistrée dans son fichier `.alog` et envoyée avec elle à ZABAWA.plus.

À l'atelier, la broche précédente est encore à l'écran quand le torréfacteur prépare la suivante. Il choisissait un autre café final, ou ouvrait sa propre courbe, la fenêtre affichait le nom de la nouvelle courbe, et rien ne changeait au OK.

## Décision

Avec une broche terminée à l'écran, la courbe choisie se charge si les deux conditions sont réunies :

- l'enregistrement est arrêté ;
- le torréfacteur a choisi lui-même dans cette fenêtre un autre café final, ou ouvert sa courbe.

Dans les autres cas, le fond ne bouge pas : pendant le refroidissement (l'enregistrement tourne encore, ce qu'on change corrige la broche en cours), et quand on valide la fenêtre sans rien choisir.

La règle est dans `keeps_followed_curve()` (`src/plus/final_coffee.py`).

## Alternative écartée

Ne charger la courbe qu'au START suivant, et l'annoncer dans la fenêtre. La broche terminée restait intacte dans tous les cas, mais le torréfacteur ne voyait pas la courbe avant de lancer.

## Conséquences

- Si on rouvre une ancienne broche, qu'on change son café final puis qu'on la réenregistre, elle est rattachée à la nouvelle courbe et non à celle réellement suivie. Risque accepté.
- Pendant le refroidissement, la fenêtre affiche toujours le nom de la courbe choisie sans la charger, et sans le dire.
