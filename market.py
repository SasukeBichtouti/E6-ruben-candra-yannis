"""Core simulation: all money amounts are integer cents of fictional currency."""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STOCKS = [('CANDRA', 'Candra', 10000), ('RUBEN', 'Ruben', 10000), ('YANNIS', 'Yannis', 10000), ('RAYMOND', 'Raymond', 10000), ('LOUIS', 'Louis', 10000), ('JULIE', 'Julie', 10000), ('MARGOT', 'Margot', 10000), ('MALCOM', 'Malcom', 10000), ('SAIDOU', 'Saidou', 10000), ('LYONEL', 'Lyonel', 10000), ('YASMINE', 'Yasmine', 10000), ('SAMINA', 'Samina', 10000), ('ZINA', 'Zina', 10000), ('FURKAN', 'Furkan', 10000), ('BILAL', 'Bilal', 10000), ('STEVEN', 'Steven', 10000), ('EDOUARD', 'Edouard', 10000), ('HAYTHEM', 'Haythem', 10000), ('MARYAM', 'Maryam', 10000), ('RAPHAEL', 'Raphael', 10000)]
EVENT_TYPES = [('Contrôle réussi',12),('Contrôle difficile',-8),('Projet E5/E6 réussi',20),('Atelier pro réussi',10),('Partiel réussi',15),('Partiel difficile',-12),('Nouvelle relation',8),('Mariage',12),('Rupture',-10),('Divorce',-12),('Maladie',-10),('Arrivée d’un enfant',5),('Incident',-15),('Retour en forme',10)]

RENAMES = [('Relation fictive','Nouvelle relation'),('Mariage fictif','Mariage'),('Rupture fictive','Rupture'),('Divorce fictif','Divorce'),('Maladie fictive','Maladie'),('Arrivée d’un enfant (fiction)','Arrivée d’un enfant'),('Incident fictif','Incident'),('Retour en forme (fiction)','Retour en forme')]

def connect(path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db

def init(db):
    db.executescript((ROOT/'schema.sql').read_text(encoding='utf-8'))
    # Migration des anciennes actions de démonstration, sans perdre les positions.
    for (old, (ticker,name,price)) in zip(('NOVA','ONYX','ATLS','LYRA','ECHO','ORIO'), STOCKS):
        if not db.execute('SELECT 1 FROM stocks WHERE ticker=?',(ticker,)).fetchone():
            db.execute('UPDATE stocks SET ticker=?,name=? WHERE ticker=?',(ticker,name,old))
    for ticker,name,price in STOCKS:
        cur=db.execute('INSERT OR IGNORE INTO stocks(ticker,name,price) VALUES(?,?,?)',(ticker,name,price))
        if cur.rowcount:
            db.execute('INSERT INTO prices(stock_id,price) VALUES(?,?)',(cur.lastrowid,price))
    for old,new in RENAMES:  # met à jour une base existante sans doublons
        db.execute('UPDATE event_types SET label=? WHERE label=?',(new,old))
    db.executemany('INSERT OR IGNORE INTO event_types(label,impact) VALUES(?,?)',EVENT_TYPES)
    db.commit()

def trade(db, user_id, stock_id, side, quantity):
    if side not in ('BUY','SELL') or not isinstance(quantity,int) or not 1<=quantity<=10000:
        raise ValueError('Ordre invalide.')
    try:
        db.execute('BEGIN IMMEDIATE')
        u=db.execute('SELECT cash FROM users WHERE id=?',(user_id,)).fetchone()
        s=db.execute('SELECT price FROM stocks WHERE id=?',(stock_id,)).fetchone()
        if not u or not s: raise ValueError('Action ou utilisateur introuvable.')
        h=db.execute('SELECT quantity,cost FROM holdings WHERE user_id=? AND stock_id=?',(user_id,stock_id)).fetchone()
        n,c=(h['quantity'],h['cost']) if h else (0,0)
        total=s['price']*quantity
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
        db.execute('INSERT INTO trades(user_id,stock_id,side,quantity,price,realized) VALUES(?,?,?,?,?,?)',(user_id,stock_id,side,quantity,s['price'],realized))
        db.commit()
    except Exception:
        db.rollback(); raise

def insert_event(db, stock_id, type_id, title, impact=None):
    """À appeler dans une transaction déjà ouverte."""
    s=db.execute('SELECT price FROM stocks WHERE id=?',(stock_id,)).fetchone()
    e=db.execute('SELECT impact FROM event_types WHERE id=?',(type_id,)).fetchone()
    if not s or not e: raise ValueError('Action ou événement introuvable.')
    impact=e['impact'] if impact is None else impact
    if not isinstance(impact,int): raise ValueError('Impact entier requis.')
    old=s['price']; new=max(100,(old*(100+impact)+50)//100)
    if new>10**14: raise ValueError('Capacité numérique du simulateur dépassée.')
    db.execute('UPDATE stocks SET price=? WHERE id=?',(new,stock_id))
    db.execute('INSERT INTO events(stock_id,type_id,title,impact,old_price,new_price) VALUES(?,?,?,?,?,?)',(stock_id,type_id,title,impact,old,new))
    db.execute('INSERT INTO prices(stock_id,price) VALUES(?,?)',(stock_id,new))
    return new

def apply_event(db, stock_id, type_id, title, impact=None):
    label=db.execute('SELECT label FROM event_types WHERE id=?',(type_id,)).fetchone()
    if not label: raise ValueError('Type inconnu.')
    title=label['label']
    try:
        db.execute('BEGIN IMMEDIATE')
        targets=[stock_id] if stock_id else [r['id'] for r in db.execute('SELECT id FROM stocks')]
        for sid in targets: new=insert_event(db,sid,type_id,title,impact)
        db.commit(); return new
    except Exception:
        db.rollback(); raise

def portfolio(db,user_id):
    cash=db.execute('SELECT cash FROM users WHERE id=?',(user_id,)).fetchone()['cash']
    rows=db.execute('SELECT s.*,h.quantity,h.cost,h.quantity*s.price AS value,h.quantity*s.price-h.cost AS pnl FROM holdings h JOIN stocks s ON s.id=h.stock_id WHERE h.user_id=? ORDER BY s.ticker',(user_id,)).fetchall()
    value=sum(r['value'] for r in rows)
    return cash,rows,value,cash+value
