"""Core simulation: all money amounts are integer cents of fictional currency."""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STOCKS = [('CANDRA', 'Candra', 10000), ('RUBEN', 'Ruben', 10000), ('YANNIS', 'Yannis', 10000), ('RAYMOND', 'Raymond', 10000), ('LOUIS', 'Louis', 10000), ('JULIE', 'Julie', 10000), ('MARGOT', 'Margot', 10000), ('MALCOM', 'Malcom', 10000), ('SAIDOU', 'Saidou', 10000), ('LYONEL', 'Lyonel', 10000), ('YASMINE', 'Yasmine', 10000), ('SAMINA', 'Samina', 10000), ('ZINA', 'Zina', 10000), ('FURKAN', 'Furkan', 10000), ('BILAL', 'Bilal', 10000), ('STEVEN', 'Steven', 10000), ('EDOUARD', 'Edouard', 10000), ('HAYTHEM', 'Haythem', 10000), ('MARYAM', 'Maryam', 10000), ('RAPHAEL', 'Raphael', 10000)]
# Les montants sont en centièmes de ◈ (100 ◈ = 10000).
INITIAL_PRICE = 10000
INITIAL_CASH = 100000
MIN_PRICE = 100
MAX_PRICE = 100000  # 1000 ◈ : plafond pédagogique
MIN_ORDER = 1
MAX_ORDER = 10
MAX_MANUAL_IMPACT = 25
VERSION = 12
TRADE_TYPES = {'BUY': 'Achat sur le marché', 'SELL': 'Vente sur le marché'}
SCHOOL_PAIRS = (
    ('Contrôle réussi', 'Contrôle difficile'),
    ('Projet E5/E6 réussi', 'Projet E5/E6 difficile'),
    ('Atelier pro réussi', 'Atelier pro difficile'),
    ('Partiel réussi', 'Partiel difficile'),
)
EVENT_TYPES = [
    ('Contrôle réussi',3), ('Contrôle difficile',-3),
    ('Projet E5/E6 réussi',5), ('Projet E5/E6 difficile',-5),
    ('Atelier pro réussi',2), ('Atelier pro difficile',-2),
    ('Partiel réussi',4), ('Partiel difficile',-4),
    ('Nouvelle relation',3), ('Mariage',5), ('Rupture',-3),
    ('Divorce',-5), ('Maladie',-3), ('Arrivée d’un enfant',4),
    ('Incident',-4), ('Retour en forme',3),
    (TRADE_TYPES['BUY'],1), (TRADE_TYPES['SELL'],-1),
]
TEST_NAMES = {'rubenruru', 'nsmprout'}

def normalize_name(value):
    return ''.join(c for c in value.casefold() if c.isalnum())

RENAMES = [('Relation fictive','Nouvelle relation'),('Mariage fictif','Mariage'),('Rupture fictive','Rupture'),('Divorce fictif','Divorce'),('Maladie fictive','Maladie'),('Arrivée d’un enfant (fiction)','Arrivée d’un enfant'),('Incident fictif','Incident'),('Retour en forme (fiction)','Retour en forme')]

