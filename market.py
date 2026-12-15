"""Core simulation: all money amounts are integer cents of fictional currency."""
# sqlite3 est le module Python standard pour dialoguer avec SQLite.
import sqlite3
# Path permet de retrouver schema.sql à côté de ce fichier.
from pathlib import Path
# Dossier absolu du moteur métier.
ROOT = Path(__file__).resolve().parent
# Catalogue de démarrage : chaque tuple contient le ticker, le nom affiché et le prix initial en centièmes.
STOCKS = [
    ('CANDRA', 'Candra', 10000),
    ('RUBEN', 'Ruben', 10000),
    ('YANNIS', 'Yannis', 10000),
    ('RAYMOND', 'Raymond', 10000),
    ('LOUIS', 'Louis', 10000),
    ('JULIE', 'Julie', 10000),
    ('MARGOT', 'Margot', 10000),
    ('MALCOM', 'Malcom', 10000),
    ('SAIDOU', 'Saidou', 10000),
    ('LYONEL', 'Lyonel', 10000),
    ('YASMINE', 'Yasmine', 10000),
    ('SAMINA', 'Samina', 10000),
    ('ZINA', 'Zina', 10000),
    ('FURKAN', 'Furkan', 10000),
    ('BILAL', 'Bilal', 10000),
    ('STEVEN', 'Steven', 10000),
    ('EDOUARD', 'Edouard', 10000),
    ('HAYTHEM', 'Haythem', 10000),
    ('MARYAM', 'Maryam', 10000),
    ('RAPHAEL', 'Raphael', 10000)
]
# 100 unités fictives = 10 000 centièmes ; les entiers évitent les erreurs binaires des flottants pour
# l’argent.
INITIAL_PRICE = 10000
# Solde initial d’un compte : 1 000 unités fictives.
INITIAL_CASH = 100000
# Plancher de cours : 1 unité.
MIN_PRICE = 100
# Plafond pédagogique : 1 000 unités.
MAX_PRICE = 100000
# Quantité minimale d’un ordre.
MIN_ORDER = 1
# Quantité maximale par ordre, et non par portefeuille.
MAX_ORDER = 10
# Limite en pourcentage des impacts manuels.
MAX_MANUAL_IMPACT = 25
# Numéro de migration stocké dans PRAGMA user_version.
VERSION = 13
# Les achats et ventes sont aussi enregistrés comme types d’événements réservés au moteur.
TRADE_TYPES = {'BUY': 'Achat sur le marché', 'SELL': 'Vente sur le marché'}
# Chaque paire scolaire contient le libellé positif puis le libellé négatif.
SCHOOL_PAIRS = (
    ('Contrôle réussi', 'Contrôle difficile'),
    ('Projet E5/E6 réussi', 'Projet E5/E6 difficile'),
    ('Atelier pro réussi', 'Atelier pro difficile'),
    ('Partiel réussi', 'Partiel difficile')
)
# Types d’événements et impacts entiers par défaut ; le simulateur tire une amplitude jusqu’à cette valeur
# absolue.
EVENT_TYPES = [
    ('Contrôle réussi', 3),
    ('Contrôle difficile', -3),
    ('Projet E5/E6 réussi', 5),
    ('Projet E5/E6 difficile', -5),
    ('Atelier pro réussi', 2),
    ('Atelier pro difficile', -2),
    ('Partiel réussi', 4),
    ('Partiel difficile', -4),
    ('Nouvelle relation', 3),
    ('Mariage', 5),
    ('Rupture', -3),
    ('Divorce', -5),
    ('Maladie', -3),
    ('Arrivée d’un enfant', 4),
    ('Incident', -4),
    ('Retour en forme', 3),
    (TRADE_TYPES['BUY'], 1),
    (TRADE_TYPES['SELL'], -1)
]
# Noms normalisés des actions de test à supprimer lors de la migration.
TEST_NAMES = {'rubenruru', 'nsmprout'}

# Uniformiser un nom ou ticker pour reconnaître les variantes interdites.
def normalize_name(value):
    # casefold ignore la casse ; isalnum conserve seulement lettres et chiffres.
    return ''.join((c for c in value.casefold() if c.isalnum()))
