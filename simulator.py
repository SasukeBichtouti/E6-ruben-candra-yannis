"""Scénarios aléatoires déclenchés lors d'une consultation, sans boucle permanente."""
# random fournit les tirages pseudo-aléatoires, les choix pondérés et les intervalles entiers.
import random
# time fournit le temps Unix en secondes pour les échéances.
import time
# Réutiliser les constantes, les règles de prix et l’enregistrement des événements de market.py.
import market
# Poids relatifs des événements personnels (ils ne sont pas des pourcentages absolus de fréquence).
PERSONAL = {
    'Nouvelle relation': 5,
    'Mariage': 1,
    'Rupture': 5,
    'Divorce': 1,
    'Maladie': 5,
    'Arrivée d’un enfant': 1,
    'Incident': 2,
    'Retour en forme': 5
}

# Probabilité de hausse ajustée au cours, pour limiter la dérive du marché.
def probability_up(price):
    # À 100 unités, 50 % ; plus le cours monte, plus cette probabilité baisse. max/min la bornent entre 25 %
    # et 75 %.
    return max(0.25, min(0.75, 0.5 - 0.15 * (price - market.INITIAL_PRICE) / market.INITIAL_PRICE))

# Construire un dictionnaire libellé -> ligne SQLite pour éviter de répéter les recherches SQL.
def _types(db):
    # La compréhension de dictionnaire parcourt tous les types d’événements.
    return {r['label']: r for r in db.execute('SELECT * FROM event_types')}

# Simuler le résultat scolaire d’une action. rng permet d’injecter un générateur reproductible dans les
# tests.
def _school_one(db, stock, pair, types, rng):
    # random() tire dans [0,1[ ; choisir le résultat positif si le tirage est inférieur à la probabilité
    # calculée.
    label = pair[0] if rng.random() < probability_up(stock['price']) else pair[1]
    # Récupérer le type sélectionné et son coefficient maximal.
    t = types[label]
    # Choisir une amplitude entière entre 1 et la valeur absolue du coefficient.
    magnitude = rng.randint(1, abs(t['impact']))
    # Appliquer le signe du type choisi (positif ou négatif).
    impact = magnitude if t['impact'] > 0 else -magnitude
    # Enregistrer l’événement scolaire dans la transaction de l’appelant.
    market.insert_event(db, stock['id'], t['id'], f'Scénario scolaire : {label}', impact)
    # Retourner le libellé pour informer l’appelant du résultat.
    return label

# Simuler un événement personnel fictif avec un tirage pondéré.
def _personal_one(db, stock, types, rng):
    # Tirer d’abord la direction de variation selon le cours de cette action.
    positive = rng.random() < probability_up(stock['price'])
    # Filtrer les libellés de PERSONAL pour ne garder que ceux du signe choisi.
    labels = [label for label in PERSONAL if (types[label]['impact'] > 0) == positive]
    # choices choisit un élément en tenant compte des poids ; k=1 retourne une liste d’un élément.
    label = rng.choices(labels, weights=[PERSONAL[l] for l in labels], k=1)[0]
    # Retrouver le type correspondant au libellé sélectionné.
    t = types[label]
    # Tirer une amplitude non nulle jusqu’au maximum de ce type.
    magnitude = rng.randint(1, abs(t['impact']))
    # Attribuer le signe correspondant à la direction tirée.
    impact = magnitude if positive else -magnitude
    # Écrire le scénario fictif et son effet sur le cours dans la transaction ouverte.
    market.insert_event(db, stock['id'], t['id'], f'Scénario fictif : {label}', impact)
    # Retourner le libellé de l’événement généré.
    return label

# Écarter les actions héritées dont les cours sont hors des bornes du patch.
def _eligible(db):
    # BETWEEN inclut les deux bornes ; ORDER BY assure un ordre stable pour les tests.
    return db.execute(
        'SELECT * FROM stocks WHERE price BETWEEN ? AND ? ORDER BY id',
        (market.MIN_PRICE, market.MAX_PRICE)
    ).fetchall()

