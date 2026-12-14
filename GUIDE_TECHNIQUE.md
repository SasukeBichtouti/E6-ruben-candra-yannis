# ClassMarket 1.2 — Guide de reconstruction et de présentation

**Projet BTS SIO SLAM · Python / Flask / SQL / HTML / CSS / JavaScript**

Ce guide explique la version réellement livrée. Il complète le code source : tu peux reconstruire chaque fichier à partir des fonctions décrites et comparer ton résultat avec le fichier correspondant. Les scénarios et la monnaie sont fictifs ; ne pas utiliser de données personnelles de vrais élèves. Le projet est un prototype pédagogique local.

## 1. Objectif et cahier des charges

ClassMarket permet de découvrir un marché virtuel. Une action est associée à un personnage fictif. Le joueur dispose d'un capital de départ de 1 000 ◈, achète ou vend des unités, consulte le cours, les informations et son portefeuille. Un moteur aléatoire modifie les cours suivant des scénarios scolaires et personnels. Un administrateur règle le moteur, crée ou supprime des actions, publie un événement et peut recommencer la partie.

Acteurs : visiteur non connecté (inscription et connexion), joueur (consultation et ordres sur son compte), administrateur (mêmes fonctionnalités plus gestion du marché). L'administration n'est jamais autorisée simplement parce que le bouton existe : le serveur vérifie le rôle.

Critères de recette : un ordre valide modifie le solde, la position, le cours, l'historique et l'actualité ensemble ; un ordre invalide ne modifie rien ; les résultats scolaires sont indépendants ; l'automatisation ne provoque pas de croissance illimitée ; chaque compte a son portefeuille ; les données persistent après fermeture du serveur ; la remise à zéro revient au capital et aux prix de départ.

## 2. Technologies : à quoi sert chaque langage ?

- Python : logique métier et contrôles. Exécute les fonctions du moteur et les routes.
- Flask : microframework web. Reçoit une requête HTTP, appelle une fonction Python, retourne une page HTML ou du JSON. Flask n'est pas la base de données.
- SQLite : SGBD relationnel intégré à Python par le module `sqlite3`. Les données sont dans un fichier `.db`, sans service MySQL à installer. SQL est le langage des requêtes, SQLite est le moteur.
- HTML : structure de la page, tableaux, liens, formulaires, SVG.
- Jinja2 : moteur de templates côté serveur, qui génère le HTML à partir des variables Python. Le navigateur reçoit le résultat, pas les instructions Jinja.
- CSS : couleurs, tailles, disposition et adaptation aux petits écrans.
- JavaScript : estimation des ordres et contrôle régulier de l'actualisation. Il n'est pas une source fiable pour valider un ordre : le serveur recalcule tout.
- Git : versionnement du code et collaboration. GitHub héberge le dépôt, pas le serveur Flask.

## 3. Architecture et arborescence

```text
ClassMarket/
├── app.py                 # Flask : routes, sessions, contrôleurs
├── market.py              # Métier : prix, ordres, positions, migration
├── simulator.py           # Générateur de scénarios et échéances
├── schema.sql             # Tables, contraintes, index
├── requirements.txt      # Flask >=3,<4
├── classmarket.db         # Créé au démarrage via init-db, non livré
├── templates/
│   ├── base.html          # Layout et navigation communs
│   ├── login.html         # Connexion / inscription
│   ├── home.html          # Tableau de bord
│   ├── market.html        # Liste du marché
│   ├── detail.html        # Fiche de l'action et formulaire d'ordre
│   ├── news.html          # Actualités
│   ├── wallet.html        # Portefeuille / transactions
│   ├── admin.html         # Gestion du marché
│   ├── macros.html        # Composants Jinja réutilisables
│   └── error.html         # Erreurs HTTP
├── static/
│   ├── style.css          # Feuille de style responsive
│   ├── live.js            # Polling de l'état du marché
│   └── quote.js           # Estimation du prix d'un ordre
├── test_market.py         # 14 tests métier
├── test_app.py            # 3 tests HTTP
├── index.html             # Fichier statique historique, pas la route Flask /
├── ressources/           # Documents de conception d'origine (non actualisés)
├── README.md
├── PATCH_NOTES_1.2.md
└── GUIDE_TECHNIQUE.md
```

Schéma de circulation :

```text
Navigateur (HTML/CSS/JS)
    │ GET /action/1 ou POST /trade/1
    ▼
app.py (Flask, contrôle des droits et des entrées)
    │ appel de fonctions métier
    ├── market.py ─── SQL ───┐
    └── simulator.py ────────┴─ classmarket.db
    │ variables de contexte
    ▼
templates/ (Jinja) -> HTML retourné au navigateur
```

On peut parler d'architecture inspirée de MVC : modèle = données et logique `market.py`, contrôleur = routes `app.py`, vue = templates et CSS. C'est une séparation des responsabilités, pas une implémentation MVC stricte avec classes.

## 4. Base de données : MCD, MLD et MPD

MCD : représentation conceptuelle des entités et de leurs relations. MLD : traduction en tables, clés primaires et étrangères. MPD : implémentation concrète dans `schema.sql` (types SQLite, contraintes, index).

