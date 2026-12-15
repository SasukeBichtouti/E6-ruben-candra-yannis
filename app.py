# os lit les variables d’environnement ; secrets crée des jetons imprévisibles ; hmac compare les jetons
# sans comparaison naïve.
import os, secrets, hmac
# wraps conserve le nom et les métadonnées de la fonction décorée (important pour les routes Flask).
from functools import wraps
# Path permet de construire des chemins indépendants du dossier depuis lequel Python est lancé.
from pathlib import Path
# Flask fournit le serveur, les requêtes, les réponses, les sessions et le rendu des templates Jinja.
from flask import Flask, render_template, request, redirect, url_for, session, g, flash, abort
# Werkzeug hache les mots de passe et vérifie une saisie sans stocker le mot de passe en clair.
from werkzeug.security import generate_password_hash, check_password_hash
# market contient les règles métier et simulator la génération des événements.
import market, simulator
# Chemin absolu vers le dossier du fichier app.py, utilisé pour retrouver la base SQLite.
ROOT = Path(__file__).resolve().parent
# Création de l’application Flask ; __name__ aide Flask à trouver templates/ et static/.
app = Flask(__name__)
# Configuration : clé de signature des sessions, chemin de la base, cookies et mode production. Sans clé
# fixe, les sessions expirent au redémarrage.
app.config.update(
    SECRET_KEY=os.environ.get('CLASSMARKET_SECRET') or secrets.token_hex(32),
    DATABASE=os.environ.get('CLASSMARKET_DB', str(ROOT / 'classmarket.db')),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    PROD=os.environ.get('CLASSMARKET_PROD') == '1'
)
# En production, le navigateur ne transmet le cookie de session que sur HTTPS.
app.config['SESSION_COOKIE_SECURE'] = app.config['PROD']
# Refuser de démarrer en production si aucune clé stable n’a été fournie.
if app.config['PROD'] and (not os.environ.get('CLASSMARKET_SECRET')):
    raise RuntimeError('CLASSMARKET_SECRET obligatoire en production')

# Accès à la connexion SQLite de la requête en cours ; g est un espace de stockage temporaire de Flask.
def db():
    # Ouvrir la connexion uniquement au premier appel ; les suivants réutilisent g.db.
    if 'db' not in g:
        g.db = market.connect(app.config['DATABASE'])
    # Retourner la connexion au contrôleur ou au moteur métier.
    return g.db

# Flask appelle cette fonction en fin de contexte, même lorsqu’une requête échoue.
@app.teardown_appcontext
def close(_):
    # pop retire la connexion de g ; None évite une erreur si aucune connexion n’a été ouverte.
    d = g.pop('db', None)
    # Libérer le fichier SQLite et les ressources associées.
    if d:
        d.close()

# Filtre Jinja money : convertir les centièmes entiers en unités, au format français et avec le symbole
# fictif.
@app.template_filter('money')
def money(cents):
    return f'{cents / 100:,.2f}'.replace(',', ' ').replace('.', ',') + ' ◈'

# Avant chaque requête, identifier le joueur, faire avancer la simulation et protéger les formulaires.
@app.before_request
def load_user():
    # Ne pas exécuter ces traitements pour les ressources CSS, JS ou autres fichiers statiques.
    if request.endpoint == 'static':
        return
    # Le cookie signé contient uid ; récupérer le compte en base avec une requête paramétrée (sinon
    # utilisateur anonyme).
    g.user = db().execute('SELECT * FROM users WHERE id=?', (session.get('uid'),)).fetchone() if session.get('uid') else None
    # Un GET connecté peut déclencher une échéance ; un POST d’achat/vente ne le fait pas ici.
    if g.user and request.method == 'GET':
        simulator.tick(db())
    # Créer un jeton CSRF aléatoire si la session n’en possède pas encore.
    if 'csrf' not in session:
        session['csrf'] = secrets.token_hex(24)
    # Sur POST, comparer le jeton du formulaire à celui de la session ; une différence provoque une erreur
    # HTTP 400.
    if request.method == 'POST' and (not hmac.compare_digest(str(session['csrf']), str(request.form.get('csrf', '')))):
        abort(400)

# Décorateur réutilisable : rendre une route accessible uniquement après connexion.
def login_required(fn):

    # La fonction intermédiaire accepte les arguments de la route originale, par exemple sid.
    @wraps(fn)
    def wrapped(*args, **kwargs):
        # Un visiteur non connecté est redirigé vers la page login.
        if not g.user:
            return redirect(url_for('login'))
        # Si connecté, appeler la véritable fonction de route avec ses arguments.
        return fn(*args, **kwargs)
    # Retourner la fonction protégée à la place de la fonction initiale.
    return wrapped

