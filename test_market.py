# unittest fournit les cas de test et les assertions automatisées.
import unittest
# random permet de choisir des graines fixes pour reproduire les tirages.
import random
# Importer le moteur métier réel, et non une copie de ses calculs.
import market
# Importer le simulateur qui produit les événements.
import simulator

# Tests métier : vérifier SQLite et les règles de marché indépendamment de Flask.
class MarketTest(unittest.TestCase):

    # Chaque test commence avec une base neuve, initialisée en mémoire.
    def setUp(self):
        # :memory: crée une base temporaire propre à la connexion ; market.init crée les tables et le
        # catalogue.
        self.db = market.connect(':memory:')
        market.init(self.db)
        # Insérer un joueur minimal puis valider. Le faux hash x n’est jamais utilisé pour une
        # authentification HTTP.
        self.db.execute("INSERT INTO users(username,password_hash,role) VALUES('test','x','player')")
        self.db.commit()

    # Fermer la connexion après chaque test ; la base mémoire disparaît.
    def tearDown(self):
        self.db.close()

    # Utilitaire : récupérer le cours entier d’une action (id=1 par défaut).
    def price(self, sid=1):
        return self.db.execute('SELECT price FROM stocks WHERE id=?', (sid,)).fetchone()[0]

    # Utilitaire : retrouver l’identifiant d’un type par son libellé.
    def event_type(self, label):
        return self.db.execute('SELECT id FROM event_types WHERE label=?', (label,)).fetchone()[0]

    # Tester le parcours complet achat -> événement -> vente et son résultat financier.
    def test_buy_event_sell(self):
        # Acheter cinq actions à partir du cours initial.
        market.trade(self.db, 1, 1, 'BUY', 5)
        # Le prix d’exécution est 105 unités après +5 %.
        self.assertEqual(self.price(), 10500)
        # Le solde passe de 1 000 à 475 unités (5 × 105 dépensées).
        self.assertEqual(market.portfolio(self.db, 1)[0], 47500)
        # Appliquer +20 % manuellement : le cours devient 126 unités.
        self.assertEqual(
            market.apply_event(self.db, 1, self.event_type('Contrôle réussi'), 'Scenario', 20),
            12600
        )
        # Le capital total inclut le solde et les cinq actions valorisées à 126.
        self.assertEqual(market.portfolio(self.db, 1)[3], 110500)
        # Revendre les cinq actions : impact -5 %.
        market.trade(self.db, 1, 1, 'SELL', 5)
        # Le nouveau cours est 119,70 unités.
        self.assertEqual(self.price(), 11970)
        # Le solde final vaut 1 073,50 unités.
        self.assertEqual(market.portfolio(self.db, 1)[0], 107350)
        # Le gain réalisé vaut 73,50 unités (7 350 centièmes).
        self.assertEqual(self.db.execute('SELECT realized FROM trades ORDER BY id DESC').fetchone()[0], 7350)
        # L’actualité doit afficher le nom du joueur et la quantité vendue.
        self.assertEqual(
            self.db.execute('SELECT title FROM events ORDER BY id DESC').fetchone()[0],
            'test a vendu 5 actions'
        )

    # Vérifier que les ordres invalides ne modifient aucune donnée.
    def test_reject(self):
        # Cas : manque de solde, dépassement du maximum, vente sans position, quantité nulle/négative, sens
        # invalide.
        for side, qty in [('BUY', 10), ('BUY', 11), ('SELL', 1), ('BUY', 0), ('BUY', -2), ('x', 1)]:
            # Chaque tentative doit lever ValueError ; assertRaises échoue sinon.
            with self.assertRaises(ValueError):
                market.trade(self.db, 1, 1, side, qty)
        # Le capital initial doit rester intact.
        self.assertEqual(market.portfolio(self.db, 1)[3], 100000)
        # Aucune transaction ne doit avoir été enregistrée.
        self.assertEqual(self.db.execute('SELECT count(*) FROM trades').fetchone()[0], 0)
        # Aucun événement ne doit avoir été enregistré non plus.
        self.assertEqual(self.db.execute('SELECT count(*) FROM events').fetchone()[0], 0)

    # Tester le coût moyen pondéré et la vente partielle, avec arrondis en centièmes.
    def test_weighted_average_and_partial_sale(self):
        # Premier achat : deux titres à 102 unités chacun.
        market.trade(self.db, 1, 1, 'BUY', 2)
        # Événement manuel : +20 %, cours de 122,40.
        market.apply_event(self.db, 1, self.event_type('Contrôle réussi'), 'Scenario', 20)
        # Deuxième achat : deux titres à 124,85 après arrondi.
        market.trade(self.db, 1, 1, 'BUY', 2)
        # Vendre un titre au cours de 123,60 après arrondi.
        market.trade(self.db, 1, 1, 'SELL', 1)
        # Lire la première position du portefeuille.
        h = market.portfolio(self.db, 1)[1][0]
        # Il reste trois titres pour un coût d’acquisition total de 340,28 unités.
        self.assertEqual((h['quantity'], h['cost']), (3, 34028))
        # Le gain réalisé attendu est 10,18 unités.
        self.assertEqual(self.db.execute('SELECT realized FROM trades ORDER BY id DESC').fetchone()[0], 1018)

    # Vérifier les limites inférieure et supérieure des cours.
    def test_floor_ceiling(self):
        # Récupérer un type d’événement valide (l’impact manuel peut remplacer son coefficient).
        t = self.event_type('Contrôle difficile')
        # Appliquer plusieurs baisses de 25 % pour atteindre le plancher.
        for _ in range(25):
            market.apply_event(self.db, 1, t, 'Scenario', -25)
        # Le prix ne doit pas descendre sous 1 unité.
        self.assertEqual(self.price(), 100)
        # Appliquer plusieurs hausses de 25 % pour atteindre le plafond.
        for _ in range(60):
            market.apply_event(self.db, 1, t, 'Scenario', 25)
        # Le prix ne doit pas dépasser 1 000 unités.
        self.assertEqual(self.price(), 100000)

    # Vérifier l’isolation des portefeuilles entre deux comptes.
    def test_isolation(self):
        # Créer un second utilisateur dans la même base.
        self.db.execute("INSERT INTO users(username,password_hash,role) VALUES('other','x','player')")
        self.db.commit()
        # Le premier joueur achète une action.
        market.trade(self.db, 1, 1, 'BUY', 1)
        # Le capital du second joueur reste inchangé.
        self.assertEqual(market.portfolio(self.db, 2)[3], 100000)
        # Le second joueur ne détient aucune position.
        self.assertEqual(len(market.portfolio(self.db, 2)[1]), 0)

    # Vérifier qu’un achat suivi immédiatement d’une vente ne crée pas de profit sur ces cas.
    def test_no_roundtrip_profit(self):
        # Tester trois tailles d’ordre différentes.
        for q in (1, 5, 8):
            # Repartir à zéro avant chaque scénario.
            market.reset_market(self.db)
            # Acheter q actions, avec leur impact positif.
            market.trade(self.db, 1, 1, 'BUY', q)
            # Revendre q actions, avec leur impact négatif.
            market.trade(self.db, 1, 1, 'SELL', q)
            # Le solde final est inférieur au solde initial pour les cas testés.
            self.assertLess(market.portfolio(self.db, 1)[0], 100000)

    # Vérifier le refus d’un ordre utilisant un cours devenu obsolète.
    def test_stale_price(self):
        # Premier achat valide à partir du cours de 100 unités.
        market.trade(self.db, 1, 1, 'BUY', 1, 10000)
        # Le deuxième ordre annonce toujours l’ancien prix : il doit être refusé.
        with self.assertRaises(ValueError):
            market.trade(self.db, 1, 1, 'BUY', 1, 10000)
        # Le cours reste à 101 unités (seul le premier ordre l’a modifié).
        self.assertEqual(self.price(), 10100)

    # Tester la réinitialisation de la partie.
    def test_reset(self):
        # Créer une position et activer la simulation avant le reset.
        market.trade(self.db, 1, 1, 'BUY', 2)
        simulator.configure(self.db, True, 10, 10, 10, 10)
        # Exécuter la réinitialisation complète.
        market.reset_market(self.db)
        # Le capital revient au solde initial.
        self.assertEqual(market.portfolio(self.db, 1)[3], 100000)
        # Parcourir les tables qui doivent être vides après le reset.
        for table in ('holdings', 'events', 'trades', 'schedule'):
            # Vérifier le nombre de lignes pour chaque table.
            self.assertEqual(self.db.execute('SELECT COUNT(*) FROM ' + table).fetchone()[0], 0)
        # Vérifier le cours de départ rétabli.
        self.assertEqual(self.db.execute('SELECT DISTINCT price FROM stocks').fetchall()[0][0], 10000)
        # Vérifier qu’un relevé initial existe pour chacune des 20 actions.
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM prices').fetchone()[0], 20)
        # Vérifier que le simulateur a été désactivé.
        self.assertEqual(self.db.execute('SELECT enabled FROM sim').fetchone()[0], 0)

    # Tester la suppression d’une action et le remboursement des positions.
    def test_delete_stock(self):
        # Acheter deux titres avant la suppression.
        market.trade(self.db, 1, 1, 'BUY', 2)
        # Mémoriser le capital total valorisé avant liquidation.
        value = market.portfolio(self.db, 1)[3]
        # Supprimer l’action 1, ce qui liquide sa position.
        market.delete_stock(self.db, 1)
        # Tout le capital doit maintenant être disponible en espèces fictives.
        self.assertEqual(market.portfolio(self.db, 1)[0], value)
        # Parcourir les tables dépendantes de l’action supprimée.
        for table in ('holdings', 'trades', 'events', 'prices'):
            # Vérifier qu’aucune ligne liée à cette action ne subsiste.
            self.assertEqual(
                self.db.execute('SELECT COUNT(*) FROM ' + table + ' WHERE stock_id=1').fetchone()[0],
                0
            )
        # Relancer l’initialisation : la migration ne doit pas recréer une action supprimée après mise à
        # jour.
        market.init(self.db)
        # Vérifier que l’identifiant 1 reste absent.
        self.assertIsNone(self.db.execute('SELECT id FROM stocks WHERE id=1').fetchone())

    # Simuler une ancienne base pour tester la migration vers la version 12.
    def test_migration(self):
        # Forcer la version SQLite à 0.
        self.db.execute('PRAGMA user_version=0')
        # Insérer deux actions de test destinées à être retirées.
        self.db.execute("INSERT INTO stocks(ticker,name,price) VALUES('RURU','ruben ruru',10000),('NSM','nsm prout',10000)")
        # Remettre un ancien coefficient trop élevé.
        self.db.execute("UPDATE event_types SET impact=20 WHERE label='Projet E5/E6 réussi'")
        # Valider l’état hérité puis déclencher la migration.
        self.db.commit()
        market.init(self.db)
        # Le catalogue doit revenir à 20 actions.
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM stocks').fetchone()[0], 20)
        # L’action RUBEN normale doit être conservée.
        self.assertIsNotNone(self.db.execute("SELECT id FROM stocks WHERE ticker='RUBEN'").fetchone())
        # Le coefficient E5/E6 réussi doit être ramené à 5.
        self.assertEqual(
            self.db.execute("SELECT impact FROM event_types WHERE label='Projet E5/E6 réussi'").fetchone()[0],
            5
        )

    # Vérifier les limites d’un impact manuel.
    def test_manual_validation(self):
        # Tester un entier trop bas, trop haut et un nombre flottant.
        for impact in (-100, 26, 2.5):
            # Chaque impact invalide doit lever ValueError.
            with self.assertRaises(ValueError):
                market.apply_event(self.db, 1, self.event_type('Contrôle réussi'), 'x', impact)
        # Interdire également un événement manuel de type achat réservé au moteur.
        with self.assertRaises(ValueError):
            market.apply_event(self.db, 1, self.event_type(market.TRADE_TYPES['BUY']), 'x', 1)
        # Le prix initial ne doit pas avoir changé.
        self.assertEqual(self.price(), 10000)

    # Vérifier que les résultats d’une épreuve commune sont tirés individuellement.
    def test_common_independent(self):
        # La graine 42 donne une suite reproductible de résultats.
        simulator.common_school(self.db, 0, rng=random.Random(42))
        # Lire les impacts effectivement enregistrés.
        rows = self.db.execute('SELECT impact FROM events').fetchall()
        # Une épreuve commune sur 20 actions doit enregistrer 20 événements.
        self.assertEqual(len(rows), 20)
        # Pour cette graine, vérifier au moins une hausse et une baisse (pas une obligation à chaque épreuve
        # réelle).
        self.assertTrue(any((r[0] > 0 for r in rows)))
        self.assertTrue(any((r[0] < 0 for r in rows)))

    # Tester les deux systèmes séparés (commun / individuel), chacun avec son propre min/max.
    def test_two_systems_separate_delays(self):
        n_stocks = self.db.execute('SELECT COUNT(*) FROM stocks').fetchone()[0]
        # Commun : 10 s ; individuel : 30 s.
        simulator.configure(self.db, True, 10, 10, 30, 30)
        # t=1000 : les deux systèmes partent ; commun = une épreuve par action, individuel = un événement.
        res = simulator.tick(self.db, now=1000, rng=random.Random(1))
        self.assertEqual(len(res), n_stocks + 1)
        # t=1009 : rien.
        self.assertIsNone(simulator.tick(self.db, now=1009))
        # t=1010 : seul le commun revient (une épreuve pour toutes les actions).
        res = simulator.tick(self.db, now=1010, rng=random.Random(2))
        self.assertEqual(len(res), n_stocks)
        # t=1030 : l’individuel revient (un seul événement) et le commun aussi (échéance 1020 dépassée).
        res = simulator.tick(self.db, now=1030, rng=random.Random(3))
        self.assertEqual(len(res), n_stocks + 1)

    # Les délais invalides de l’un ou l’autre système sont refusés.
    def test_configure_validation(self):
        with self.assertRaises(ValueError):
            simulator.configure(self.db, True, 5, 10, 10, 10)
        with self.assertRaises(ValueError):
            simulator.configure(self.db, True, 10, 10, 50, 20)
        with self.assertRaises(ValueError):
            simulator.configure(self.db, True, 10, 10, 10, 90000)

    # La migration 1.2 -> 1.3 reprend les anciens délais (commun = min/max, individuel = 2×min à 4×max).
    def test_migration_from_v12_sim_table(self):
        self.db.execute('ALTER TABLE sim RENAME TO sim_new')
        self.db.execute('CREATE TABLE sim(id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL DEFAULT 0, '
                        'min_s INTEGER NOT NULL DEFAULT 60, max_s INTEGER NOT NULL DEFAULT 180, next_run INTEGER NOT NULL DEFAULT 0)')
        self.db.execute('INSERT INTO sim(id,min_s,max_s) VALUES(1,30,90)')
        self.db.execute('DROP TABLE sim_new')
        self.db.execute('PRAGMA user_version=12')
        self.db.commit()
        market.init(self.db)
        r = self.db.execute('SELECT * FROM sim').fetchone()
        self.assertEqual((r['common_min_s'], r['common_max_s'], r['indiv_min_s'], r['indiv_max_s']), (30, 90, 60, 360))
        self.assertEqual(self.db.execute('PRAGMA user_version').fetchone()[0], 13)

    # Test de stabilité sur une longue suite de cycles reproductibles.
    def test_long_simulation(self):
        # Créer un générateur à graine fixe et activer le simulateur.
        rng = random.Random(81)
        simulator.configure(self.db, True, 10, 10, 10, 10)
        # Appeler 2 000 fois tick, avec un temps simulé avançant de dix secondes à chaque itération.
        for i in range(2000):
            simulator.tick(self.db, now=i * 10, rng=rng)
        # Récupérer tous les cours historiques.
        values = [r[0] for r in self.db.execute('SELECT price FROM prices')]
        # Chaque cours doit respecter les bornes 1 à 1 000 unités.
        self.assertTrue(all((100 <= p <= 100000 for p in values)))
        # Joindre événements et types pour récupérer l’ensemble des libellés apparus.
        labels = {r[0] for r in self.db.execute('SELECT DISTINCT t.label FROM events e JOIN event_types t ON t.id=e.type_id')}
        # Tous les types personnels doivent apparaître au moins une fois avec cette graine.
        self.assertTrue(set(simulator.PERSONAL) <= labels)
        # Vérifier l’existence d’au moins une baisse effective.
        self.assertTrue(self.db.execute('SELECT 1 FROM events WHERE new_price<old_price').fetchone())
        # Vérifier l’existence d’au moins une hausse effective.
        self.assertTrue(self.db.execute('SELECT 1 FROM events WHERE new_price>old_price').fetchone())
        # Vérifier qu’aucun événement réservé aux ordres n’a été produit automatiquement.
        self.assertFalse(labels & set(market.TRADE_TYPES.values()))
# Lancer les tests de ce fichier si exécuté directement.
if __name__ == '__main__':
    unittest.main()
