# ClassMarket 1.2 — comprendre les fichiers commentés

Cette édition est pédagogique : les cinq fichiers Python ont été réindentés et commentés en français, le schéma SQL et `.gitignore` sont commentés, et les dix templates HTML/Jinja ont été réindentés sans commentaires HTML. Les règles du jeu, les noms de variables, les routes, les requêtes, les champs des formulaires et les classes CSS sont conservés. Les ressources `static/`, `ressources/`, `requirements.txt`, `index.html` et la documentation précédente proviennent de l'archive ClassMarket 1.2 et sont inchangées. Aucune base de données existante n'est incluse ni modifiée.

## 1. Comment les fichiers communiquent

```text
Navigateur (HTML, CSS, JS)
         | GET / POST HTTP
         v
app.py (Flask : routes, sessions, sécurité, réponses)
         | appels Python
         +--> market.py (règles du marché, SQL, transactions)
         +--> simulator.py (échéances et tirages)
                       | appelle market.py
         v
classmarket.db (SQLite, structure définie par schema.sql)
         |
         v
app.py -> render_template(...) -> Jinja -> HTML -> navigateur
```

- `app.py` est le contrôleur : il reçoit la requête HTTP, identifie le joueur, valide les permissions, appelle la logique métier puis affiche ou redirige.
- `market.py` est le cœur métier : catalogue, migration, achats, ventes, événements, calcul des gains, reset, suppression et portefeuille. Les montants sont en centièmes entiers.
- `simulator.py` gère les scénarios automatiques. Une consultation GET connectée appelle `tick()` ; ce n'est pas une tâche qui tourne en permanence en arrière-plan.
- `schema.sql` crée les neuf tables, leurs contraintes, les index et la ligne de configuration du simulateur.
- `templates/` contient les modèles Jinja, qui génèrent le HTML envoyé au navigateur. Les requêtes SQL ne sont pas exécutées directement dans les templates ; les données et les fonctions d'affichage proviennent du serveur.
- `static/style.css` définit le design (thème sombre, panneaux, tableaux, couleurs, responsive). `static/live.js` interroge `/api/pulse` pour détecter les modifications et actualiser la page ; `static/quote.js` estime les montants d'ordre sur la fiche. Les calculs décisifs restent vérifiés côté serveur.
- `test_market.py` teste les règles métier sur une base en mémoire. `test_app.py` teste les routes HTTP sur une base temporaire.
- `.gitignore` évite d'ajouter les bases, caches Python, environnement virtuel et fichier `.env` à Git (ne retire pas les fichiers déjà suivis).

## 2. Les routes Flask et leurs vues

| URL | Méthode | Fonction dans app.py | Vue ou réponse | Rôle |
|---|---|---|---|---|
| `/login` | GET, POST | `login` | `login.html` | Connexion |
| `/register` | GET, POST | `register` | `login.html` | Inscription |
| `/logout` | POST | `logout` | Redirection | Déconnexion |
| `/` | GET | `home` | `home.html` | Tableau de bord |
| `/marche` | GET | `exchange` | `market.html` | Liste des actions |
| `/action/<int:sid>` | GET | `detail` | `detail.html` | Fiche de l'action |
| `/trade/<int:sid>` | POST | `order` | Redirection | Achat/vente |
| `/informations` | GET | `news` | `news.html` | Actualités |
| `/portefeuille` | GET | `wallet` | `wallet.html` | Positions et transactions |
| `/admin` | GET, POST | `admin` | `admin.html` ou redirection | Administration |
| `/api/pulse` | GET | `pulse` | JSON | Détection des changements |
| Erreurs 400, 403, 404 | — | gestionnaires d'erreur | `error.html` | Message adapté |

Une route Flask est le lien entre une URL et une fonction Python. Par exemple `@app.get('/marche')` associe l'URL à la fonction `exchange`. `@login_required` interdit l'accès aux utilisateurs non connectés. `@admin_required` vérifie également le rôle.

## 3. Les commandes Jinja à connaître

Jinja est exécuté côté serveur avant que le navigateur reçoive le HTML. La syntaxe avec des accolades n'est donc pas du JavaScript.