# Déclencher manuellement une épreuve commune : chaque action reçoit son propre tirage.
def common_school(db, pair_index, rng=random):
    """Même épreuve, tirage indépendant pour chaque action ; aucune obligation de mixité."""
    # Valider l’indice de la paire scolaire avant d’accéder au tuple.
    if not 0 <= pair_index < len(market.SCHOOL_PAIRS):
        raise ValueError('Épreuve inconnue.')
    try:
        # Ouvrir une transaction d’écriture pour l’ensemble de l’épreuve.
        db.execute('BEGIN IMMEDIATE')
        # Charger les types d’événements une seule fois.
        types = _types(db)
        # Parcourir toutes les actions éligibles, indépendamment.
        for stock in _eligible(db):
            # Chaque appel tire un résultat et une amplitude ; tous peuvent parfois obtenir le même signe
            # par hasard.
            _school_one(db, stock, market.SCHOOL_PAIRS[pair_index], types, rng)
        # Valider tous les événements de l’épreuve ensemble.
        db.commit()
    # Annuler l’ensemble si un événement ne peut pas être enregistré.
    except Exception:
        db.rollback()
        raise

# Part des événements individuels qui sont scolaires (le reste est personnel).
INDIVIDUAL_SCHOOL_SHARE = 0.5

# Les deux systèmes d’événements : nom de l’échéance -> (colonne min, colonne max) dans la table sim.
SYSTEMS = {
    'common': ('common_min_s', 'common_max_s'),
    'individual': ('indiv_min_s', 'indiv_max_s')
}

# Vérifier les échéances lors d’une consultation connectée. Aucun thread ni boucle de fond permanente.
def tick(db, now=None, rng=random):
    """Deux systèmes indépendants, chacun avec son délai min/max :
    - common : une épreuve scolaire appliquée à TOUTES les actions (tirage indépendant par action) ;
    - individual : un événement sur UNE seule action (scolaire ou personnel)."""
    now = int(time.time()) if now is None else now
    try:
        # Réserver les écritures pour qu’une seule requête déclenche une échéance donnée.
        db.execute('BEGIN IMMEDIATE')
        c = db.execute('SELECT * FROM sim WHERE id=1').fetchone()
        if not c or not c['enabled']:
            db.rollback()
            return None
        result = []
        types = _types(db)
        for system, (col_min, col_max) in SYSTEMS.items():
            key = 'next_' + system
            due = db.execute('SELECT value FROM schedule WHERE name=?', (key,)).fetchone()
            # Échéance pas encore atteinte : passer au système suivant.
            if due and now < due[0]:
                continue
            stocks = _eligible(db)
            if not stocks:
                continue
            if system == 'common':
                # Épreuve commune : même épreuve, résultat indépendant pour chaque action.
                pair = rng.choice(market.SCHOOL_PAIRS)
                for stock in stocks:
                    result.append(_school_one(db, stock, pair, types, rng))
            else:
                # Événement individuel : une action tirée au hasard, scolaire ou personnel.
                stock = rng.choice(stocks)
                if rng.random() < INDIVIDUAL_SCHOOL_SHARE:
                    result.append(_school_one(db, stock, rng.choice(market.SCHOOL_PAIRS), types, rng))
                else:
                    result.append(_personal_one(db, stock, types, rng))
            # Prochaine échéance : délai tiré dans l’intervalle propre à ce système, bornes incluses.
            delay = rng.randint(c[col_min], c[col_max])
            db.execute('INSERT OR REPLACE INTO schedule VALUES(?,?)', (key, now + delay))
        db.commit()
        return result or None
    except Exception:
        db.rollback()
        raise

# Valider un intervalle de délais en secondes.
def _check_range(name, lo, hi):
    if not 10 <= lo <= hi <= 86400:
        raise ValueError(f'{name} : intervalle invalide (10 à 86400 secondes, minimum ≤ maximum).')

# Configurer l’automatisation et recommencer ses deux calendriers.
def configure(db, enabled, common_min, common_max, indiv_min, indiv_max):
    _check_range('Événements communs', common_min, common_max)
    _check_range('Événements individuels', indiv_min, indiv_max)
    with db:
        db.execute(
            'UPDATE sim SET enabled=?,common_min_s=?,common_max_s=?,indiv_min_s=?,indiv_max_s=? WHERE id=1',
            (int(enabled), common_min, common_max, indiv_min, indiv_max)
        )
        # Effacer les échéances : le prochain tick connecté replanifiera les deux systèmes.
        db.execute('DELETE FROM schedule')
