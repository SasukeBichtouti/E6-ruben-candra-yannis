"""Événements automatiques : au plus un par appel, quand le délai est écoulé."""
import random, time
import market

TITLES = {
 'Contrôle réussi':'{n} réussit son contrôle', 'Contrôle difficile':'{n} bute sur un contrôle',
 'Projet E5/E6 réussi':'{n} valide son projet E5/E6', 'Atelier pro réussi':'{n} brille en atelier pro',
 'Partiel réussi':'{n} décroche un très bon partiel', 'Partiel difficile':'{n} rate son partiel',
 'Nouvelle relation':'{n} officialise une relation', 'Mariage':'{n} annonce son mariage',
 'Rupture':'{n} traverse une rupture', 'Divorce':'{n} divorce', 'Maladie':'{n} tombe malade',
 'Arrivée d’un enfant':'{n} accueille un enfant', 'Incident':'Un incident touche {n}',
 'Retour en forme':'{n} revient en forme'}

def tick(db, now=None, rng=random):
    now = int(time.time()) if now is None else now
    c = db.execute('SELECT * FROM sim WHERE id=1').fetchone()
    if not c['enabled'] or now < c['next_run']:
        return None  # lecture seule : aucun verrou dans le cas courant
    try:
        db.execute('BEGIN IMMEDIATE')
        c = db.execute('SELECT * FROM sim WHERE id=1').fetchone()  # relu sous verrou
        if not c['enabled'] or now < c['next_run']:
            db.rollback(); return None
        s = rng.choice(db.execute('SELECT * FROM stocks').fetchall())
        types = db.execute('SELECT * FROM event_types').fetchall()
        positive = rng.random() < 0.5  # autant de hausses que de baisses
        t = rng.choice([x for x in types if (x['impact'] >= 0) == positive] or types)
        title = TITLES.get(t['label'], '{n} : ' + t['label']).format(n=s['name'])
        db.execute('UPDATE sim SET next_run=? WHERE id=1', (now + rng.randint(c['min_s'], c['max_s']),))
        if s['price'] < 50_000_000:  # évite d'atteindre le plafond
            market.insert_event(db, s['id'], t['id'], title)
        db.commit(); return title
    except Exception:
        db.rollback(); raise

def configure(db, enabled, min_s, max_s):
    if not 30 <= min_s <= max_s <= 86400:
        raise ValueError('Intervalle : 30 à 86400 secondes, minimum ≤ maximum.')
    with db:
        db.execute('UPDATE sim SET enabled=?,min_s=?,max_s=?,next_run=0 WHERE id=1', (int(enabled), min_s, max_s))