| Syntaxe | Fonctionnement |
|---|---|
| `{% extends 'base.html' %}` | Hérite de la structure commune. |
| `{% block content %} ... {% endblock %}` | Remplit une zone du modèle parent. |
| `{{ stock.name }}` | Affiche une valeur transmise par Python. Jinja échappe le HTML dans les templates `.html`. |
| `{% for s in stocks %}` ... `{% endfor %}` | Parcourt les actions. |
| `{% else %}` dans une boucle | Affiche un contenu si la liste est vide. |
| `{% if g.user %}` ... `{% endif %}` | Affiche un contenu si la condition est vraie. |
| `{{ 'up' if change >= 0 else 'down' }}` | Choisit une classe selon le signe. |
| `{% set change = ... %}` | Crée une variable locale au template. |
| `{{ stock.price\|money }}` | Appelle le filtre `money` défini dans app.py. |
| `{{ rows\|sum(attribute='quantity') }}` | Additionne les quantités. |
| `{{ history\|length }}` | Compte les éléments. |
| `{{ '%+.2f'\|format(change) }}` | Affiche un signe et deux décimales. |
| `{{ url_for('detail', sid=s.id) }}` | Fabrique l'URL à partir du nom de la fonction Flask et de ses paramètres. |
| `{% from 'macros.html' import stock_table %}` | Importe une fonction de présentation réutilisable. |
| `{{ stock_table(stocks) }}` | Appelle cette macro pour générer la liste. |
| `{{ loop.index0 }}` | Indice de boucle commençant à zéro, utile pour choisir une paire scolaire. |

## 4. Explication des dix fichiers HTML

### base.html — le squelette commun

Contient le doctype, les métadonnées, le titre, le lien vers `style.css`, la bannière de fiction, la navigation, les messages `flash`, le contenu variable et le pied de page. Les blocs `title` et `content` sont remplacés par chaque page enfant. Le menu est affiché si `g.user` existe, et le lien Admin uniquement si le rôle est admin. Ce masquage ne suffit pas à sécuriser la route : le décorateur Python est la vraie protection. Le formulaire de déconnexion utilise POST et un jeton CSRF. `live.js` est chargé uniquement pour un utilisateur connecté.

### login.html — connexion et inscription

Le même fichier sert aux deux routes. Le booléen `register` sélectionne le texte, le bouton et le lien alternatif. Le formulaire envoie `username`, `password` et `csrf` par POST à l'URL actuelle (pas d'attribut `action`). `required` empêche une soumission vide normale du navigateur, mais le serveur doit contrôler lui-même les données. Le champ `type="password"` masque la saisie visuellement, sans la chiffrer. Werkzeug gère le hachage côté serveur. Les identifiants de démonstration ne sont affichés qu'en mode hors production (`not config.PROD`).

### home.html — tableau de bord

La route `home()` appelle `market.portfolio()` et transmet `cash`, `value`, `total`, `stocks` et au maximum cinq événements. Le template affiche le pseudo (`g.user.username`), puis appelle trois macros : `kpis`, `stock_table`, `event_list`. La classe `split` crée deux panneaux qui s'empilent sur les petits écrans.

### market.html — liste des actions

La route `exchange()` transmet `stocks()`. Cette fonction récupère le dernier ancien cours (`previous`) de chaque action à l'aide d'une sous-requête SQL et de `COALESCE`. Le template ne duplique pas la liste HTML : il appelle `stock_table(stocks)`. Un clic sur une action envoie vers `detail`, en fournissant `sid`.

### detail.html — graphique et ordre

La route `detail(sid)` recherche l'action, les 40 derniers relevés et ses événements. Elle calcule les coordonnées SVG `points`, la quantité détenue `owned`, la quantité achetable `affordable` et la limite `max_order`. Le SVG contient une `polyline` et, lorsqu'il n'existe qu'un relevé, un cercle. La balise `details` permet de déplier l'historique des cours, sans JavaScript.

