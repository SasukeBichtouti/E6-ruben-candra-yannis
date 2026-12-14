"""Scénarios aléatoires déclenchés lors d'une consultation, sans boucle permanente."""
import random
import time
import market

PERSONAL = {
    'Nouvelle relation': 5, 'Mariage': 1, 'Rupture': 5, 'Divorce': 1,
    'Maladie': 5, 'Arrivée d’un enfant': 1, 'Incident': 2, 'Retour en forme': 5,
}


def probability_up(price):
    # 50 % autour de 100 ◈ ; rappel progressif vers le centre, jamais déterministe.
    return max(.25,min(.75,.5-.15*(price-market.INITIAL_PRICE)/market.INITIAL_PRICE))


def _types(db):
    return {r['label']:r for r in db.execute('SELECT * FROM event_types')}


def _school_one(db, stock, pair, types, rng):
    label=pair[0] if rng.random()<probability_up(stock['price']) else pair[1]
    t=types[label]
    magnitude=rng.randint(1,abs(t['impact']))
    impact=magnitude if t['impact']>0 else -magnitude
    market.insert_event(db,stock['id'],t['id'],f'Scénario scolaire : {label}',impact)
    return label


def _personal_one(db, stock, types, rng):
    positive=rng.random()<probability_up(stock['price'])
    labels=[label for label in PERSONAL if (types[label]['impact']>0)==positive]
    label=rng.choices(labels,weights=[PERSONAL[l] for l in labels],k=1)[0]
    t=types[label]
    magnitude=rng.randint(1,abs(t['impact']))
    impact=magnitude if positive else -magnitude
    market.insert_event(db,stock['id'],t['id'],f'Scénario fictif : {label}',impact)
    return label


def _eligible(db):
    return db.execute('SELECT * FROM stocks WHERE price BETWEEN ? AND ? ORDER BY id',(market.MIN_PRICE,market.MAX_PRICE)).fetchall()


def common_school(db, pair_index, rng=random):
    """Même épreuve, tirage indépendant pour chaque action ; aucune obligation de mixité."""
    if not 0<=pair_index<len(market.SCHOOL_PAIRS): raise ValueError('Épreuve inconnue.')
    try:
        db.execute('BEGIN IMMEDIATE')
        types=_types(db)
        for stock in _eligible(db):
            _school_one(db,stock,market.SCHOOL_PAIRS[pair_index],types,rng)
        db.commit()
    except Exception:
        db.rollback(); raise


def tick(db, now=None, rng=random):
    now=int(time.time()) if now is None else now
    try:
        db.execute('BEGIN IMMEDIATE')
        c=db.execute('SELECT * FROM sim WHERE id=1').fetchone()
        if not c or not c['enabled']:
            db.rollback(); return None
        result=[]
        types=_types(db)
        for category in ('school','personal'):
            key='next_'+category
            due=db.execute('SELECT value FROM schedule WHERE name=?',(key,)).fetchone()
            if due and now<due[0]: continue
            stocks=_eligible(db)
            if not stocks: continue
            if category=='school':
                pair=rng.choice(market.SCHOOL_PAIRS)
                targets=stocks if rng.random()<.30 else [rng.choice(stocks)]
                for stock in targets:
                    result.append(_school_one(db,stock,pair,types,rng))
                delay=rng.randint(c['min_s'],c['max_s'])
            else:
                result.append(_personal_one(db,rng.choice(stocks),types,rng))
                delay=rng.randint(2*c['min_s'],4*c['max_s'])
            db.execute('INSERT OR REPLACE INTO schedule VALUES(?,?)',(key,now+delay))
        db.commit(); return result or None
    except Exception:
        db.rollback(); raise


def configure(db, enabled, min_s, max_s):
    if not 10<=min_s<=max_s<=86400: raise ValueError('Intervalle invalide (10 à 86400 secondes).')
    with db:
        db.execute('UPDATE sim SET enabled=?,min_s=?,max_s=? WHERE id=1',(int(enabled),min_s,max_s))
        db.execute('DELETE FROM schedule')