| Table | Colonnes et rôle |
|---|---|
| users | id PK, username unique, password_hash, role, cash |
| stocks | id PK, ticker unique, name, price |
| holdings | user_id FK, stock_id FK, quantity, cost ; PK composée (user_id,stock_id) |
| trades | id PK, user_id FK, stock_id FK, side, quantity, price, realized, created_at |
| event_types | id PK, label unique, impact |
| events | id PK, stock_id FK, type_id FK, title, impact, old_price, new_price, created_at |
| prices | id PK, stock_id FK, price, created_at |
| sim | id=1 PK, enabled, min_s, max_s, next_run (hérité, non utilisé par tick) |
| schedule | name PK, value : échéance Unix par catégorie |

Cardinalités : chaque position appartient à exactement un utilisateur et une action ; un utilisateur peut avoir 0 à N positions et une action peut être détenue par 0 à N utilisateurs. `holdings` résout donc le N–N. Une transaction concerne exactement un utilisateur et une action ; chaque utilisateur/action peut avoir 0 à N transactions. Un événement concerne exactement une action et un type ; une action et un type peuvent avoir 0 à N événements. Une action possède 0 à N relevés de cours dans le schéma (l'application en crée un dès sa création). Les tables sim et schedule gèrent les paramètres techniques et n'ont pas de FK vers stocks.

```mermaid
erDiagram
    USERS ||--o{ HOLDINGS : detient
    STOCKS ||--o{ HOLDINGS : concerne
    USERS ||--o{ TRADES : passe
    STOCKS ||--o{ TRADES : concerne
    STOCKS ||--o{ EVENTS : subit
    EVENT_TYPES ||--o{ EVENTS : categorise
    STOCKS ||--o{ PRICES : historise
```

Les deux tables techniques `sim` et `schedule` restent indépendantes.

Exemple de DDL (Data Definition Language) :

```sql
CREATE TABLE IF NOT EXISTS holdings (
    user_id INTEGER NOT NULL REFERENCES users(id),
    stock_id INTEGER NOT NULL REFERENCES stocks(id),
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    cost INTEGER NOT NULL CHECK(cost >= 0),
    PRIMARY KEY (user_id, stock_id)
);
```

Pourquoi ces contraintes ? `NOT NULL` rend la valeur obligatoire ; `CHECK` interdit certaines valeurs ; `UNIQUE` impose une unicité ; `PRIMARY KEY` identifie une ligne ; `REFERENCES` impose un parent existant. La clé composée interdit deux positions séparées pour la même paire utilisateur/action. `PRAGMA foreign_keys=ON` doit être activée sur chaque connexion SQLite (fonction `connect`). Les index accélèrent les lectures par action, utilisateur ou date logique (`id`).

### 4.1 SQL à maîtriser

```sql
-- SELECT : lecture
SELECT id, ticker, price FROM stocks ORDER BY ticker;
-- INSERT : ajout
INSERT INTO stocks(ticker, name, price) VALUES ('NOVA', 'Nova', 10000);
-- UPDATE : modification
UPDATE stocks SET price = 10500 WHERE id = 1;
-- DELETE : suppression (attention aux références)
DELETE FROM prices WHERE stock_id = 1;
```

Jointure du portefeuille (requête réelle simplifiée) :

```sql
SELECT s.ticker, h.quantity, h.cost,
       h.quantity * s.price AS value,
       h.quantity * s.price - h.cost AS pnl
FROM holdings h
JOIN stocks s ON s.id = h.stock_id
WHERE h.user_id = ?
ORDER BY s.ticker;
```

`JOIN` est un INNER JOIN : garde les lignes qui ont une correspondance. Les alias `h` et `s` raccourcissent les noms. `AS` crée une colonne calculée nommée. Le `?` est un paramètre SQLite à transmettre depuis Python, pas une concaténation de chaînes.

Exercice pour l'oral : nombre d'ordres par compte, y compris les comptes sans ordre :

```sql
SELECT u.username, COUNT(t.id) AS nb_ordres
FROM users u
LEFT JOIN trades t ON t.user_id = u.id
GROUP BY u.id, u.username
ORDER BY nb_ordres DESC;
```

`LEFT JOIN` conserve tous les utilisateurs. `COUNT(t.id)` ne compte pas les valeurs NULL. `COUNT(*)` compterait aussi la ligne sans ordre. Un agrégat peut servir pour un classement ou des statistiques.

Autre exemple : valeur cumulée des positions, même si aucune n'existe :

```sql
SELECT COALESCE(SUM(h.quantity * s.price), 0) AS portefeuille
FROM holdings h JOIN stocks s ON s.id = h.stock_id
WHERE h.user_id = ?;
```

`SUM` retourne NULL sur un ensemble vide ; `COALESCE` retourne la première valeur non NULL.

## 5. Installation et configuration

Voir `README.md`. Sous Windows, utiliser PowerShell dans le dossier contenant `app.py` :

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe -m flask --app app run
```

Un environnement virtuel isole les dépendances. `pip install -r` installe celles du fichier. `--app app` demande à Flask de charger le module `app.py` ; `init-db` est une commande CLI personnalisée créée avec `@app.cli.command`. `run` démarre un serveur HTTP local. URL : http://127.0.0.1:5000. Ctrl+C l'arrête. Ne pas ouvrir simplement le fichier HTML : les pages sont générées par Flask.

`init-db` appelle `market.init`, crée les tables, les index, le catalogue initial et les types d'événements, puis crée les comptes de démonstration s'ils n'existent pas. `PRAGMA user_version=12` empêche de répéter la migration et de restaurer les actions supprimées. Les mots de passe existants ne sont pas écrasés par `INSERT OR IGNORE`.

## 6. Python : connexion SQLite et accès aux données

Dans `market.py` :

```python
def connect(path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db
```

`sqlite3.connect` ouvre la base ou la crée si elle n'existe pas. `Row` permet d'accéder à `row['price']` comme dans un dictionnaire. `timeout` attend brièvement si un autre processus écrit. Dans `app.py`, `g.db` conserve une connexion le temps de la requête ; `@app.teardown_appcontext` la ferme ensuite. Cela évite de partager une connexion SQLite globale entre plusieurs utilisateurs.

```python
stock = db.execute('SELECT * FROM stocks WHERE id=?', (sid,)).fetchone()
```

`(sid,)` est un tuple à un élément. `fetchone()` renvoie une ligne ou None ; `fetchall()` renvoie toutes les lignes. Les requêtes paramétrées évitent d'interpréter la saisie comme du SQL.

## 7. Authentification et routes (`app.py`)

`Flask(__name__)` instancie l'application et localise templates/static. `app.config` contient notamment le chemin de base et la clé secrète. Flask utilise une session signée côté navigateur ; elle n'est pas chiffrée, donc ne pas y stocker de mot de passe.

| Méthode | URL | Fonction | Droits |
|---|---|---|---|
| GET / POST | /login | login | tous |
| GET / POST | /register | register | tous |
| POST | /logout | logout | formulaire CSRF |
| GET | / | home | connecté |
| GET | /marche | exchange | connecté |
| GET | /action/<int:sid> | detail | connecté |
| POST | /trade/<int:sid> | order | connecté |
| GET | /informations | news | connecté |
| GET | /portefeuille | wallet | connecté |
| GET / POST | /admin | admin | administrateur |
| GET | /api/pulse | pulse | connecté |

GET lit/affiche ; POST transmet des données d'un formulaire. Exception du prototype : une consultation GET connectée peut déclencher un tick global du simulateur, donc le GET n'est pas entièrement sans effet ; en production, préférer un planificateur séparé.

Connexion : le formulaire POST donne l'identifiant et le mot de passe ; `request.form.get` les récupère ; une requête cherche le compte ; `check_password_hash` vérifie le mot de passe ; `session['uid']` enregistre l'id si valide. L'inscription utilise `generate_password_hash`, pas un stockage en clair. `@app.before_request` recharge l'utilisateur courant dans `g.user` et valide le CSRF. `@login_required` vérifie que l'utilisateur existe ; `@admin_required` vérifie aussi `role == 'admin'`. Les décorateurs enveloppent une fonction pour exécuter des contrôles avant son contenu. `@wraps` garde le nom et les métadonnées de la fonction.

```python
@app.get('/marche')
@login_required
def exchange():
    return render_template('market.html', stocks=stocks())
```

`render_template` exécute Jinja. `redirect(url_for('detail', sid=sid))` redirige après un formulaire ; le modèle POST/Redirect/GET évite la resoumission lorsque l'utilisateur recharge la page. `flash` affiche un message. `abort(403)` refuse l'accès et `abort(404)` indique une ressource absente.

CSRF (Cross-Site Request Forgery) : jeton aléatoire dans la session et dans le formulaire, comparé avec `hmac.compare_digest`. Il limite les requêtes forgées depuis un autre site. Jinja échappe le HTML par défaut, utile contre XSS. Les mots de passe sont hachés ; les droits sont vérifiés côté serveur ; les cookies sont HttpOnly/SameSite=Lax, Secure en mode production. Le secret doit être stable et privé en production. Les protections restent celles d'un prototype, pas un audit complet.

## 8. Moteur des prix (`market.py`)

Constantes : `INITIAL_PRICE=10000`, `INITIAL_CASH=100000`, `MIN_PRICE=100`, `MAX_PRICE=100000`, `MIN_ORDER=1`, `MAX_ORDER=10`, `MAX_MANUAL_IMPACT=25`.

Tous les montants sont en **centièmes entiers**. 100 ◈ = 10000, 1 000 ◈ = 100000. Pourquoi ? Les flottants binaires peuvent représenter 0,1 de façon approximative. Des entiers évitent des erreurs sur les soldes. Le filtre `money` divise par 100 uniquement lors de l'affichage, avec deux décimales et le symbole ◈.

```python
def bounded_price(old, impact):
    return max(MIN_PRICE, min(MAX_PRICE, (old * (100 + impact) + 50) // 100))
```

`//` est la division entière. `+50` avant de diviser par 100 arrondit au centième le plus proche pour les montants positifs, à la hausse sur une demi-unité. `min` applique le plafond, `max` applique le plancher. Par exemple 10000 × 103 / 100 = 10300, soit 103 ◈.

`insert_event` vérifie le type, les bornes, le coefficient et appelle `_record_price`. Ce dernier écrit dans trois tables : UPDATE stocks, INSERT events, INSERT prices. Un événement conserve le prix avant et après afin de justifier la variation et alimenter le graphique. Un événement manuel accepte un coefficient explicite entier entre −25 et +25 %. Les types réservés aux achats et ventes ne peuvent pas être publiés manuellement ni tirés au hasard.

`apply_event` ouvre une transaction, appelle `insert_event`, valide ou annule. `insert_event` est aussi utilisé par le simulateur dans une transaction ouverte par celui-ci ; il ne fait pas de commit seul.

## 9. Achat / vente en détail (`order_quote`, `trade`)

Règle 1.2 : l'impact est +q % pour un achat de q unités, −q % pour une vente. Le prix d'exécution est le nouveau cours, pas l'ancien. La variation est linéaire par ordre, non composée unité par unité. Ce choix empêche l'ordre de profiter immédiatement de sa propre hausse. Les bornes peuvent réduire l'impact effectif.

Exemple :

| Étape | Cours | Solde | Position | Capital total |
|---|---:|---:|---:|---:|
| Départ | 100,00 | 1 000,00 | 0 | 1 000,00 |
| Achat 5 | 105,00 | 475,00 | 5 × 105 = 525 | 1 000,00 |
| Événement +20 % | 126,00 | 475,00 | 630 | 1 105,00 |
| Vente 5 (−5 %) | 119,70 | 1 073,50 | 0 | 1 073,50 |

Gain réalisé : 5 × 119,70 − 5 × 105 = 73,50 ◈. Sans événement, une vente immédiate à 99,75 ◈ après l'achat à 105 entraîne une perte de 26,25 ◈. Pas de gain gratuit sur ce cycle. Limites : ce n'est pas un carnet d'ordres ni un système anti-manipulation complet, notamment entre plusieurs comptes.

Algorithme de `trade` :
1. `BEGIN IMMEDIATE` réserve le droit d'écriture. Lire utilisateur, action, position, et vérifier que le cours affiché est toujours actuel si un prix attendu a été fourni.
2. Vérifier `side` et `quantity` (1–10), calculer cours et montant avec `order_quote`.
3. BUY : si le solde est insuffisant, lever `ValueError`. Sinon, débiter et insérer ou mettre à jour holdings.
4. SELL : vérifier la quantité détenue, créditer le solde, calculer le coût attribué aux titres vendus et mettre à jour/supprimer holdings.
5. Enregistrer trades avec le prix d'exécution et le gain réalisé, puis enregistrer l'événement de marché et le prix. Exemple de titre : `demo a acheté 5 actions`.
6. `commit()` valide l'ensemble. Si une exception survient, `rollback()` annule toutes les modifications et l'erreur est remontée à la route.

Pourquoi la transaction est-elle importante ? Si le solde est débité mais que l'insertion échoue, l'utilisateur ne doit pas perdre sa monnaie. L'atomicité signifie « tout ou rien ». BEGIN IMMEDIATE réduit aussi les conflits de lecture/écriture lors d'ordres simultanés. ACID : atomicité, cohérence, isolation, durabilité.

Le coût d'acquisition est stocké au total dans `holdings.cost`. Pour deux achats, additionner les coûts. `INSERT ... ON CONFLICT(user_id,stock_id) DO UPDATE` fait un UPSERT (insertion ou mise à jour). Exemple de coût moyen : 2 titres à 102 et 2 à 124,85 = 453,70 de coût pour 4 titres, soit 113,425 de coût moyen. Si un titre est vendu, le coût attribué est `cost * quantity // n` (centièmes). En vendant la dernière unité, on attribue tout le coût restant pour ne pas perdre de centièmes. Le gain réalisé = montant de vente − coût attribué. Le gain latent = valeur actuelle − coût restant. Le total du portefeuille = solde + somme des positions valorisées. On ne rajoute pas le gain réalisé séparément au total, il est déjà dans le solde.

## 10. Simulateur aléatoire (`simulator.py`)

Ancienne version : choix uniforme parmi 6 types scolaires (4 positifs, 2 négatifs), espérance +6,17 % ; parfois le même type pour tous ; événements personnels toutes les heures. C'était un biais haussier très fort.

Nouveau moteur : chaque épreuve forme une paire réussite/difficulté. Le type d'épreuve est tiré aléatoirement. À chaque échéance scolaire, 30 % de chance de scénario commun à toutes les actions admissibles, sinon une action au hasard. Pour chaque action, on tire indépendamment le signe et la magnitude. Un même contrôle peut donner +3 % pour une action et −2 % pour une autre. Le hasard peut toutefois donner le même signe à tous ; aucune obligation artificielle de mixité.

```python
def probability_up(price):
    return max(.25, min(.75, .5 - .15 * (price - market.INITIAL_PRICE)
                         / market.INITIAL_PRICE))
```

C'est un mécanisme de retour vers la moyenne : à 100 ◈, 50 % de chance de hausse ; à 200 ◈, 35 % ; à 50 ◈, 57,5 %. Le tirage n'est jamais déterministe : probabilité bornée entre 25 et 75 %. `random.random()` renvoie un flottant entre 0 inclus et 1 exclu ; si ce nombre est inférieur à la probabilité, le résultat est positif. `random.randint(1, abs(impact))` fixe la magnitude entière. Ce n'est pas un calcul de probabilité de réussite d'un élève réel ; c'est un mécanisme de jeu.

| Famille | Maximum positif/négatif |
|---|---|
| Contrôle | ±3 % |
| E5/E6 | ±5 % |
| Atelier pro | ±2 % |
| Partiel | ±4 % |
| Nouvelle relation / rupture | +3 / −3 % |
| Mariage / divorce | +5 / −5 % |
| Maladie / retour en forme | −3 / +3 % |
| Enfant / incident | +4 / −4 % |

Événements personnels : sélection d'une seule action admissible ; signe aléatoire comme pour le scolaire ; sélection pondérée parmi les types de ce signe avec `random.choices(labels, weights=..., k=1)`. Poids : nouvelle relation, rupture, maladie, retour en forme = 5 ; incident = 2 ; mariage, divorce, enfant = 1. Un poids est relatif aux autres choix du même signe, pas une probabilité en pourcentage. Les scénarios sont fictifs, sans état matrimonial suivi. Une amélioration possible serait un état de personnage fictif pour empêcher des scénarios incohérents.

### 10.1 Déclenchement et délais

`sim.enabled` active ou désactive le moteur. `schedule` contient deux échéances persistantes : next_school et next_personal. `time.time()` renvoie un timestamp Unix en secondes. Le moteur compare `now` à `due`. À l'échéance, il applique au plus un scénario par catégorie puis enregistre `now + délai`. Scolaire : intervalle aléatoire `[min_s,max_s]`. Personnel : `[2*min_s,4*max_s]`. Avec 60–180 s, c'est 60–180 s et 120–720 s. La première consultation après activation déclenche les deux catégories si aucune échéance n'existe. En absence de consultation, rien ne s'exécute ; après une longue pause, pas de milliers d'événements de rattrapage. Une requête POST d'ordre ne déclenche pas la simulation avant l'ordre. La transaction SQLite protège contre deux visiteurs déclenchant simultanément la même échéance.

`random.Random(42)` dans un test permet de reproduire le même tirage. En fonctionnement normal, le module `random` n'utilise pas une graine fixe explicite. Ce générateur pseudo-aléatoire est adapté au jeu, pas à la cryptographie (pour les jetons, on utilise `secrets`).

## 11. Administration et réinitialisation

`/admin` reçoit un champ caché `kind` pour distinguer les formulaires (`auto`, `event`, `common`, `stock`, `delete`, `reset`). Toutes les opérations passent par le contrôle administrateur et le CSRF. Création : ticker ASCII alphanumérique de 2 à 8 caractères et nom de 1 à 40 ; prix initial 100 ◈ et première ligne dans prices.

Suppression : `delete_stock` ouvre une transaction, crédite chaque détenteur de quantité × dernier prix, efface les holdings, trades, events et prices de cette action, puis efface la ligne stocks. Les enfants doivent être supprimés avant le parent sinon les FK empêchent la suppression. Les autres actions et comptes sont conservés. Le journal de cette action est perdu : c'est un choix simplificateur de prototype.

Réinitialisation : efface positions, ordres, événements, historiques et échéances ; rétablit les soldes à 1 000 ◈ et cours à 100 ◈ ; crée une ligne prices par action ; désactive la simulation. Les comptes, mots de passe, types et catalogue restent. Pourquoi effacer les positions ? Sinon les investisseurs de l'ancien marché conserveraient des coûts d'acquisition et fortunes incompatibles avec la nouvelle partie. La migration n'effectue pas ce reset sans confirmation.

La migration 1.2 reconnaît les deux noms de test après mise en minuscules et suppression des caractères non alphanumériques. Ainsi `ruben ruru` est supprimé mais `Ruben` seul reste. La base du ZIP ne contenait pas ces deux entrées, mais elles sont couvertes par un test de migration. La migration modifie les données existantes sur une copie de sauvegarde, désactive l'auto et n'est exécutée qu'une fois.

## 12. Interface : HTML, Jinja, CSS, JS

`base.html` contient le header, la navigation, le footer, les alertes et les blocs Jinja ; les pages héritent de ce modèle. Exemple :

```jinja
{% extends 'base.html' %}
{% block content %}
<h1>Marché</h1>
{% for stock in stocks %}
  <p>{{ stock.ticker }} — {{ stock.price|money }}</p>
{% endfor %}
{% endblock %}
```

`{{ ... }}` affiche une expression ; `{% ... %}` exécute une instruction ; `|money` appelle le filtre Python enregistré avec `@app.template_filter('money')`. Les macros de `macros.html` réutilisent les listes d'actions, les événements et les indicateurs. Pour afficher une variation réelle, on calcule `(new_price-old_price)*100/old_price` (le coefficient demandé peut différer à cause du plafond ou des arrondis).

Formulaire d'ordre : méthode POST, action `url_for('order',sid=stock.id)`, champs `csrf`, `expected_price`, `quantity` et deux boutons `name=side` de valeur BUY/SELL. Les bornes min/max HTML aident le joueur ; Python les revalide car un client peut envoyer un POST modifié.

Graphiques : SVG intégré. `spark` calcule les coordonnées à partir d'une série historique : X est la position dans le temps (ordre des relevés), Y est le prix normalisé entre min et max. Y croît vers le bas en SVG, donc le calcul inverse la hauteur. Pas de dépendance Chart.js. L'aperçu utilise 20 points, la fiche 40.

CSS (`static/style.css`) : variables de couleur, cartes `.panel`, grilles `.split`, listes `.stocks`, classes `.up` et `.down`, media queries pour les petites largeurs. Les classes sont liées au HTML ; changer une règle CSS ne change pas les données SQL.

JavaScript : `quote.js` lit le prix affiché et la quantité via le DOM, calcule une estimation et l'affiche. Cette estimation n'est pas une validation. `live.js` interroge `/api/pulse` toutes les cinq secondes (`fetch`), compare une empreinte de l'état (SHA-256), recharge la page si elle a changé et que l'utilisateur n'est pas en train de remplir un champ. Cette API ne renvoie pas les comptes ni les hashes de mots de passe. Elle permet le déclenchement du tick tant qu'une page connectée est ouverte et visible. Ce n'est pas un WebSocket.

## 13. Reconstruction complète de zéro (ordre conseillé)

1. **Dossier et environnement.** Créer les sous-dossiers templates/static ; requirements.txt (`Flask>=3.0,<4.0`), .gitignore. Installer Flask. Créer une route `/` qui renvoie une chaîne pour vérifier le démarrage.
2. **SQL.** Reprendre les neuf CREATE TABLE de `schema.sql`, dans l'ordre des parents puis enfants. Ajouter les contraintes et index. Dans market.py, importer sqlite3, Path ; écrire connect et init. Tester la création d'une base mémoire et l'ajout d'une action à 10000.
3. **Données de départ.** Définir constantes, liste STOCKS, EVENT_TYPES et SCHOOL_PAIRS. Insérer les valeurs via paramètres. Ajouter prices lors de chaque création. Reprendre la migration dans init si une version précédente existe ; une installation neuve n'en a pas besoin pour comprendre les règles.
4. **Application Flask.** Créer app, config, db(), close(), money(), commande init-db. Ajouter base.html avec un bloc content et le lien CSS. Tester une page qui affiche les actions depuis SELECT.
5. **Authentification.** Écrire register, login, logout et le before_request ; hacher les mots de passe, créer le jeton CSRF, charger g.user ; ajouter les décorateurs. Tester un compte valide, un faux mot de passe, un joueur qui visite /admin.
6. **Marché.** Ajouter stocks(), events(), exchange(), detail(), macro stock_table et les templates correspondants. Mettre les formulaires dans detail. Écrire bounded_price, order_quote, affordable_quantity, _record_price puis trade. Tester BUY et SELL en mémoire avant de les connecter à la route POST.
7. **Portefeuille.** Écrire portfolio, wallet et kpis. Afficher coût moyen, montant latent, valeur et gain réalisé. Tester deux comptes et des ventes partielles. Ajouter home et news.
8. **Événements.** Écrire insert_event/apply_event, puis probability_up et _school_one/_personal_one. Écrire common_school, configure et tick avec schedule et la transaction. Connecter tick dans before_request uniquement sur GET connecté. Tester avec now et rng contrôlés.
9. **Administration.** Écrire delete_stock et reset_market puis brancher kind dans la route admin. Tester les FK, les portefeuilles et la pause après reset. Ajouter confirmation dans les formulaires.
10. **UI et validation.** Ajouter SVG, CSS, quote.js, live.js, /api/pulse, error.html. Vérifier toutes les pages. Exécuter `python -m unittest -v`. Commit Git à chaque étape stable.

Chaque étape correspond aux fonctions complètes du ZIP. En cas de doute, cherche le nom de la fonction avec Ctrl+F dans VS Code. Évite de demander à l'IA de générer tout le projet d'un coup : demande une fonctionnalité, vérifie la requête SQL et ajoute un test avant de passer à la suivante.

## 14. Tests et démonstration pour l'oral

Les tests unitaires utilisent `:memory:` et recréent les tables ; ils ne modifient pas le vrai fichier .db. `test_app.py` utilise un fichier temporaire avec Flask `test_client`, donc pas de serveur réseau nécessaire. `setUp` initialise le contexte, `tearDown` le nettoie, `assertEqual` compare et `assertRaises` vérifie qu'une erreur est levée.

Commande : `python -m unittest -v` avec le Python du venv. 14 tests métier et 3 tests HTTP prévus. À la livraison, les 14 tests métier ont réussi et les 10 templates Jinja ont compilé. Les tests HTTP n'ont pas été exécutés, Flask n'était pas disponible dans l'environnement de vérification. La migration sur la copie fournie a réussi et `PRAGMA foreign_key_check` était vide. Simulation additionnelle de 5 000 ticks avec graines fixes : 33 777 événements, dont 16 705 baisses réelles ; prix finaux entre 62,10 et 148,78 ◈. Résultat d'un essai particulier, pas une garantie statistique pour toutes les parties.

Démonstration reproductible (simulation désactivée) :
- Admin : reset. Joueur demo : achat 5 titres, prix 105 et solde 475.
- Vérifier le titre « demo a acheté 5 actions » dans Informations.
- Admin : publier +20 % sur cette action ; le prix est 126.
- Joueur : consulter portefeuille total 1 105, vendre 5, solde 1 073,50.
- Tenter achat supérieur à 10 ou vente sans titres : refus.
- Admin : lancer une épreuve commune ; comparer les résultats individuels. Activer auto avec intervalle de 10–10 secondes pour une démonstration ; personnel toutes les 20–40 secondes. Laisser une page connectée ouverte.
- Créer une action fictive temporaire, l'acheter, la supprimer et vérifier le remboursement. Reset et vérifier cours, soldes, absence d'événements et simulation désactivée.
- Redémarrer Flask pour démontrer la persistance.

## 15. Git et collaboration

Dans un dépôt déjà cloné : `git status`, `git switch -c patch-1.2`, copier les fichiers de la nouvelle version sans écraser .git ni classmarket.db, `git add .`, `git diff --cached`, `git commit -m "ClassMarket 1.2: regulation and trading"`, `git push -u origin patch-1.2`. Ouvrir une pull request pour comparer et fusionner. Vérifier que la base et les secrets sont ignorés. Si une base était déjà suivie par Git, `.gitignore` seul ne suffit pas : `git rm --cached classmarket.db` puis commit. Elle peut rester dans l'historique ; ne jamais considérer les données déjà publiées comme secrètes. Ne pas publier les comptes de test en production.

Le travail collaboratif peut être découpé en trois rôles : moteur/SQL, routes/sécurité, interface/tests. C'est une proposition d'organisation, pas une affirmation de la répartition réellement effectuée. À l'oral, préciser les tâches que tu as personnellement réalisées et l'aide de l'IA utilisée.

## 16. Hébergement et dépannage

GitHub Pages ne peut exécuter que du statique. Flask demande un serveur Python WSGI, par exemple un hébergeur Python ou un serveur de l'école. Le serveur `flask run` est réservé au développement. Pour un déploiement, installer requirements, configurer un chemin de base persistant accessible en écriture, définir `CLASSMARKET_PROD=1` et un `CLASSMARKET_SECRET` aléatoire et persistant, fournir des mots de passe initiaux distincts via `CLASSMARKET_ADMIN_PASSWORD` et `CLASSMARKET_DEMO_PASSWORD`, créer/migrer la base, exposer `app` comme application WSGI et utiliser HTTPS. Si les comptes existent déjà, changer leurs mots de passe séparément : init-db ne les écrase pas. Le prototype n'a pas d'interface de changement de mot de passe ni de limitation des tentatives ; il ne faut pas le publier tel quel.

Problèmes fréquents :
- `ModuleNotFoundError: flask` : installer requirements avec le même interpréteur que celui qui lance Flask.
- `no such table: users` : lancer init-db dans le bon dossier, vérifier CLASSMARKET_DB.
- `database is locked` : fermer les outils qui maintiennent des écritures SQLite ouvertes ; arrêter les instances de développement en trop.
- `UNIQUE constraint failed` : identifiant/ticker déjà utilisé.
- 400 : jeton CSRF expiré, recharger. 403 : mauvais rôle. 404 : action supprimée ou URL inconnue.
- Cours hors limites : ancienne base, effectuer une sauvegarde et reset via admin.
- Aucun événement : vérifier enabled et intervalles ; ouvrir une page avec un compte connecté. Vérifier la console Flask et la console navigateur.
- Mauvais dossier ou venv : utiliser `Get-Location`, `Get-ChildItem`, puis le chemin explicite vers python.exe.

## 17. Préparer l'oral BTS SIO SLAM

Trame de présentation (adapter à la durée réelle de ton épreuve et à ta contribution personnelle) : contexte et besoin ; démonstration utilisateur ; architecture et MLD ; exemple d'achat avec transaction SQL ; correction de la dérive du marché ; sécurité et tests ; limites et améliorations.

Exemple de formulation : « Notre projet est un simulateur de bourse fictive. Flask traite les requêtes HTTP et génère des pages Jinja ; SQLite stocke les comptes, actions, positions et événements. J'ai séparé le moteur du marché des routes pour faciliter les tests. La principale difficulté de la version précédente était la dérive des cours : les événements positifs étaient plus fréquents et plus forts. La 1.2 crée des paires symétriques, tire un résultat par action et introduit un retour vers le cours initial. Un ordre influence maintenant le prix, et ses écritures SQL sont atomiques. Le système est un prototype local ; une amélioration serait de séparer le planificateur d'événements du serveur HTTP et de renforcer la sécurité pour la production. » Ne présente pas une fonctionnalité comme ton travail personnel si elle a été faite par quelqu'un d'autre ou par l'IA ; explique ce que tu as compris, vérifié et modifié.

Questions possibles du jury :
1. Pourquoi SQLite ? — Simple et intégré, pas de serveur externe, adapté à un prototype ; limites de concurrence d'écriture et d'administration par rapport à PostgreSQL/MySQL.
2. Pourquoi pas des flottants pour le solde ? — Éviter les approximations binaires sur les montants ; utiliser centièmes entiers.
3. Différence entre holdings et trades ? — Position actuelle agrégée contre historique des ordres individuels.
4. Comment empêcher un achat sans argent ? — Vérifier le solde dans la même transaction que le débit et les écritures ; rollback en cas d'erreur.
5. Pourquoi deux clés étrangères dans holdings ? — Table d'association N–N utilisateurs/actions, PK composée.
6. Différence entre JOIN et LEFT JOIN ? — INNER JOIN garde les correspondances ; LEFT JOIN garde également les lignes de gauche sans correspondance.
7. Comment empêcher l'injection SQL ? — Paramètres `?` séparés des instructions, pas de concaténation de saisies.
8. Comment empêcher l'accès admin ? — Contrôle du rôle dans le décorateur serveur, même si le visiteur connaît l'URL.
9. CSRF vs XSS ? — CSRF forge une requête authentifiée ; jeton. XSS injecte du script dans une page ; échappement Jinja, validation, politique de sécurité en production.
10. Comment marche l'aléatoire ? — Choix de l'épreuve, tirage du signe selon le cours, magnitude aléatoire, échéance persistante.
11. Pourquoi les prix ne dépassent plus le plafond ? — `bounded_price` bride chaque nouveau cours ; une ancienne valeur hors bornes est bloquée jusqu'au reset.
12. Pourquoi un achat augmente-t-il le cours ? — Règle pédagogique de demande, pas un carnet d'ordres réel.
13. Comment sont calculés les gains ? — Réalisé : vente moins coût attribué ; latent : valeur actuelle moins coût restant.
14. Que se passe-t-il si deux joueurs achètent simultanément ? — SQLite sérialise les écritures avec BEGIN IMMEDIATE ; le second ordre peut être refusé si son cours attendu n'est plus actuel.
15. Pourquoi un simulateur lié aux GET ? — Simplifier le prototype ; en production, worker ou tâche planifiée indépendante.
16. Quelle différence entre HTML et Jinja ? — Jinja produit le HTML côté serveur, le navigateur interprète le HTML final.
17. Comment tester ? — Base en mémoire pour le métier, base temporaire et test_client pour les routes, scénarios manuels navigateur.
18. Que faudrait-il améliorer ? — Pseudonymes strictement fictifs, gestion des comptes, tests de charge, sécurité, planificateur et journal non destructif.

## 18. Exercices pour être capable de refaire le projet

- Sans regarder le fichier, écrire connect et la requête SELECT du portefeuille. Expliquer chaque paramètre.
- Refaire une fonction `bounded_price` et calculer à la main un achat de 3 à 100, puis une vente de 3 sans événement. Résultat : cours 103 puis 99,91, achat 309, vente 299,73, perte 9,27.
- Écrire une requête qui trouve les comptes ayant au moins deux ordres (`GROUP BY`, `HAVING COUNT(t.id)>=2`).
- Créer une route protégée `/stats` qui compte les actions, puis un template qui l'affiche. Ajouter un test HTTP.
- Modifier MAX_ORDER de 10 à 5. Identifier les endroits qui dépendent de la constante (validation, formulaire, estimation ; actualiser également les textes et tests). Vérifier que 6 est refusé.
- Ajouter une nouvelle paire scolaire fictive symétrique dans EVENT_TYPES et SCHOOL_PAIRS. Pour une base déjà en version 12, prévoir une migration incrémentale (ne pas seulement modifier la liste initiale), relancer init-db et vérifier les types. Tester les deux signes.
- Supprimer un stock en SQL : expliquer pourquoi les FK empêchent une suppression directe si des références existent ; refaire la fonction transactionnelle.
- Expliquer sans lire les fichiers la chaîne navigateur → route → métier → SQL → template.

## 19. Planning personnel de 5 à 10 heures

| Temps | Objectif |
|---|---|
| 0h–1h | Installer, sauvegarder, migrer, tester toutes les pages |
| 1h–2h | Lire schema.sql, refaire le MLD et les jointures |
| 2h–3h | Refaire bounded_price, order_quote et calcul du portefeuille |
| 3h–4h | Étudier trade, transactions SQL et CSRF |
| 4h–5h | Étudier simulateur et démontrer la correction des cours |
| 5h–6h | Refaire une page et une route sans IA |
| 6h–7h | Exercices SQL, tests HTTP et erreurs |
| 7h–8h | Refaire administration et reset, documentation |
| 8h–9h | Git, amélioration personnelle, tests |
| 9h–10h | Oral blanc et démonstration chronométrée |

Si tu n'as que 5 heures, privilégie les cinq premières et la démonstration : connaître le modèle de données et pouvoir expliquer un ordre de bout en bout vaut mieux que multiplier les fonctionnalités incomprises.
