# ClassMarket — version 1.3

Simulateur boursier pédagogique Python / Flask / SQLite / Jinja / CSS, monnaie fictive ◈. Personnages et scénarios inventés : ne pas représenter des personnes réelles ou diffuser leurs informations privées. Aucun paiement réel. Prototype local.

## Installation neuve sous Windows (PowerShell)

Décompresser l'archive, ouvrir le dossier contenant `app.py` dans VS Code, puis :

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe -m flask --app app run
```

Navigateur : http://127.0.0.1:5000. Comptes locaux : `demo / demo1234`, `admin / admin1234`. Chaque compte commence avec 1 000 ◈. En cas d'échec de `py`, essayer `python`. Linux/macOS : `python3 -m venv .venv`, puis utiliser `.venv/bin/python` au lieu du chemin Windows.

## Mettre à jour la version 1.1 en conservant la base existante

1. Arrêter Flask. Faire une copie de tout l'ancien dossier et de `classmarket.db` (si des fichiers SQLite `-wal` ou `-shm` existent, sauvegarder après fermeture de toutes les connexions).
2. Décompresser la 1.2 dans un nouveau dossier. Copier uniquement l'ancienne `classmarket.db` dans ce dossier. Si une variable `CLASSMARKET_DB` pointe ailleurs, vérifier qu'elle désigne la copie à migrer, pas l'original.
3. Créer le venv, installer les dépendances, lancer `init-db`. La migration version 13 adapte les coefficients, ajoute les types, supprime les deux noms de test s'ils existent, puis désactive la simulation. Les comptes, autres actions, cours et positions sont conservés (sauf liquidation des actions de test supprimées). L'ancienne base à six actions de démo est convertie comme dans la version 1.1 et complétée par le catalogue initial.
4. Démarrer Flask. Si les anciens cours sont hors des bornes de la version 1.2, ils restent visibles mais les ordres et événements sur ces actions sont bloqués. Dans Admin, cliquer sur « Réinitialiser toute la partie » pour repartir à 100 ◈ par action et 1 000 ◈ par compte. Attention : les positions et historiques sont effacés pour tous. Les identifiants sont conservés. Réactiver ensuite la simulation si souhaité.

Le ZIP de livraison ne contient pas de base ni de données de comptes. Le fichier `classmarket.db` sera créé lors d'une installation neuve. Ne jamais le pousser sur GitHub.

## Nouveautés

- Variations scolaires symétriques (1–5 %), résultats indépendants par action et mécanisme de retour vers un cours de référence de 100 ◈.
- **1.3 : deux systèmes d’événements indépendants, chacun avec son min/max (10 à 86 400 s) : *communs* (une épreuve scolaire pour toutes les actions) et *individuels* (une action au hasard, événement scolaire ou personnel, 50/50).** La migration reprend les anciens délais (commun = ancien min/max ; individuel = 2 × min à 4 × max) et met la simulation en pause.
- Délais configurables de 10 à 86 400 s. Une consultation connectée, dont le polling de la page, déclenche les échéances. Pas de service permanent.
- Achat / vente : 1–10 unités par ordre, ±1 % par unité, calcul linéaire par ordre. Prix d'exécution = nouveau cours, estimation dans le formulaire et validation d'un cours inchangé côté serveur. Les ordres deviennent des événements.
- Cours bornés de 1 à 1 000 ◈. Coefficients manuels de −25 à +25 %.
- Réinitialisation complète et suppression d'action avec liquidation au dernier cours.
- Les événements de transaction ne sont pas tirés aléatoirement.
- Symbole monétaire ◈ et actualisation toutes les cinq secondes.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```

`test_market.py` : 14 tests du moteur (incluant migration, historique, sécurité des ordres et simulation longue). `test_app.py` : 3 tests HTTP, nécessitent Flask. Lors de la livraison, les 14 tests du moteur ont réussi, les 10 templates Jinja ont compilé, la migration d'une copie de la base fournie a réussi sans erreur de clé étrangère. Flask était indisponible dans l'environnement de vérification ; les tests HTTP n'ont pas été exécutés. Vérifier également l'interface dans un navigateur.

## Documentation

Lire `GUIDE_TECHNIQUE.md` : architecture, SQL, fonctionnement, explications de code, reconstruction étape par étape et préparation à l'oral. `PATCH_NOTES_1.2.md` et `PATCH_NOTES_1.3.md` : changements et limites. Le dossier `ressources/` contient les documents de conception d'origine, non actualisés ; le modèle SQL décrit dans le guide correspond au code 1.2.
