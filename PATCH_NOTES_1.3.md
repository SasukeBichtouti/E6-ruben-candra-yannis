# ClassMarket — Patch notes 1.3

| Demande | Réalisation |
|---|---|
| Différencier le timer entre événement commun et individuel | Deux systèmes indépendants, chacun avec son propre délai minimum et maximum (10 à 86 400 s) et sa propre échéance (`next_common`, `next_individual`) |
| Événements communs | Une épreuve scolaire appliquée à toutes les actions ; résultat et intensité tirés séparément pour chaque action |
| Événements individuels | Une seule action tirée au hasard ; événement scolaire ou personnel (50 % / 50 %, constante `INDIVIDUAL_SCHOOL_SHARE`) |
| Réglages admin | Deux groupes de champs dans « Événements automatiques » : communs et individuels, avec validation Python (10 ≤ min ≤ max ≤ 86 400) et HTML |
| Migration 1.2 → 1.3 | Version 13 : ajout des colonnes `common_min_s`, `common_max_s`, `indiv_min_s`, `indiv_max_s` à la table `sim` ; le commun reprend l'ancien min/max, l'individuel reprend 2 × min à 4 × max (plafonné à 86 400 s) |

## Changements techniques

- `schema.sql` : quatre nouvelles colonnes dans `sim` ; les anciens `min_s` et `max_s` sont conservés pour compatibilité.
- `market.py` : `VERSION = 13` et migration par `ALTER TABLE` si les colonnes sont absentes.
- `simulator.py` : `tick` parcourt les systèmes `common` et `individual` ; `configure(db, enabled, common_min, common_max, indiv_min, indiv_max)` valide les deux intervalles.
- `app.py` et `templates/admin.html` : formulaire à quatre champs de délai.
- `test_market.py` : trois nouveaux tests (calendriers séparés, validation des délais, migration depuis une table `sim` 1.2). Au total 19 tests, tous réussis.

## Choix et limites

- Avant la 1.3, un seul réglage min/max pilotait le scolaire, et le personnel en dérivait (2 × min à 4 × max). Les deux délais sont maintenant libres et indépendants.
- Avant la 1.3, une épreuve scolaire ciblait toutes les actions dans 30 % des cas, une seule sinon. Désormais, le commun cible toujours toutes les actions, et l'individuel toujours une seule.
- La part de 50 % d'événements scolaires dans l'individuel est un choix de conception, modifiable dans `simulator.py`.
- La migration met la simulation en pause et efface les échéances : réactiver l'automatisation dans Admin après la mise à jour.
- Comme en 1.2, les échéances ne se déclenchent que lors d'une consultation connectée (pas de service permanent) ; chaque système déclenche au plus une échéance par appel, sans rattrapage des cycles manqués.
- Le bouton « Simuler l'épreuve » de l'admin (épreuve commune manuelle) est inchangé et ne modifie pas les échéances automatiques.
- L'interface n'a pas été testée dans un navigateur ; seul un rendu statique de la page Admin a été généré.