# Correspondances des anciens et nouveaux libellés, pour réutiliser les identifiants existants.
RENAMES = [
    ('Relation', 'Nouvelle relation'),
    ('Mariage', 'Mariage'),
    ('Rupture', 'Rupture'),
    ('Divorce', 'Divorce'),
    ('Maladie', 'Maladie'),
    ('Arrivée d’un enfant', 'Arrivée d’un enfant'),
    ('Incident', 'Incident'),
    ('Retour en forme', 'Retour en forme')
]

# Ouvrir une connexion SQLite avec les réglages communs au projet.
def connect(path):
    # timeout=5 attend jusqu’à cinq secondes si une écriture concurrente verrouille la base.
    db = sqlite3.connect(path, timeout=5)
    # Row autorise l’accès par nom de colonne, par exemple row['price'], mais aussi par index.
    db.row_factory = sqlite3.Row
    # SQLite exige l’activation des clés étrangères pour chaque connexion.
    db.execute('PRAGMA foreign_keys=ON')
    # Retourner la connexion configurée.
    return db

# Initialiser les tables puis appliquer les changements de version si nécessaire.
def init(db):
    """Crée le schéma et migre une seule fois les données 1.1."""
    # Lire schema.sql et exécuter ses instructions CREATE TABLE et CREATE INDEX.
    db.executescript((ROOT / 'schema.sql').read_text(encoding='utf-8'))
    # Le gestionnaire de contexte valide la transaction en sortie normale, ou annule en cas d’erreur.
    with db:
        # BEGIN IMMEDIATE réserve une transaction d’écriture avant de lire et modifier les données.
        db.execute('BEGIN IMMEDIATE')
        # Lire la version enregistrée dans SQLite (0 par défaut).
        version = db.execute('PRAGMA user_version').fetchone()[0]
        # La migration ne doit être effectuée que pour une version antérieure à 13.
        if version < VERSION:
            # Récupérer les tickers présents sous forme d’ensemble, pour comparer le catalogue.
            existing = {r['ticker'] for r in db.execute('SELECT ticker FROM stocks')}
            # Ancien catalogue de six actions de démonstration.
            legacy = {'NOVA', 'ONYX', 'ATLS', 'LYRA', 'ECHO', 'ORIO'}
            # Si le catalogue existant ne contient que des anciens tickers, les renommer sans recréer les
            # identifiants.
            if existing and existing <= legacy:
                # zip associe les six anciens tickers aux six premières actions du nouveau catalogue.
                for old, (ticker, name, _) in zip(('NOVA', 'ONYX', 'ATLS', 'LYRA', 'ECHO', 'ORIO'), STOCKS):
                    # Mettre à jour ticker et nom tout en conservant l’identifiant et ses relations.
                    db.execute('UPDATE stocks SET ticker=?,name=? WHERE ticker=?', (ticker, name, old))
            # Une base neuve ou entièrement héritée reçoit le catalogue de démarrage.
            if not existing or existing <= legacy:
                # Parcourir les tuples du catalogue et tenter l’insertion.
                for ticker, name, price in STOCKS:
                    # IGNORE évite une erreur si le ticker existe déjà.
                    cur = db.execute(
                        'INSERT OR IGNORE INTO stocks(ticker,name,price) VALUES(?,?,?)',
                        (ticker, name, price)
                    )
                    # rowcount indique si une nouvelle ligne a réellement été insérée.
                    if cur.rowcount:
                        # Enregistrer le premier prix de cette nouvelle action.
                        db.execute('INSERT INTO prices(stock_id,price) VALUES(?,?)', (cur.lastrowid, price))
            # Traiter les anciens libellés d’événements.
            for old, new in RENAMES:
                # Ne renommer que si le nouveau libellé n’existe pas (contrainte UNIQUE).
                if not db.execute('SELECT 1 FROM event_types WHERE label=?', (new,)).fetchone():
                    # Modifier le libellé sans supprimer les anciens événements liés à son identifiant.
                    db.execute('UPDATE event_types SET label=? WHERE label=?', (new, old))
            # executemany applique la même requête à tous les types : insérer ou mettre à jour le
            # coefficient en cas de conflit.
            db.executemany(
                'INSERT INTO event_types(label,impact) VALUES(?,?) ON CONFLICT(label) DO UPDATE SET impact=excluded.impact',
                EVENT_TYPES
            )
            # Parcourir une liste matérialisée des actions, car certaines seront supprimées.
            for stock in db.execute('SELECT * FROM stocks').fetchall():
                # Comparer le nom et le ticker normalisés à TEST_NAMES ; & est l’intersection d’ensembles.
                if {normalize_name(stock['name']), normalize_name(stock['ticker'])} & TEST_NAMES:
                    # Liquider et supprimer uniquement les actions de test détectées.
                    _delete_stock(db, stock['id'])
            # Version 13 : ajouter les délais séparés commun / individuel à une table sim créée en 1.2.
            cols = {r['name'] for r in db.execute('PRAGMA table_info(sim)')}
            if 'common_min_s' not in cols:
                # Anciens réglages : le commun reprend min/max scolaires, l’individuel reprend 2×min à 4×max.
                for col, default in (('common_min_s', 60), ('common_max_s', 180), ('indiv_min_s', 120), ('indiv_max_s', 720)):
                    db.execute(f'ALTER TABLE sim ADD COLUMN {col} INTEGER NOT NULL DEFAULT {default}')
                db.execute('UPDATE sim SET common_min_s=min_s, common_max_s=max_s, '
                           'indiv_min_s=MIN(2*min_s,86400), indiv_max_s=MIN(4*max_s,86400) WHERE id=1')
            # Effacer les échéances héritées de l’ancien simulateur.
            db.execute('DELETE FROM schedule')
            # Mettre en pause la simulation après migration.
            db.execute('UPDATE sim SET enabled=0,next_run=0 WHERE id=1')
            # Marquer la version 12 pour que l’initialisation suivante ne répète pas la migration.
            db.execute(f'PRAGMA user_version={VERSION}')