# Décorateur d’administration : combine authentification et contrôle du rôle côté serveur.
def admin_required(fn):

    # login_required est appliqué en plus de wraps ; l’utilisateur doit d’abord être connecté.
    @wraps(fn)
    @login_required
    def wrapped(*args, **kwargs):
        # Un joueur ordinaire reçoit HTTP 403, même s’il saisit /admin manuellement.
        if g.user['role'] != 'admin':
            abort(403)
        # L’administrateur peut exécuter la route.
        return fn(*args, **kwargs)
    # Renvoyer le wrapper qui applique les contrôles.
    return wrapped

# GET affiche le formulaire ; POST traite les identifiants saisis.
@app.route('/login', methods=['GET', 'POST'])
def login():
    # La vérification du mot de passe ne s’exécute qu’à la soumission du formulaire.
    if request.method == 'POST':
        # Rechercher le compte par username ; le tuple à un élément se termine par une virgule.
        u = db().execute('SELECT * FROM users WHERE username=?', (request.form.get('username', ''),)).fetchone()
        # Vérifier l’existence du compte puis comparer la saisie au hash stocké.
        if u and check_password_hash(u['password_hash'], request.form.get('password', '')):
            # Vider l’ancienne session, y enregistrer l’identifiant du compte, puis rediriger vers
            # l’accueil.
            session.clear()
            session['uid'] = u['id']
            return redirect(url_for('home'))
        # flash conserve un message temporaire affiché dans base.html lors du rendu.
        flash('Identifiants incorrects.')
    # Afficher le formulaire, notamment après un échec ou lors d’un GET.
    return render_template('login.html')

