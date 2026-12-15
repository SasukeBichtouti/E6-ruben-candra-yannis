-- Activer les contraintes de clés étrangères dans cette connexion SQLite.
PRAGMA foreign_keys=ON;

-- Comptes des joueurs et administrateurs.
CREATE TABLE IF NOT EXISTS users (
    -- Identifiant unique du compte.
    id INTEGER PRIMARY KEY,
    -- Identifiant de connexion unique et obligatoire.
    username TEXT UNIQUE NOT NULL,
    -- Hash du mot de passe, jamais le mot de passe en clair.
    password_hash TEXT NOT NULL,
    -- Rôle limité à player ou admin.
    role TEXT NOT NULL CHECK(role IN ('player','admin')),
    -- Solde en centièmes, initialement 1 000 ◈ ; ne peut être négatif.
    cash INTEGER NOT NULL DEFAULT 100000 CHECK(cash>=0)
);

-- Actions du marché.
CREATE TABLE IF NOT EXISTS stocks (
    -- Identifiant unique de l’action.
    id INTEGER PRIMARY KEY,
    -- Symbole boursier unique (ticker).
    ticker TEXT UNIQUE NOT NULL,
    -- Nom affiché du personnage.
    name TEXT NOT NULL,
    -- Cours courant en centièmes ; minimum 1 ◈. Le plafond est contrôlé en Python.
    price INTEGER NOT NULL CHECK(price>=100)
);

-- Catalogue des catégories d’événements.
CREATE TABLE IF NOT EXISTS event_types (
    -- Identifiant du type.
    id INTEGER PRIMARY KEY,
    -- Libellé unique du type.
    label TEXT UNIQUE NOT NULL,
    -- Pourcentage d’impact par défaut (ou amplitude maximale pour le simulateur).
    impact INTEGER NOT NULL
);

-- Actualités : une variation associée à une action et à un type.
CREATE TABLE IF NOT EXISTS events (
    -- Identifiant de l’événement.
    id INTEGER PRIMARY KEY,
    -- Clé étrangère : action concernée.
    stock_id INTEGER NOT NULL REFERENCES stocks(id),
    -- Clé étrangère : catégorie de l’événement.
    type_id INTEGER NOT NULL REFERENCES event_types(id),
    -- Titre affiché dans le fil d’actualité.
    title TEXT NOT NULL,
    -- Impact demandé en pourcentage entier ; peut différer de la variation réelle après arrondi/bornes.
    impact INTEGER NOT NULL,
    -- Cours avant la variation, en centièmes.
    old_price INTEGER NOT NULL,
    -- Cours après la variation, en centièmes.
    new_price INTEGER NOT NULL,
    -- Date UTC attribuée par SQLite lors de l’insertion.
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Historique des cours, source des graphiques.
CREATE TABLE IF NOT EXISTS prices (
    -- Identifiant du relevé.
    id INTEGER PRIMARY KEY,
    -- Clé étrangère : action à laquelle ce relevé appartient.
    stock_id INTEGER NOT NULL REFERENCES stocks(id),
    -- Cours enregistré, en centièmes.
    price INTEGER NOT NULL,
    -- Horodatage UTC automatique.
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Table d’association N–N entre users et stocks ; positions actuelles.
CREATE TABLE IF NOT EXISTS holdings (
    -- Clé étrangère : propriétaire de la position.
    user_id INTEGER NOT NULL REFERENCES users(id),
    -- Clé étrangère : action détenue.
    stock_id INTEGER NOT NULL REFERENCES stocks(id),
    -- Nombre de titres restants ; doit être positif.
    quantity INTEGER NOT NULL CHECK(quantity>0),
    -- Coût d’acquisition total restant en centièmes, pas le prix unitaire.
    cost INTEGER NOT NULL CHECK(cost>=0),
    -- Clé primaire composée : un seul enregistrement par couple utilisateur/action.
    PRIMARY KEY(user_id,stock_id)
);

-- Historique des ordres exécutés (achats et ventes).
CREATE TABLE IF NOT EXISTS trades (
    -- Identifiant de transaction.
    id INTEGER PRIMARY KEY,
    -- Clé étrangère : joueur ayant passé l’ordre.
    user_id INTEGER NOT NULL REFERENCES users(id),
    -- Clé étrangère : action achetée ou vendue.
    stock_id INTEGER NOT NULL REFERENCES stocks(id),
    -- Sens limité à BUY (achat) ou SELL (vente).
    side TEXT NOT NULL CHECK(side IN ('BUY','SELL')),
    -- Quantité strictement positive ; la limite 10 est contrôlée en Python.
    quantity INTEGER NOT NULL CHECK(quantity>0),
    -- Prix unitaire d’exécution en centièmes.
    price INTEGER NOT NULL,
    -- Gain/perte réalisé en centièmes, calculé à la vente ; 0 par défaut.
    realized INTEGER NOT NULL DEFAULT 0,
    -- Date UTC de l’ordre.
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Réglages globaux du simulateur (une seule ligne).
CREATE TABLE IF NOT EXISTS sim (
    -- Clé primaire contrainte à 1.
    id INTEGER PRIMARY KEY CHECK(id=1),
    -- 0 = pause ; 1 = actif (convention du code Python).
    enabled INTEGER NOT NULL DEFAULT 0,
    -- Anciens délais scolaires (v1.2), conservés pour compatibilité ; remplacés par les quatre champs ci-dessous.
    min_s INTEGER NOT NULL DEFAULT 60,
    max_s INTEGER NOT NULL DEFAULT 180,
    -- Événements COMMUNS (toutes les actions) : délai minimal et maximal en secondes.
    common_min_s INTEGER NOT NULL DEFAULT 60,
    common_max_s INTEGER NOT NULL DEFAULT 180,
    -- Événements INDIVIDUELS (une seule action) : délai minimal et maximal en secondes.
    indiv_min_s INTEGER NOT NULL DEFAULT 120,
    indiv_max_s INTEGER NOT NULL DEFAULT 720,
    -- Ancien champ d’échéance, conservé pour compatibilité ; les échéances actives sont dans schedule.
    next_run INTEGER NOT NULL DEFAULT 0
);
-- Créer les réglages par défaut si la ligne 1 n’existe pas ; conserver les réglages existants.
INSERT OR IGNORE INTO sim(id) VALUES(1);


-- Calendrier des prochaines échéances.
CREATE TABLE IF NOT EXISTS schedule (
    -- Nom unique de l’échéance : next_common ou next_individual.
    name TEXT PRIMARY KEY,
    -- Timestamp Unix en secondes de la prochaine exécution.
    value INTEGER NOT NULL
);

-- Index des requêtes les plus utilisées (création sans effacer les données).
-- Accélérer la recherche du dernier événement ou du fil d’une action.
CREATE INDEX IF NOT EXISTS idx_events_stock_id ON events(stock_id,id);
-- Accélérer les lectures d’historique par action.
CREATE INDEX IF NOT EXISTS idx_prices_stock_id ON prices(stock_id,id);
-- Accélérer l’historique des ordres d’un joueur.
CREATE INDEX IF NOT EXISTS idx_trades_user_id ON trades(user_id,id);
-- Accélérer la recherche des détenteurs, notamment lors d’une suppression.
CREATE INDEX IF NOT EXISTS idx_holdings_stock ON holdings(stock_id);
