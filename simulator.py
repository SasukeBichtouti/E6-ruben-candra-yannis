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

# Vérifier les échéances lors d’une consultation connectée. Aucun thread ni boucle de fond permanente.
def tick(db, now=None, rng=random):
    # Si now est fourni, utiliser ce temps de test ; sinon prendre le temps Unix actuel.
    now = int(time.time()) if now is None else now
    try:
        # Réserver les écritures, ce qui empêche deux requêtes de déclencher simultanément la même échéance.
        db.execute('BEGIN IMMEDIATE')
        # Lire la ligne unique de configuration du simulateur.
        c = db.execute('SELECT * FROM sim WHERE id=1').fetchone()
        # Si le simulateur est absent ou désactivé, ne rien générer.
        if not c or not c['enabled']:
            # Libérer la transaction et retourner None.
            db.rollback()
            return None
        # Créer une liste des libellés générés pendant cet appel.
        result = []
        # Mettre en mémoire les types d’événements pour les tirages.
        types = _types(db)
        # Deux catégories indépendantes : scolaire et personnelle, chacune avec sa propre échéance.
        for category in ('school', 'personal'):
            # Construire la clé next_school ou next_personal pour la table schedule.
            key = 'next_' + category
            # Lire la prochaine date de déclenchement de la catégorie.
            due = db.execute('SELECT value FROM schedule WHERE name=?', (key,)).fetchone()
            # Si l’échéance existe et n’est pas encore atteinte, passer à la catégorie suivante.
            if due and now < due[0]:
                continue
            # Récupérer les actions éligibles à cet instant.
            stocks = _eligible(db)
            # Sans action valide, passer à la catégorie suivante.
            if not stocks:
                continue
            # Traiter la catégorie scolaire.
            if category == 'school':
                # Tirer au hasard une paire correspondant à une épreuve.
                pair = rng.choice(market.SCHOOL_PAIRS)
                # 30 % de chance de cibler toutes les actions, sinon une seule action tirée au hasard.
                targets = stocks if rng.random() < 0.3 else [rng.choice(stocks)]
                # Appliquer l’épreuve aux cibles choisies.
                for stock in targets:
                    # Ajouter chaque résultat scolaire à la liste de retour.
                    result.append(_school_one(db, stock, pair, types, rng))
                # Tirer le délai scolaire dans l’intervalle configuré, bornes incluses.
                delay = rng.randint(c['min_s'], c['max_s'])
            else:
                # La catégorie personnelle vise une seule action, indépendamment du calendrier scolaire.
                # Tirer une action et un événement personnel, puis conserver son libellé.
                result.append(_personal_one(db, rng.choice(stocks), types, rng))
                # Délai personnel : entre 2 × minimum et 4 × maximum scolaires.
                delay = rng.randint(2 * c['min_s'], 4 * c['max_s'])
            # Enregistrer la prochaine échéance à partir de maintenant ; pas de rattrapage des cycles
            # manqués.
            db.execute('INSERT OR REPLACE INTO schedule VALUES(?,?)', (key, now + delay))
        # Valider les événements et les échéances ensemble ; retourner None si la liste est vide.
        db.commit()
        return result or None
    # Annuler les écritures en cas d’erreur, puis propager l’exception.
    except Exception:
        db.rollback()
        raise

# Configurer l’automatisation et recommencer son calendrier.
def configure(db, enabled, min_s, max_s):
    # Vérifier que 10 <= minimum <= maximum <= 86 400 secondes (une journée).
    if not 10 <= min_s <= max_s <= 86400:
        raise ValueError('Intervalle invalide (10 à 86400 secondes).')
    # Le contexte SQLite valide ou annule ensemble les deux opérations suivantes.
    with db:
        # Enregistrer l’activation (booléen converti en 0/1) et les deux délais.
        db.execute('UPDATE sim SET enabled=?,min_s=?,max_s=? WHERE id=1', (int(enabled), min_s, max_s))
        # Effacer les échéances existantes : le prochain tick connecté replanifiera les catégories.
        db.execute('DELETE FROM schedule')