# Déconnexion par POST : supprimer les données de session et revenir à la connexion.
@app.post('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# Construire les coordonnées x,y d’une courbe SVG à partir d’une liste de cours.
def spark(values, w, h):
    # Trouver les bornes et l’amplitude ; utiliser 1 si tous les cours sont égaux, pour éviter une division
    # par zéro.
    lo, hi = (min(values, default=0), max(values, default=0))
    span = hi - lo or 1
    # Répartir les x sur la largeur et inverser l’axe y (en SVG, y augmente vers le bas) ; joindre les
    # points avec des espaces.
    return ' '.join((
        f'{i * w / max(len(values) - 1, 1):.1f},{h - 2 - (v - lo) * (h - 4) / span:.1f}' for i,
        v in enumerate(values)
    ))

# Fonction disponible dans Jinja : produit le mini-graphique d’une action identifiée par sid.
@app.template_global()
def sparkline(sid):
    # Lire les 20 derniers cours par ordre décroissant d’identifiant.
    rows = db().execute(
        'SELECT price FROM prices WHERE stock_id=? ORDER BY id DESC LIMIT 20',
        (sid,)
    ).fetchall()
    # Inverser les résultats pour tracer du plus ancien au plus récent, dans une zone de 80 × 32.
    return spark([r['price'] for r in reversed(rows)], 80, 32)

# Endpoint JSON interrogé par le JavaScript live.js pour savoir si l’état affiché a changé.
@app.get('/api/pulse')
@login_required
def pulse():
    # hashlib permet de construire une empreinte SHA-256 de l’état observé.
    import hashlib
    # Lister les identifiants et les cours des actions ; convertir les lignes SQLite en tuples.
    state = [tuple(r) for r in db().execute('SELECT id,price FROM stocks ORDER BY id')]
    # Ajouter le nombre d’événements et leur dernier identifiant ; COALESCE remplace NULL par 0.
    state += [tuple(r) for r in db().execute('SELECT COUNT(*),COALESCE(MAX(id),0) FROM events')]
    # Inclure le solde de l’utilisateur connecté afin de détecter ses transactions.
    state += [tuple(r) for r in db().execute('SELECT cash FROM users WHERE id=?', (g.user['id'],))]
    # Inclure ses positions (action, quantité, coût total), dans un ordre stable.
    state += [tuple(r) for r in db().execute(
        'SELECT stock_id,quantity,cost FROM holdings WHERE user_id=? ORDER BY stock_id',
        (g.user['id'],)
    )]
    # Le dictionnaire devient une réponse JSON ; l’empreinte change lorsque les données observées changent.
    return {'last': hashlib.sha256(repr(state).encode()).hexdigest()}

# Inscription : le même template login.html sert à la création d’un compte.
@app.route('/register', methods=['GET', 'POST'])
def register():
    # Ne traiter les champs qu’en POST.
    if request.method == 'POST':
        # Lire l’identifiant en retirant les espaces extérieurs et lire le mot de passe tel quel.
        name = request.form.get('username', '').strip()
        pwd = request.form.get('password', '')
        # Valider la longueur côté serveur ; les contraintes HTML seules peuvent être contournées.
        if not 3 <= len(name) <= 40 or not 8 <= len(pwd) <= 128:
            flash('Identifiant de 3 à 40 caractères et mot de passe de 8 à 128 caractères.')
        else:
            try:
                # Insérer le compte joueur avec un hash ; le contexte with valide la transaction ou l’annule
                # en cas d’exception.
                with db():
                    db().execute(
                        'INSERT INTO users(username,password_hash,role) VALUES(?,?,?)',
                        (name, generate_password_hash(pwd), 'player')
                    )
                # Une inscription réussie conduit au formulaire de connexion, sans connecter automatiquement
                # le compte.
                return redirect(url_for('login'))
            # UNIQUE sur username provoque IntegrityError si le nom existe déjà.
            except market.sqlite3.IntegrityError:
                flash('Identifiant déjà utilisé.')
    # Le paramètre register=True adapte le texte et les liens de login.html.
    return render_template('login.html', register=True)
# Associer les codes d’erreur HTTP 400, 403 et 404 à des messages compréhensibles.
for code, msg in [
    (400, 'Formulaire expiré : recharge la page.'),
    (403, 'Accès réservé à l’administrateur.'),
    (404, 'Page introuvable.')
]:
    # Les arguments par défaut de la lambda capturent chaque message et code au moment de la boucle.
    app.register_error_handler(
        code,
        lambda e,
        msg=msg,
        code=code: (render_template('error.html', msg=msg), code)
    )

# Préparer la liste du marché avec le cours précédant le dernier événement.
def stocks():
    # Sous-requête corrélée : chercher l’ancien prix du dernier événement ; sans événement, previous vaut le
    # prix actuel.
    return db().execute('SELECT s.*, COALESCE((SELECT e.old_price FROM events e WHERE e.stock_id=s.id ORDER BY e.id DESC LIMIT 1),s.price) AS previous FROM stocks s ORDER BY ticker').fetchall()

# Lire les actualités, pour toutes les actions ou pour une action particulière.
def events(sid=None):
    # Deux JOIN ajoutent le ticker de stocks et le libellé de event_types aux données de events.
    sql = 'SELECT e.*,s.ticker,t.label FROM events e JOIN stocks s ON s.id=e.stock_id JOIN event_types t ON t.id=e.type_id'
    # Ajouter un WHERE seulement si sid est fourni ; retourner au maximum les 100 événements les plus
    # récents.
    return db().execute(
        sql + (' WHERE e.stock_id=?' if sid is not None else '') + ' ORDER BY e.id DESC LIMIT 100',
        (sid,) if sid is not None else ()
    ).fetchall()

# Accueil : récupérer les indicateurs du portefeuille et les informations du marché.
@app.get('/')
@login_required
def home():
    # portfolio renvoie le solde, les positions, leur valeur actuelle et le capital total.
    cash, rows, value, total = market.portfolio(db(), g.user['id'])
    # Transmettre les variables à home.html ; [:5] limite les actualités à cinq.
    return render_template(
        'home.html',
        cash=cash,
        value=value,
        total=total,
        stocks=stocks(),
        events=events()[:5]
    )

# Route du marché : transmettre la liste des actions au template market.html.
@app.get('/marche')
@login_required
def exchange():
    return render_template('market.html', stocks=stocks())

# Fiche d’une action : sid est converti en entier par Flask grâce à <int:sid>.
@app.get('/action/<int:sid>')
@login_required
def detail(sid):
    # Récupérer l’action demandée avec son identifiant, sans concaténer une entrée utilisateur au SQL.
    s = db().execute('SELECT * FROM stocks WHERE id=?', (sid,)).fetchone()
    # Si elle n’existe pas, déclencher HTTP 404.
    if not s:
        abort(404)
    # Lire au maximum 40 relevés récents, puis inverser pour obtenir l’ordre chronologique.
    history = list(reversed(db().execute('SELECT * FROM prices WHERE stock_id=? ORDER BY id DESC LIMIT 40', (sid,)).fetchall()))
    # Extraire les cours et calculer l’échelle verticale ; span reste au moins égal à 1.
    vals = [r['price'] for r in history]
    lo = min(vals or [0])
    hi = max(vals or [1])
    span = max(hi - lo, 1)
    # Transformer chaque relevé en point SVG ; l’axe x s’étend de 20 à 580 et y est inversé.
    points = ' '.join((
        f'{20 + i * 560 / max(len(vals) - 1, 1):.1f},{170 - (p - lo) * 140 / span:.1f}' for i,
        p in enumerate(vals)
    ))
    # Fournir au template l’action, les quantités détenue/achetable, les limites, le graphique et les
    # événements associés.
    return render_template(
        'detail.html',
        stock=s,
        affordable=market.affordable_quantity(g.user['cash'], s['price']),
        max_order=market.MAX_ORDER,
        owned=db().execute('SELECT COALESCE(SUM(quantity),0) FROM holdings WHERE user_id=? AND stock_id=?', (g.user['id'], sid)).fetchone()[0],
        history=history,
        points=points,
        events=events(sid)
    )

# Traiter un ordre POST ; le moteur market.trade effectue les validations et la transaction SQL.
@app.post('/trade/<int:sid>')
@login_required
def order(sid):
    try:
        # Lire BUY/SELL, convertir la quantité et le cours attendu en entiers, et transmettre l’identifiant
        # du joueur issu de la session.
        market.trade(
            db(),
            g.user['id'],
            sid,
            request.form.get('side', ''),
            int(request.form.get('quantity', '0')),
            int(request.form.get('expected_price', '0'))
        )
        # Le message de succès n’est ajouté qu’après le retour de market.trade.
        flash('Transaction effectuée.')
    # Afficher une erreur métier ou de conversion sans débiter le joueur.
    except ValueError as ex:
        flash(str(ex))
    # Rediriger vers la fiche : modèle POST/Redirect/GET, qui évite une resoumission au rafraîchissement.
    return redirect(url_for('detail', sid=sid))

# Afficher le fil d’actualité général dans news.html.
@app.get('/informations')
@login_required
def news():
    return render_template('news.html', events=events())

# Portefeuille privé : seules les données de l’utilisateur connecté sont récupérées.
@app.get('/portefeuille')
@login_required
def wallet():
    # Calculer les indicateurs de solde et de valorisation.
    cash, rows, value, total = market.portfolio(db(), g.user['id'])
    # Joindre les transactions aux actions pour récupérer leur ticker ; filtrer par utilisateur.
    trades = db().execute(
        'SELECT t.*,s.ticker FROM trades t JOIN stocks s ON s.id=t.stock_id WHERE user_id=? ORDER BY t.id DESC',
        (g.user['id'],)
    ).fetchall()
    # Envoyer les positions et transactions à wallet.html.
    return render_template('wallet.html', cash=cash, rows=rows, value=value, total=total, trades=trades)

# Administration : GET affiche les réglages ; POST choisit une opération via le champ caché kind.
@app.route('/admin', methods=['GET', 'POST'])
@admin_required
def admin():
    if request.method == 'POST':
        try:
            # Formulaire auto : activer/désactiver la simulation et configurer les intervalles en secondes.
            if request.form.get('kind') == 'auto':
                # Une checkbox absente du formulaire vaut ici False ; les bornes sont contrôlées dans
                # simulator.configure.
                simulator.configure(
                    db(),
                    'enabled' in request.form,
                    int(request.form.get('common_min_s', '')),
                    int(request.form.get('common_max_s', '')),
                    int(request.form.get('indiv_min_s', '')),
                    int(request.form.get('indiv_max_s', ''))
                )
                flash('Réglages automatiques enregistrés.')
            # Formulaire reset : repartir avec les mêmes comptes et actions mais effacer l’état de la
            # partie.
            elif request.form.get('kind') == 'reset':
                market.reset_market(db())
                flash('Nouvelle partie : cours à 100 ◈, soldes à 1 000 ◈, simulation en pause.')
            # Formulaire delete : liquider les positions puis retirer l’action et son historique.
            elif request.form.get('kind') == 'delete':
                market.delete_stock(db(), int(request.form['stock_id']))
                flash('Action supprimée et positions liquidées au dernier cours.')
            # Formulaire common : simuler une même épreuve avec des résultats individuels.
            elif request.form.get('kind') == 'common':
                simulator.common_school(db(), int(request.form['pair_index']))
                flash('Épreuve commune simulée : résultats individuels.')
            # Formulaire stock : créer une action et son premier relevé de cours.
            elif request.form.get('kind') == 'stock':
                # Normaliser le ticker en majuscules et retirer les espaces extérieurs du pseudonyme.
                ticker = request.form.get('ticker', '').strip().upper()
                name = request.form.get('name', '').strip()
                # Valider le ticker ASCII alphanumérique et les longueurs des deux champs.
                if not 2 <= len(ticker) <= 8 or not ticker.isascii() or (not ticker.isalnum()) or (not 1 <= len(name) <= 40):
                    raise ValueError('Pseudo et symbole valides requis.')
                # Empêcher la recréation des deux noms de test interdits, même avec variantes de casse ou
                # ponctuation.
                if {market.normalize_name(name), market.normalize_name(ticker)} & market.TEST_NAMES:
                    raise ValueError('Action de test réservée.')
                # Les deux INSERT sont regroupés dans une transaction par le contexte de connexion.
                with db():
                    # Insérer une action au prix initial de 100 unités (10 000 centièmes).
                    cur = db().execute('INSERT INTO stocks(ticker,name,price) VALUES(?,?,10000)', (ticker, name))
                    # lastrowid donne l’identifiant créé ; ajouter un premier relevé pour le graphique.
                    db().execute('INSERT INTO prices(stock_id,price) VALUES(?,10000)', (cur.lastrowid,))
                flash('Action créée.')
            # Formulaire event : appliquer un événement individuel, éventuellement avec un impact
            # personnalisé.
            elif request.form.get('kind') == 'event':
                # Une chaîne vide indique qu’il faut utiliser le coefficient par défaut du type d’événement.
                raw = request.form.get('impact', '').strip()
                # Les identifiants et l’impact sont convertis en entiers ; market valide et enregistre la
                # variation.
                market.apply_event(
                    db(),
                    int(request.form['stock_id']),
                    int(request.form['type_id']),
                    '',
                    int(raw) if raw else None
                )
                flash('Événement publié et cours actualisé.')
            else:
                # Rejeter tout type de formulaire inconnu.
                raise ValueError('Commande inconnue.')
        # Capturer les erreurs de saisie, de champ manquant ou de contrainte SQLite ; informer
        # l’administrateur.
        except (ValueError, KeyError, market.sqlite3.IntegrityError) as ex:
            flash('Impossible de valider : ' + str(ex))
        # Après un POST, revenir à /admin pour afficher les valeurs mises à jour.
        return redirect(url_for('admin'))
    # En GET, fournir les réglages, actions, types manuels (hors ordres) et paires scolaires à admin.html.
    return render_template(
        'admin.html',
        sim=db().execute('SELECT * FROM sim').fetchone(),
        stocks=stocks(),
        types=[t for t in db().execute('SELECT * FROM event_types ORDER BY label') if t['label'] not in market.TRADE_TYPES.values()],
        pairs=market.SCHOOL_PAIRS
    )

# Commande CLI : flask --app app init-db crée ou migre la base et ajoute les comptes de démonstration.
@app.cli.command('init-db')
def init_db():
    # Appliquer le schéma et la migration via le moteur métier.
    market.init(db())
    # Lire les mots de passe de démonstration dans l’environnement, ou utiliser les valeurs locales par
    # défaut.
    demo = os.environ.get('CLASSMARKET_DEMO_PASSWORD', 'demo1234')
    adm = os.environ.get('CLASSMARKET_ADMIN_PASSWORD', 'admin1234')
    # En production, refuser les mots de passe publics par défaut.
    if app.config['PROD'] and (demo == 'demo1234' or adm == 'admin1234'):
        raise RuntimeError('Définis des mots de passe non publics.')
    # Préparer les deux comptes et leurs rôles respectifs.
    for name, pwd, role in [('demo', demo, 'player'), ('admin', adm, 'admin')]:
        # INSERT OR IGNORE préserve un compte existant ; les mots de passe sont hachés avant insertion.
        db().execute(
            'INSERT OR IGNORE INTO users(username,password_hash,role) VALUES(?,?,?)',
            (name, generate_password_hash(pwd), role)
        )
    # Valider les insertions puis afficher une confirmation dans le terminal.
    db().commit()
    print('Base de démonstration initialisée. Comptes locaux uniquement.')
# Lancer le serveur de développement si ce fichier est exécuté directement avec python app.py.
if __name__ == '__main__':
    app.run()
