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

SCHOOL = ('Contrôle réussi','Contrôle difficile','Projet E5/E6 réussi','Atelier pro réussi','Partiel réussi','Partiel difficile')

def tick(db, now=None, rng=random):
    now=int(time.time()) if now is None else now
    try:
        db.execute('BEGIN IMMEDIATE')
        c=db.execute('SELECT * FROM sim WHERE id=1').fetchone()
        if not c['enabled']:
            db.rollback(); return None
        result=None
        for category, interval in [('school',60),('personal',3600)]:
            key='next_'+category
            due=db.execute('SELECT value FROM schedule WHERE name=?',(key,)).fetchone()
            if due and now<due[0]: continue
            types=[t for t in db.execute('SELECT * FROM event_types') if (t['label'] in SCHOOL)==(category=='school')]
            stocks=db.execute('SELECT * FROM stocks').fetchall()
            if not types or not stocks: continue
            t=rng.choice(types)
            targets=stocks if category=='school' and rng.random()<0.25 else [rng.choice(stocks)]
            for stock in targets:
                market.insert_event(db,stock['id'],t['id'],t['label'])
            delay=rng.randint(c['min_s'],c['max_s']) if category=='school' else 3600
            db.execute('INSERT OR REPLACE INTO schedule VALUES(?,?)',(key,now+delay))
            result=t['label']
        db.commit(); return result
    except Exception:
        db.rollback(); raise

def configure(db, enabled, min_s, max_s):
    if not 1<=min_s<=max_s<=86400: raise ValueError('Intervalle invalide (1 à 86400 secondes).')
    with db:
        db.execute('UPDATE sim SET enabled=?,min_s=?,max_s=? WHERE id=1',(int(enabled),min_s,max_s))
        db.execute('DELETE FROM schedule')
