import os, secrets, hmac
from functools import wraps
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, session, g, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash
import market, simulator

ROOT=Path(__file__).resolve().parent
app=Flask(__name__)
app.config.update(SECRET_KEY=os.environ.get('CLASSMARKET_SECRET') or secrets.token_hex(32), DATABASE=os.environ.get('CLASSMARKET_DB',str(ROOT/'classmarket.db')), SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', PROD=os.environ.get('CLASSMARKET_PROD')=='1')
app.config['SESSION_COOKIE_SECURE']=app.config['PROD']
if app.config['PROD'] and not os.environ.get('CLASSMARKET_SECRET'): raise RuntimeError('CLASSMARKET_SECRET obligatoire en production')

def db():
    if 'db' not in g: g.db=market.connect(app.config['DATABASE'])
    return g.db

@app.teardown_appcontext
def close(_):
    d=g.pop('db',None)
    if d: d.close()

@app.template_filter('money')
def money(cents): return f'{cents/100:,.2f}'.replace(',',' ').replace('.',',')+' ◈'

@app.before_request
def load_user():
    if request.endpoint=='static': return
    g.user=db().execute('SELECT * FROM users WHERE id=?',(session.get('uid'),)).fetchone() if session.get('uid') else None
    if g.user and request.method=='GET': simulator.tick(db())  # jamais pendant un ordre
    if 'csrf' not in session: session['csrf']=secrets.token_hex(24)
    if request.method=='POST' and not hmac.compare_digest(str(session['csrf']),str(request.form.get('csrf',''))): abort(400)

def login_required(fn):
    @wraps(fn)
    def wrapped(*args,**kwargs):
        if not g.user: return redirect(url_for('login'))
        return fn(*args,**kwargs)
    return wrapped

def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapped(*args,**kwargs):
        if g.user['role']!='admin': abort(403)
        return fn(*args,**kwargs)
    return wrapped

@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        u=db().execute('SELECT * FROM users WHERE username=?',(request.form.get('username',''),)).fetchone()
        if u and check_password_hash(u['password_hash'],request.form.get('password','')):
            session.clear(); session['uid']=u['id']; return redirect(url_for('home'))
        flash('Identifiants incorrects.')
    return render_template('login.html')

@app.post('/logout')
def logout():
    session.clear(); return redirect(url_for('login'))

def spark(values,w,h):
    lo,hi=min(values,default=0),max(values,default=0); span=(hi-lo) or 1
    return ' '.join(f'{i*w/max(len(values)-1,1):.1f},{h-2-(v-lo)*(h-4)/span:.1f}' for i,v in enumerate(values))

@app.template_global()
def sparkline(sid):
    rows=db().execute('SELECT price FROM prices WHERE stock_id=? ORDER BY id DESC LIMIT 20',(sid,)).fetchall()
    return spark([r['price'] for r in reversed(rows)],80,32)

@app.get('/api/pulse')
@login_required
def pulse():
    import hashlib
    state=[tuple(r) for r in db().execute('SELECT id,price FROM stocks ORDER BY id')]
    state += [tuple(r) for r in db().execute('SELECT COUNT(*),COALESCE(MAX(id),0) FROM events')]
    state += [tuple(r) for r in db().execute('SELECT cash FROM users WHERE id=?',(g.user['id'],))]
    state += [tuple(r) for r in db().execute('SELECT stock_id,quantity,cost FROM holdings WHERE user_id=? ORDER BY stock_id',(g.user['id'],))]
    return {'last':hashlib.sha256(repr(state).encode()).hexdigest()}

@app.route('/register',methods=['GET','POST'])
def register():
    if request.method=='POST':
        name=request.form.get('username','').strip(); pwd=request.form.get('password','')
        if not 3<=len(name)<=40 or not 8<=len(pwd)<=128: flash('Identifiant de 3 à 40 caractères et mot de passe de 8 à 128 caractères.')
        else:
            try:
                with db(): db().execute('INSERT INTO users(username,password_hash,role) VALUES(?,?,?)',(name,generate_password_hash(pwd),'player'))
                return redirect(url_for('login'))
            except market.sqlite3.IntegrityError: flash('Identifiant déjà utilisé.')
    return render_template('login.html',register=True)


for code,msg in [(400,'Formulaire expiré : recharge la page.'),(403,'Accès réservé à l’administrateur.'),(404,'Page introuvable.')]:
    app.register_error_handler(code,lambda e,msg=msg,code=code:(render_template('error.html',msg=msg),code))

def stocks():
    return db().execute('SELECT s.*, COALESCE((SELECT e.old_price FROM events e WHERE e.stock_id=s.id ORDER BY e.id DESC LIMIT 1),s.price) AS previous FROM stocks s ORDER BY ticker').fetchall()

def events(sid=None):
    sql='SELECT e.*,s.ticker,t.label FROM events e JOIN stocks s ON s.id=e.stock_id JOIN event_types t ON t.id=e.type_id'
    return db().execute(sql+(' WHERE e.stock_id=?' if sid is not None else '')+' ORDER BY e.id DESC LIMIT 100', (sid,) if sid is not None else ()).fetchall()

@app.get('/')
@login_required
def home():
    cash,rows,value,total=market.portfolio(db(),g.user['id'])
    return render_template('home.html',cash=cash,value=value,total=total,stocks=stocks(),events=events()[:5])

@app.get('/marche')
@login_required
def exchange(): return render_template('market.html',stocks=stocks())

@app.get('/action/<int:sid>')
@login_required
def detail(sid):
    s=db().execute('SELECT * FROM stocks WHERE id=?',(sid,)).fetchone()
    if not s: abort(404)
    history=list(reversed(db().execute('SELECT * FROM prices WHERE stock_id=? ORDER BY id DESC LIMIT 40',(sid,)).fetchall()))
    vals=[r['price'] for r in history]; lo=min(vals or [0]); hi=max(vals or [1]); span=max(hi-lo,1)
    points=' '.join(f'{20+i*560/max(len(vals)-1,1):.1f},{170-(p-lo)*140/span:.1f}' for i,p in enumerate(vals))
    return render_template('detail.html',stock=s, affordable=market.affordable_quantity(g.user['cash'],s['price']),max_order=market.MAX_ORDER, owned=db().execute('SELECT COALESCE(SUM(quantity),0) FROM holdings WHERE user_id=? AND stock_id=?',(g.user['id'],sid)).fetchone()[0],history=history,points=points,events=events(sid))

@app.post('/trade/<int:sid>')
@login_required
def order(sid):
    try:
        market.trade(db(),g.user['id'],sid,request.form.get('side',''),int(request.form.get('quantity','0')),int(request.form.get('expected_price','0')))
        flash('Transaction effectuée.')
    except ValueError as ex: flash(str(ex))
    return redirect(url_for('detail',sid=sid))

@app.get('/informations')
@login_required
def news(): return render_template('news.html',events=events())

@app.get('/portefeuille')
@login_required
def wallet():
    cash,rows,value,total=market.portfolio(db(),g.user['id'])
    trades=db().execute('SELECT t.*,s.ticker FROM trades t JOIN stocks s ON s.id=t.stock_id WHERE user_id=? ORDER BY t.id DESC',(g.user['id'],)).fetchall()
    return render_template('wallet.html',cash=cash,rows=rows,value=value,total=total,trades=trades)

@app.route('/admin',methods=['GET','POST'])
@admin_required
def admin():
    if request.method=='POST':
        try:
            if request.form.get('kind')=='auto':
                simulator.configure(db(),'enabled' in request.form,int(request.form.get('min_s','')),int(request.form.get('max_s','')))
                flash('Réglages automatiques enregistrés.')
            elif request.form.get('kind')=='reset':
                market.reset_market(db())
                flash('Nouvelle partie : cours à 100 ◈, soldes à 1 000 ◈, simulation en pause.')
            elif request.form.get('kind')=='delete':
                market.delete_stock(db(),int(request.form['stock_id']))
                flash('Action supprimée et positions liquidées au dernier cours.')
            elif request.form.get('kind')=='common':
                simulator.common_school(db(),int(request.form['pair_index']))
                flash('Épreuve commune simulée : résultats individuels.')
            elif request.form.get('kind')=='stock':
                ticker=request.form.get('ticker','').strip().upper(); name=request.form.get('name','').strip()
                if not 2<=len(ticker)<=8 or not ticker.isascii() or not ticker.isalnum() or not 1<=len(name)<=40: raise ValueError('Pseudo et symbole valides requis.')
                if {market.normalize_name(name),market.normalize_name(ticker)} & market.TEST_NAMES: raise ValueError('Action de test réservée.')
                with db():
                    cur=db().execute('INSERT INTO stocks(ticker,name,price) VALUES(?,?,10000)',(ticker,name))
                    db().execute('INSERT INTO prices(stock_id,price) VALUES(?,10000)',(cur.lastrowid,))
                flash('Action créée.')
            elif request.form.get('kind')=='event':
                raw=request.form.get('impact','').strip()
                market.apply_event(db(),int(request.form['stock_id']),int(request.form['type_id']),'',int(raw) if raw else None)
                flash('Événement publié et cours actualisé.')
            else: raise ValueError('Commande inconnue.')
        except (ValueError,KeyError,market.sqlite3.IntegrityError) as ex: flash('Impossible de valider : '+str(ex))
        return redirect(url_for('admin'))
    return render_template('admin.html',sim=db().execute('SELECT * FROM sim').fetchone(),stocks=stocks(),types=[t for t in db().execute('SELECT * FROM event_types ORDER BY label') if t['label'] not in market.TRADE_TYPES.values()],pairs=market.SCHOOL_PAIRS)

@app.cli.command('init-db')
def init_db():
    market.init(db())
    demo=os.environ.get('CLASSMARKET_DEMO_PASSWORD','demo1234'); adm=os.environ.get('CLASSMARKET_ADMIN_PASSWORD','admin1234')
    if app.config['PROD'] and (demo=='demo1234' or adm=='admin1234'): raise RuntimeError('Définis des mots de passe non publics.')
    for name,pwd,role in [('demo',demo,'player'),('admin',adm,'admin')]:
        db().execute('INSERT OR IGNORE INTO users(username,password_hash,role) VALUES(?,?,?)',(name,generate_password_hash(pwd),role))
    db().commit(); print('Base de démonstration initialisée. Comptes locaux uniquement.')

if __name__=='__main__': app.run()