Le formulaire d'ordre est envoyé en POST à `/trade/<sid>`. Il transmet :
- `csrf` : protection contre les soumissions forgées ;
- `expected_price` : cours affiché, en centièmes, pour refuser une cotation obsolète ;
- `quantity` : quantité saisie ;
- `side` : valeur du bouton effectivement utilisé (`BUY` ou `SELL`).

Le paragraphe `id="quote"` et son attribut `data-price`, ainsi que l'input `id="quantity"`, sont utilisés par `quote.js`. Ne pas les renommer sans modifier également le JS. L'estimation JS n'autorise pas une transaction : `market.trade()` vérifie de nouveau le cours, la quantité, le solde et les positions dans une transaction SQL.

### news.html — actualités

La route `news()` transmet `events()`. Cette requête joint `events`, `stocks` et `event_types` afin d'obtenir le ticker, le titre et le libellé. La macro `event_list` affiche les données, le cours avant/après et la variation réelle. Elle affiche un message si aucun événement n'est présent. La liste SQL est limitée aux 100 événements les plus récents.

### wallet.html — portefeuille

La route `wallet()` transmet les quatre valeurs de `market.portfolio()` et une liste `trades` filtrée sur l'utilisateur connecté. La macro `kpis` affiche le capital, le solde et la valeur des positions. Le premier tableau présente la quantité, le prix moyen (`cost / quantity`), la valeur (`quantity * price`) et le gain latent (`value - cost`). Le second présente les achats/ventes, leur cours unitaire et le gain réalisé (uniquement affiché pour une vente). Le filtre `money` convertit les centièmes en unités fictives. Les branches `{% else %}` des boucles produisent des lignes de tableau lorsque les listes sont vides.

### admin.html — les six opérations

Chaque formulaire utilise POST vers `/admin`, contient `csrf` et un champ caché `kind` permettant à la même route Python de reconnaître l'opération.

| kind | Autres champs | Appel / traitement |
|---|---|---|
| `auto` | `enabled`, `min_s`, `max_s` | `simulator.configure()` |
| `event` | `stock_id`, `type_id`, `impact` | `market.apply_event()` |
| `common` | `pair_index` | `simulator.common_school()` |
| `stock` | `name`, `ticker` | INSERT dans `stocks` et `prices` |
| `delete` | `stock_id` | `market.delete_stock()` |
| `reset` | Aucun | `market.reset_market()` |

Les listes déroulantes sont construites avec les boucles Jinja sur `stocks`, `types` et `pairs`. La valeur envoyée est un identifiant ou un indice, pas forcément le texte visible. Pour une checkbox décochée, le champ `enabled` est absent de la requête. Les confirmations JavaScript pour la suppression et le reset préviennent un clic accidentel, mais ne remplacent ni les autorisations ni une sauvegarde.

### macros.html — éléments réutilisables

Ce n'est pas une page indépendante ; il contient trois macros :
- `stock_table(stocks)` : pour chaque action, calcule `(price - previous) * 100 / previous`, choisit `up` ou `down`, et affiche le symbole, le mini-graphique généré par `sparkline(s.id)`, le cours et la variation.
- `event_list(events)` : présente les actualités et calcule la variation réelle à partir de `old_price` et `new_price` plutôt que de l'impact demandé (bornes et arrondis peuvent réduire l'effet).
- `kpis(cash, value, total)` : affiche le capital total, le gain depuis 1 000 unités (`100000` centièmes), le solde et la valeur investie.

Modifier une macro modifie toutes les pages qui l'utilisent. C'est l'intérêt de ne pas répéter le même HTML dans chaque page.

### error.html — erreurs HTTP

Le template hérite de `base.html`, affiche `msg` et un lien de retour à l'accueil. Les gestionnaires de `app.py` fournissent les messages et surtout le vrai code HTTP : 400 pour formulaire invalide, 403 pour accès interdit, 404 pour ressource absente.

## 5. Exemple complet : acheter cinq actions à 100 ◈

