# ClassMarket — prototype pédagogique

Simulateur boursier à monnaie et personnages fictifs. Python, Flask, SQLite, HTML/Jinja et CSS. Aucun paiement réel. Ne pas utiliser de vrais noms ou des événements personnels concernant des élèves. Prototype local, non prêt à être exposé sur Internet.

## Installation Windows (PowerShell, depuis le dossier décompressé)

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe -m flask --app app run
```

Si `py` n'est pas reconnu, installer Python ou essayer `python`. Ouvrir http://127.0.0.1:5000 dans le navigateur. Les commandes n'exigent pas l'activation du venv.

Linux/macOS : `python3 -m venv .venv`, puis `.venv/bin/python -m pip install -r requirements.txt`, `.venv/bin/python -m flask --app app init-db`, `.venv/bin/python -m flask --app app run`.

Comptes de démonstration **locaux** : `demo / demo1234`, `admin / admin1234`. L'admin peut créer des actions fictives, publier des événements et ajuster leur coefficient. Tous les comptes ont 1000 CM au départ. Ne pas publier ces identifiants sur Internet. Pour un déploiement : comptes individuels, mots de passe modifiables, clé secrète persistante via CLASSMARKET_SECRET, HTTPS, cookies Secure, limitation des tentatives, contrôle de contenu et serveur WSGI adapté. Le serveur Flask de développement est uniquement destiné aux essais locaux.

## Scénario de validation
1. Connexion demo : acheter 5 actions NOVA à 100 CM. Solde 500 CM.
2. Déconnexion et connexion admin : publier un événement fictif de +20 % sur NOVA.
3. Revenir sur demo : cours 120 CM, portefeuille total 1100 CM, gain latent 100 CM.
4. Vendre les 5 actions : solde 1100 CM, gain réalisé 100 CM.
5. Vérifier qu'un achat excessif ou une vente non détenue est refusé. Vérifier qu'un joueur ne peut pas accéder à /admin.
6. Redémarrer le serveur : les transactions persistent. Pour recommencer de zéro, arrêter le serveur, supprimer classmarket.db puis relancer init-db (efface toutes les données !).

Tests automatiques du moteur : `python -m unittest -v` (aucune dépendance externe). Le moteur a été testé, mais les routes HTTP et le rendu des templates doivent être vérifiés après installation de Flask.

## Organisation
- `app.py` : routes Flask, authentification, contrôles d'accès, formulaires, vues.
- `market.py` : règles métier, transactions SQLite atomiques, cours et portefeuille. Tous les montants sont des centièmes entiers de CM, pas des flottants.
- `schema.sql` : 7 tables et contraintes.
- `templates/` : pages et macros Jinja.
- `static/style.css` : interface sombre responsive.
- `test_market.py` : tests unitaires.
- `classmarket.db` : créé par init-db, jamais versionné.

## Modèle de données
- users 1—N holdings, users 1—N trades
- stocks 1—N holdings, stocks 1—N trades, stocks 1—N events, stocks 1—N prices
- event_types 1—N events
- holdings : PK composée (user_id, stock_id), quantité et coût d'acquisition restant.
- trades : ordre, quantité, cours et gain réalisé.

## Backlog (temps supplémentaire)
- Recherche, filtre et tri du marché, classement facultatif des portefeuilles des joueurs (pas des personnages).
- Inscription avec pseudonyme, mot de passe haché et validation ; administration des types d'événements.
- Graphique avec axes, tooltips et périodes, puis éventuellement Chart.js.
- Événements positifs/négatifs aléatoires sur des personnages fictifs, scénarios pédagogiques ; variation du cours due à l'offre/demande seulement en extension.
- Tests HTTP (Flask test_client), gestion des erreurs, test responsive.

## Prompt IA de continuation
« Tu es un développeur full-stack Python et tu m'accompagnes pour un projet BTS SIO SLAM. Voici mon projet Flask/SQLite/Jinja/CSS ClassMarket. Analyse d'abord les fichiers existants. Ne réécris pas tout. Conserve les règles métier : monnaie fictive, personnages fictifs, prix en centièmes entiers, requêtes paramétrées, transactions atomiques, contrôle d'accès admin, protection CSRF. Pour chaque tâche, donne les fichiers modifiés et le code complet des fonctions concernées, explique les changements et propose un test. Commence par identifier les éventuelles erreurs de démarrage et le rendu des templates. »

## Événements automatiques
Admin → « Événements automatiques ». Après mise à jour, relancer `init-db` (les données sont conservées).

## GitHub et mise en ligne
GitHub conserve le code ; GitHub Pages ne peut pas exécuter Flask. L'application s'héberge par exemple sur PythonAnywhere :

1. Pousser le projet sur GitHub (la base et `.env` sont ignorés par `.gitignore`).
2. Sur PythonAnywhere, console Bash : `git clone URL_DU_DEPOT classmarket`, puis `pip install --user -r classmarket/requirements.txt`.
3. Dans `classmarket/`, définir `CLASSMARKET_PROD=1`, `CLASSMARKET_SECRET`, `CLASSMARKET_ADMIN_PASSWORD`, `CLASSMARKET_DEMO_PASSWORD` avec `export`, puis `flask --app app init-db`.
4. Onglet Web : nouvelle application, « Manual configuration ». Dans le fichier WSGI :

```python
import os, sys
os.environ['CLASSMARKET_PROD'] = '1'
os.environ['CLASSMARKET_SECRET'] = 'longue-valeur-aleatoire'  # ne jamais mettre sur GitHub
sys.path.insert(0, '/home/TON_PSEUDO/classmarket')
from app import app as application
```
5. Recharger l'application (bouton Reload).