def connect(path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db

def init(db):
    """Crée le schéma et migre une seule fois les données 1.1."""
    db.executescript((ROOT/'schema.sql').read_text(encoding='utf-8'))
    with db:
        db.execute('BEGIN IMMEDIATE')
        version=db.execute('PRAGMA user_version').fetchone()[0]
        if version < VERSION:
            existing={r['ticker'] for r in db.execute('SELECT ticker FROM stocks')}
            legacy={'NOVA','ONYX','ATLS','LYRA','ECHO','ORIO'}
            if existing and existing <= legacy:
                for old,(ticker,name,_) in zip(('NOVA','ONYX','ATLS','LYRA','ECHO','ORIO'),STOCKS):
                    db.execute('UPDATE stocks SET ticker=?,name=? WHERE ticker=?',(ticker,name,old))
            if not existing or existing <= legacy:
                for ticker,name,price in STOCKS:
                    cur=db.execute('INSERT OR IGNORE INTO stocks(ticker,name,price) VALUES(?,?,?)',(ticker,name,price))
                    if cur.rowcount:
                        db.execute('INSERT INTO prices(stock_id,price) VALUES(?,?)',(cur.lastrowid,price))
            for old,new in RENAMES:
                if not db.execute('SELECT 1 FROM event_types WHERE label=?',(new,)).fetchone():
                    db.execute('UPDATE event_types SET label=? WHERE label=?',(new,old))
            db.executemany('INSERT INTO event_types(label,impact) VALUES(?,?) ON CONFLICT(label) DO UPDATE SET impact=excluded.impact',EVENT_TYPES)
            for stock in db.execute('SELECT * FROM stocks').fetchall():
                if {normalize_name(stock['name']),normalize_name(stock['ticker'])} & TEST_NAMES:
                    _delete_stock(db,stock['id'])
            db.execute('DELETE FROM schedule')
            db.execute('UPDATE sim SET enabled=0,next_run=0 WHERE id=1')
            db.execute('PRAGMA user_version=12')


def bounded_price(old, impact):
    return max(MIN_PRICE,min(MAX_PRICE,(old*(100+impact)+50)//100))


def order_quote(old, side, quantity):
    if side not in ('BUY','SELL') or type(quantity) is not int or not MIN_ORDER<=quantity<=MAX_ORDER:
        raise ValueError(f'Quantité entre {MIN_ORDER} et {MAX_ORDER} par ordre.')
    if not MIN_PRICE<=old<=MAX_PRICE:
        raise ValueError('Cours hérité hors limites : demandez une réinitialisation à l’administrateur.')
    impact=quantity if side=='BUY' else -quantity
    new=bounded_price(old,impact)
    # Exécution au nouveau cours : l’ordre ne bénéficie pas de son propre impact.
    return new, new*quantity, impact


def affordable_quantity(cash, price):
    if not MIN_PRICE<=price<=MAX_PRICE: return 0
    return max((q for q in range(1,MAX_ORDER+1) if order_quote(price,'BUY',q)[1]<=cash),default=0)


def trade(db, user_id, stock_id, side, quantity, expected_price=None):
    try:
        db.execute('BEGIN IMMEDIATE')
        u=db.execute('SELECT cash,username FROM users WHERE id=?',(user_id,)).fetchone()
        s=db.execute('SELECT price FROM stocks WHERE id=?',(stock_id,)).fetchone()
        if not u or not s: raise ValueError('Action ou utilisateur introuvable.')
        old=s['price']
        if expected_price is not None and old!=expected_price: raise ValueError('Le cours a changé. Vérifiez le nouveau prix et réessayez.')
        new,total,impact=order_quote(old,side,quantity)
        h=db.execute('SELECT quantity,cost FROM holdings WHERE user_id=? AND stock_id=?',(user_id,stock_id)).fetchone()
        n,c=(h['quantity'],h['cost']) if h else (0,0)
        realized=0
        if side=='BUY':
            if total>u['cash']: raise ValueError('Solde insuffisant.')
            db.execute('UPDATE users SET cash=cash-? WHERE id=?',(total,user_id))
            db.execute('INSERT INTO holdings VALUES(?,?,?,?) ON CONFLICT(user_id,stock_id) DO UPDATE SET quantity=excluded.quantity,cost=excluded.cost',(user_id,stock_id,n+quantity,c+total))
        else:
            if quantity>n: raise ValueError('Quantité détenue insuffisante.')
            allocated=c if quantity==n else (c*quantity)//n
            realized=total-allocated
            db.execute('UPDATE users SET cash=cash+? WHERE id=?',(total,user_id))
            if quantity==n: db.execute('DELETE FROM holdings WHERE user_id=? AND stock_id=?',(user_id,stock_id))
            else: db.execute('UPDATE holdings SET quantity=?,cost=? WHERE user_id=? AND stock_id=?',(n-quantity,c-allocated,user_id,stock_id))
        db.execute('INSERT INTO trades(user_id,stock_id,side,quantity,price,realized) VALUES(?,?,?,?,?,?)',(user_id,stock_id,side,quantity,new,realized))
        type_id=db.execute('SELECT id FROM event_types WHERE label=?',(TRADE_TYPES[side],)).fetchone()[0]
        verb='acheté' if side=='BUY' else 'vendu'
        title=f"{u['username']} a {verb} {quantity} action{'s' if quantity>1 else ''}"
        _record_price(db,stock_id,type_id,title,impact,old,new)
        db.commit()
    except Exception:
        db.rollback(); raise


def _record_price(db, stock_id, type_id, title, impact, old, new):
    db.execute('UPDATE stocks SET price=? WHERE id=?',(new,stock_id))
    db.execute('INSERT INTO events(stock_id,type_id,title,impact,old_price,new_price) VALUES(?,?,?,?,?,?)',(stock_id,type_id,title,impact,old,new))
    db.execute('INSERT INTO prices(stock_id,price) VALUES(?,?)',(stock_id,new))


def insert_event(db, stock_id, type_id, title, impact=None):
    """À appeler dans une transaction déjà ouverte."""
    s=db.execute('SELECT price FROM stocks WHERE id=?',(stock_id,)).fetchone()
    e=db.execute('SELECT label,impact FROM event_types WHERE id=?',(type_id,)).fetchone()
    if not s or not e or e['label'] in TRADE_TYPES.values(): raise ValueError('Action ou événement introuvable ou réservé aux ordres.')
    impact=e['impact'] if impact is None else impact
    if type(impact) is not int or not -MAX_MANUAL_IMPACT<=impact<=MAX_MANUAL_IMPACT:
        raise ValueError(f'Impact entier entre -{MAX_MANUAL_IMPACT} et +{MAX_MANUAL_IMPACT} % requis.')
    old=s['price']
    if not MIN_PRICE<=old<=MAX_PRICE: raise ValueError('Cours hérité hors limites : réinitialisation nécessaire.')
    new=bounded_price(old,impact)
    _record_price(db,stock_id,type_id,title or e['label'],impact,old,new)
    return new


def apply_event(db, stock_id, type_id, title, impact=None):
    try:
        db.execute('BEGIN IMMEDIATE')
        if not stock_id: raise ValueError('Choisissez une action ou utilisez le scénario scolaire commun.')
        new=insert_event(db,stock_id,type_id,title,impact)
        db.commit(); return new
    except Exception:
        db.rollback(); raise


def reset_market(db):
    """Nouvelle partie, mêmes comptes et mêmes actions ; simulation mise en pause."""
    try:
        db.execute('BEGIN IMMEDIATE')
        for table in ('holdings','trades','events','prices','schedule'):
            db.execute('DELETE FROM '+table)
        db.execute('UPDATE users SET cash=?',(INITIAL_CASH,))
        db.execute('UPDATE stocks SET price=?',(INITIAL_PRICE,))
        db.execute('INSERT INTO prices(stock_id,price) SELECT id,price FROM stocks')
        db.execute('UPDATE sim SET enabled=0,next_run=0 WHERE id=1')
        db.commit()
    except Exception:
        db.rollback(); raise


def _delete_stock(db, stock_id):
    """Liquidation au dernier cours, puis suppression des dépendances."""
    s=db.execute('SELECT price FROM stocks WHERE id=?',(stock_id,)).fetchone()
    if not s: raise ValueError('Action introuvable.')
    for h in db.execute('SELECT user_id,quantity FROM holdings WHERE stock_id=?',(stock_id,)).fetchall():
        db.execute('UPDATE users SET cash=cash+? WHERE id=?',(h['quantity']*s['price'],h['user_id']))
    for table in ('holdings','trades','events','prices'):
        db.execute('DELETE FROM '+table+' WHERE stock_id=?',(stock_id,))
    db.execute('DELETE FROM stocks WHERE id=?',(stock_id,))


def delete_stock(db, stock_id):
    try:
        db.execute('BEGIN IMMEDIATE')
        _delete_stock(db,stock_id)
        db.commit()
    except Exception:
        db.rollback(); raise

def portfolio(db,user_id):
    cash=db.execute('SELECT cash FROM users WHERE id=?',(user_id,)).fetchone()['cash']
    rows=db.execute('SELECT s.*,h.quantity,h.cost,h.quantity*s.price AS value,h.quantity*s.price-h.cost AS pnl FROM holdings h JOIN stocks s ON s.id=h.stock_id WHERE h.user_id=? ORDER BY s.ticker',(user_id,)).fetchall()
    value=sum(r['value'] for r in rows)
    return cash,rows,value,cash+value