1. GET `/action/1` appelle `detail(1)` et affiche le cours, les quantités et le formulaire.
2. Le joueur saisit `5` puis clique sur Acheter. Le navigateur envoie `side=BUY`, `quantity=5`, `expected_price=10000`, `csrf=...` à `/trade/1`.
3. `load_user()` récupère le compte depuis la session et valide le CSRF ; `login_required` vérifie l'authentification.
4. `order(1)` convertit les champs numériques en entiers et appelle `market.trade(db(), user_id, 1, 'BUY', 5, 10000)`.
5. `trade` ouvre `BEGIN IMMEDIATE`, lit le solde et le dernier prix. `order_quote` calcule +5 %, donc 10 500 centièmes par action et 52 500 centièmes au total.
6. Si le joueur dispose de 100 000 centièmes, le solde devient 47 500. La position de cinq titres vaut 52 500 au nouveau cours.
7. `trades` reçoit un ordre, `holdings` une position, `stocks` le cours à 105, `events` une actualité avec le pseudo du compte et `prices` le nouveau relevé.
8. `commit()` valide l'ensemble. Si une étape échoue, `rollback()` annule les écritures. Flask redirige vers la fiche ; le navigateur effectue un nouveau GET.
9. À cet instant, sans autre événement, le capital vaut 475 + 525 = 1 000 ◈. L'ordre ne réalise pas un gain immédiat. Un GET ultérieur peut aussi déclencher un événement automatique s'il est activé et arrivé à échéance.

## 6. Réinstaller et tester sans perdre ta partie

Pour mettre à jour un projet existant, sauvegarde le dossier et `classmarket.db` (serveur arrêté). Remplace seulement les sept fichiers racine annotés et les dix templates ; garde la base. Il n'est pas nécessaire de réinitialiser une base déjà en version 12 pour des commentaires et de l'indentation.

Pour lancer le dossier complet en local depuis PowerShell :

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe -m flask --app app run
```

Adresse : `http://127.0.0.1:5000`. Les comptes de démo et leurs mots de passe par défaut sont réservés au test local. Ne publie pas une partie avec des personnes identifiables ou leurs événements réels.

Pour les tests :

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
```

### Vérifications effectuées sur cette édition

- Les arbres syntaxiques Python (AST, sans coordonnées de lignes) des cinq fichiers sont identiques aux originaux : ni règle, ni expression, ni instruction fonctionnelle n'a été changée.
- Les 14 tests métier réussissent, notamment les achats, ventes, migrations, réinitialisation et 2 000 cycles de simulation.
- Les deux schémas SQLite produisent les mêmes tables, contraintes, index et réglages initiaux ; les règles actives de `.gitignore` sont identiques.
- Les dix templates sont compilés avec Jinja ; 30 rendus représentatifs (administrateur, joueur, visiteur, listes vides, historique à un point, mode production, etc., selon les pages) ont les mêmes balises, attributs et textes après normalisation des espaces d'indentation.
- Les trois tests HTTP de `test_app.py` n'ont pas été exécutés, Flask n'étant pas installé dans cet environnement. Le rendu dans un navigateur réel n'a pas non plus été vérifié. Les espaces HTML introduits par l'indentation peuvent modifier marginalement un rendu ; le CSS/JS et les attributs sont inchangés.

## 7. S'entraîner pour savoir reconstruire le projet

1. Crée une petite base `stocks` avec `id`, `ticker`, `name`, `price` et insère une action.
2. Écris une route `/marche` qui récupère les lignes SQLite et appelle `render_template`.
3. Fais un `base.html` et une page enfant qui affiche les actions dans une boucle Jinja.
4. Crée les tables `users`, `holdings` et `trades` ; écris une fonction d'achat qui vérifie le solde et utilise une transaction.
5. Écris la vente et explique la différence entre le coût restant et le gain réalisé.
6. Ajoute les événements et les prix historiques, puis un graphique SVG.
7. Ajoute les sessions, rôles, jetons CSRF, requêtes paramétrées et hachage des mots de passe.
8. Recrée le simulateur avec deux échéances et une graine de test ; vérifie les cas d'erreur.

Le document `GUIDE_TECHNIQUE.md` déjà fourni avec la version 1.2 approfondit l'architecture et les règles métier. Le présent guide se concentre sur la lecture des fichiers commentés et le fonctionnement concret des templates.