# Calculer un cours après une variation en pourcentage, avec arrondi et bornes.
def bounded_price(old, impact):
    # Multiplier par (100 + impact), ajouter 50 puis diviser en entier par 100 pour arrondir au centième ;
    # borner entre MIN_PRICE et MAX_PRICE.
    return max(MIN_PRICE, min(MAX_PRICE, (old * (100 + impact) + 50) // 100))

# Calculer une cotation d’ordre sans écrire en base ; renvoie prix unitaire, montant total, impact demandé.
def order_quote(old, side, quantity):
    # Vérifier le sens, le type entier exact et les limites de quantité (bool n’est pas accepté ici).
    if side not in ('BUY', 'SELL') or type(quantity) is not int or (not MIN_ORDER <= quantity <= MAX_ORDER):
        # Signaler une règle métier non respectée par ValueError.
        raise ValueError(f'Quantité entre {MIN_ORDER} et {MAX_ORDER} par ordre.')
    # Refuser un cours hérité de l’ancienne version s’il est hors des bornes actuelles.
    if not MIN_PRICE <= old <= MAX_PRICE:
        raise ValueError('Cours hérité hors limites : demandez une réinitialisation à l’administrateur.')
    # L’achat demande +1 % par action ; la vente -1 % par action, linéairement dans un même ordre.
    impact = quantity if side == 'BUY' else -quantity
    # Appliquer la variation avec les limites et l’arrondi communs.
    new = bounded_price(old, impact)
    # Exécuter toutes les actions de l’ordre au nouveau prix, pas au prix avant impact.
    return (new, new * quantity, impact)

# Calculer la plus grande quantité achetable avec le solde disponible.
def affordable_quantity(cash, price):
    # Un cours invalide rend tout achat impossible jusqu’à correction.
    if not MIN_PRICE <= price <= MAX_PRICE:
        return 0
    # Tester toutes les quantités de 1 à MAX_ORDER ; retenir la plus grande abordable, ou 0.
    return max((q for q in range(1, MAX_ORDER + 1) if order_quote(price, 'BUY', q)[1] <= cash), default=0)

# Opération centrale d’achat/vente : le solde, les positions, l’historique et le cours doivent rester
# cohérents.
def trade(db, user_id, stock_id, side, quantity, expected_price=None):
    try:
        # Verrouiller les écritures avant les lectures : un autre ordre ne doit pas modifier ces valeurs
        # entre lecture et validation.
        db.execute('BEGIN IMMEDIATE')
        # Lire le solde et le nom du compte (utilisé dans le titre de l’actualité).
        u = db.execute('SELECT cash,username FROM users WHERE id=?', (user_id,)).fetchone()
        # Lire le dernier cours réel de l’action, et non un prix imposé par le navigateur.
        s = db.execute('SELECT price FROM stocks WHERE id=?', (stock_id,)).fetchone()
        # Refuser un identifiant inexistant avant de modifier la base.
        if not u or not s:
            raise ValueError('Action ou utilisateur introuvable.')
        # Mémoriser le cours avant l’ordre.
        old = s['price']
        # Le formulaire fournit le cours vu par le joueur ; refuser un ordre devenu obsolète.
        if expected_price is not None and old != expected_price:
            raise ValueError('Le cours a changé. Vérifiez le nouveau prix et réessayez.')
        # Recalculer le cours d’exécution, le montant de l’ordre et son impact côté serveur.
        new, total, impact = order_quote(old, side, quantity)
        # Chercher la position unique de cet utilisateur sur cette action.
        h = db.execute(
            'SELECT quantity,cost FROM holdings WHERE user_id=? AND stock_id=?',
            (user_id, stock_id)
        ).fetchone()
        # n = quantité détenue, c = coût d’acquisition total restant ; zéro si aucune position.
        n, c = (h['quantity'], h['cost']) if h else (0, 0)
        # Un achat ne réalise pas de gain ; le résultat réalisé sera calculé pour une vente.
        realized = 0
        # Branche achat.
        if side == 'BUY':
            # Vérifier que le montant calculé ne dépasse pas le solde.
            if total > u['cash']:
                raise ValueError('Solde insuffisant.')
            # Débiter le compte du montant total.
            db.execute('UPDATE users SET cash=cash-? WHERE id=?', (total, user_id))
            # UPSERT : créer la position ou mettre à jour quantité et coût cumulé si la clé (user_id,
            # stock_id) existe.
            db.execute(
                'INSERT INTO holdings VALUES(?,?,?,?) ON CONFLICT(user_id,stock_id) DO UPDATE SET quantity=excluded.quantity,cost=excluded.cost',
                (user_id, stock_id, n + quantity, c + total)
            )
        else:
            # Branche vente (order_quote a déjà validé le sens).
            # Interdire la vente d’une quantité supérieure à la position détenue.
            if quantity > n:
                raise ValueError('Quantité détenue insuffisante.')
            # Attribuer à la vente une part proportionnelle du coût total ; pour une liquidation entière,
            # utiliser tout le coût restant.
            allocated = c if quantity == n else c * quantity // n
            # Gain/perte réalisé = montant reçu moins coût d’acquisition attribué à ces titres.
            realized = total - allocated
            # Créditer le compte du produit de la vente.
            db.execute('UPDATE users SET cash=cash+? WHERE id=?', (total, user_id))
            # Si tout est vendu, supprimer la position (quantity doit rester strictement positive dans
            # holdings).
            if quantity == n:
                db.execute('DELETE FROM holdings WHERE user_id=? AND stock_id=?', (user_id, stock_id))
            else:
                # Sinon réduire la quantité et le coût restant du montant attribué à la vente.
                db.execute(
                    'UPDATE holdings SET quantity=?,cost=? WHERE user_id=? AND stock_id=?',
                    (n - quantity, c - allocated, user_id, stock_id)
                )
        # Insérer la transaction individuelle, au prix d’exécution unitaire.
        db.execute(
            'INSERT INTO trades(user_id,stock_id,side,quantity,price,realized) VALUES(?,?,?,?,?,?)',
            (user_id, stock_id, side, quantity, new, realized)
        )
        # Retrouver l’identifiant du type d’événement correspondant à BUY ou SELL.
        type_id = db.execute('SELECT id FROM event_types WHERE label=?', (TRADE_TYPES[side],)).fetchone()[0]
        # Choisir le verbe du titre selon le sens de l’ordre.
        verb = 'acheté' if side == 'BUY' else 'vendu'
        # Construire le titre public avec le nom du compte, la quantité et le pluriel si nécessaire.
        title = f"{u['username']} a {verb} {quantity} action{('s' if quantity > 1 else '')}"
        # Mettre à jour le cours et enregistrer l’actualité ainsi qu’un point d’historique.
        _record_price(db, stock_id, type_id, title, impact, old, new)
        # Valider toutes les modifications ensemble (atomicité).
        db.commit()
    # En cas d’erreur, annuler toutes les écritures de cet ordre puis propager l’exception.
    except Exception:
        db.rollback()
        raise

# Fonction interne : enregistrer un changement de cours ; l’appelant gère la transaction.
def _record_price(db, stock_id, type_id, title, impact, old, new):
    # Mettre à jour le prix courant dans stocks.
    db.execute('UPDATE stocks SET price=? WHERE id=?', (new, stock_id))
    # Ajouter l’événement avec impact demandé et cours réels avant/après (les bornes peuvent réduire
    # l’impact réel).
    db.execute(
        'INSERT INTO events(stock_id,type_id,title,impact,old_price,new_price) VALUES(?,?,?,?,?,?)',
        (stock_id, type_id, title, impact, old, new)
    )
    # Ajouter un relevé de prix pour les graphiques.
    db.execute('INSERT INTO prices(stock_id,price) VALUES(?,?)', (stock_id, new))

# Appliquer un événement dans une transaction déjà ouverte ; ne fait pas de commit seul.
def insert_event(db, stock_id, type_id, title, impact=None):
    """À appeler dans une transaction déjà ouverte."""
    # Lire le cours actuel de l’action cible.
    s = db.execute('SELECT price FROM stocks WHERE id=?', (stock_id,)).fetchone()
    # Lire le libellé et le coefficient par défaut du type demandé.
    e = db.execute('SELECT label,impact FROM event_types WHERE id=?', (type_id,)).fetchone()
    # Vérifier les identifiants et interdire la création manuelle d’un événement réservé à un ordre.
    if not s or not e or e['label'] in TRADE_TYPES.values():
        raise ValueError('Action ou événement introuvable ou réservé aux ordres.')
    # Utiliser le coefficient de la base si aucun impact personnalisé n’a été fourni.
    impact = e['impact'] if impact is None else impact
    # Seuls les impacts entiers de -25 à +25 sont autorisés.
    if type(impact) is not int or not -MAX_MANUAL_IMPACT <= impact <= MAX_MANUAL_IMPACT:
        raise ValueError(f'Impact entier entre -{MAX_MANUAL_IMPACT} et +{MAX_MANUAL_IMPACT} % requis.')
    # Conserver le cours avant variation.
    old = s['price']
    # Refuser de traiter une action dont le cours hérité est hors bornes.
    if not MIN_PRICE <= old <= MAX_PRICE:
        raise ValueError('Cours hérité hors limites : réinitialisation nécessaire.')
    # Calculer le nouveau cours arrondi et borné.
    new = bounded_price(old, impact)
    # Enregistrer le cours et l’événement ; si le titre est vide, prendre le libellé du type.
    _record_price(db, stock_id, type_id, title or e['label'], impact, old, new)
    # Renvoyer le nouveau cours en centièmes.
    return new

# Interface publique d’application manuelle d’un événement ; ouvre et ferme sa propre transaction.
def apply_event(db, stock_id, type_id, title, impact=None):
    try:
        # Réserver les écritures avant de modifier le cours.
        db.execute('BEGIN IMMEDIATE')
        # Un événement individuel exige une action ; une épreuve commune utilise simulator.common_school.
        if not stock_id:
            raise ValueError('Choisissez une action ou utilisez le scénario scolaire commun.')
        # Appeler la fonction interne qui effectue les validations et écritures.
        new = insert_event(db, stock_id, type_id, title, impact)
        # Valider l’événement et retourner son nouveau cours.
        db.commit()
        return new
    # Annuler et propager toute erreur pour que l’appelant puisse la traiter.
    except Exception:
        db.rollback()
        raise

# Réinitialiser la partie sans effacer les comptes ni le catalogue des actions.
def reset_market(db):
    """Nouvelle partie, mêmes comptes et mêmes actions ; simulation mise en pause."""
    try:
        # Regrouper la réinitialisation dans une seule transaction atomique.
        db.execute('BEGIN IMMEDIATE')
        # Parcourir les tables à vider ; les noms sont une liste fixe du code, pas des saisies utilisateur.
        for table in ('holdings', 'trades', 'events', 'prices', 'schedule'):
            # DELETE retire toutes les lignes de chaque table sélectionnée.
            db.execute('DELETE FROM ' + table)
        # Remettre tous les utilisateurs au solde initial.
        db.execute('UPDATE users SET cash=?', (INITIAL_CASH,))
        # Remettre toutes les actions au cours initial.
        db.execute('UPDATE stocks SET price=?', (INITIAL_PRICE,))
        # Créer un relevé de départ par action avec INSERT INTO ... SELECT.
        db.execute('INSERT INTO prices(stock_id,price) SELECT id,price FROM stocks')
        # Arrêter la simulation ; les délais configurés restent inchangés.
        db.execute('UPDATE sim SET enabled=0,next_run=0 WHERE id=1')
        # Valider la nouvelle partie.
        db.commit()
    # Annuler la réinitialisation entière si une étape échoue.
    except Exception:
        db.rollback()
        raise

# Fonction interne de suppression : liquider d’abord les positions au dernier cours.
def _delete_stock(db, stock_id):
    """Liquidation au dernier cours, puis suppression des dépendances."""
    # Retrouver le cours de l’action à supprimer.
    s = db.execute('SELECT price FROM stocks WHERE id=?', (stock_id,)).fetchone()
    # Refuser la suppression d’une action absente.
    if not s:
        raise ValueError('Action introuvable.')
    # Récupérer tous les détenteurs et leurs quantités avant d’effacer les positions.
    for h in db.execute('SELECT user_id,quantity FROM holdings WHERE stock_id=?', (stock_id,)).fetchall():
        # Créditer chaque détenteur de quantité × dernier prix ; aucun nouvel ordre n’est enregistré.
        db.execute('UPDATE users SET cash=cash+? WHERE id=?', (h['quantity'] * s['price'], h['user_id']))
    # Supprimer les lignes dépendantes avant stocks, pour respecter les clés étrangères.
    for table in ('holdings', 'trades', 'events', 'prices'):
        # Le nom de table provient uniquement d’une liste fixe ; stock_id reste un paramètre SQL.
        db.execute('DELETE FROM ' + table + ' WHERE stock_id=?', (stock_id,))
    # Supprimer finalement l’action elle-même.
    db.execute('DELETE FROM stocks WHERE id=?', (stock_id,))

# Interface publique : encapsuler la suppression complète dans une transaction.
def delete_stock(db, stock_id):
    try:
        # Empêcher les écritures concurrentes pendant la liquidation.
        db.execute('BEGIN IMMEDIATE')
        # Exécuter la suppression et les remboursements.
        _delete_stock(db, stock_id)
        # Valider toutes les opérations ensemble.
        db.commit()
    # Annuler toute modification si une erreur survient.
    except Exception:
        db.rollback()
        raise

# Calculer les données du portefeuille d’un seul utilisateur, sans modifier la base.
def portfolio(db, user_id):
    # Récupérer le solde disponible, exprimé en centièmes.
    cash = db.execute('SELECT cash FROM users WHERE id=?', (user_id,)).fetchone()['cash']
    # JOIN holdings/stocks : valeur = quantité × cours actuel ; pnl = valeur - coût total restant ; filtrer
    # par utilisateur.
    rows = db.execute(
        'SELECT s.*,h.quantity,h.cost,h.quantity*s.price AS value,h.quantity*s.price-h.cost AS pnl FROM holdings h JOIN stocks s ON s.id=h.stock_id WHERE h.user_id=? ORDER BY s.ticker',
        (user_id,)
    ).fetchall()
    # Additionner les valeurs de toutes les positions (0 si aucune).
    value = sum((r['value'] for r in rows))
    # Retourner quatre éléments : solde, lignes détaillées, valeur des positions, capital total.
    return (cash, rows, value, cash + value)
