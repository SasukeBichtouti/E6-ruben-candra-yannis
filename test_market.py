import unittest
import random
import market
import simulator


class MarketTest(unittest.TestCase):
    def setUp(self):
        self.db=market.connect(':memory:'); market.init(self.db)
        self.db.execute("INSERT INTO users(username,password_hash,role) VALUES('test','x','player')"); self.db.commit()
    def tearDown(self): self.db.close()
    def price(self, sid=1): return self.db.execute('SELECT price FROM stocks WHERE id=?',(sid,)).fetchone()[0]
    def event_type(self,label): return self.db.execute('SELECT id FROM event_types WHERE label=?',(label,)).fetchone()[0]
    def test_buy_event_sell(self):
        market.trade(self.db,1,1,'BUY',5)
        self.assertEqual(self.price(),10500)
        self.assertEqual(market.portfolio(self.db,1)[0],47500)
        self.assertEqual(market.apply_event(self.db,1,self.event_type('Contrôle réussi'),'Scenario',20),12600)
        self.assertEqual(market.portfolio(self.db,1)[3],110500)
        market.trade(self.db,1,1,'SELL',5)
        self.assertEqual(self.price(),11970)
        self.assertEqual(market.portfolio(self.db,1)[0],107350)
        self.assertEqual(self.db.execute('SELECT realized FROM trades ORDER BY id DESC').fetchone()[0],7350)
        self.assertEqual(self.db.execute('SELECT title FROM events ORDER BY id DESC').fetchone()[0],'test a vendu 5 actions')
    def test_reject(self):
        for side,qty in [('BUY',10),('BUY',11),('SELL',1),('BUY',0),('BUY',-2),('x',1)]:
            with self.assertRaises(ValueError): market.trade(self.db,1,1,side,qty)
        self.assertEqual(market.portfolio(self.db,1)[3],100000)
        self.assertEqual(self.db.execute('SELECT count(*) FROM trades').fetchone()[0],0)
        self.assertEqual(self.db.execute('SELECT count(*) FROM events').fetchone()[0],0)
    def test_weighted_average_and_partial_sale(self):
        market.trade(self.db,1,1,'BUY',2) # 102 each
        market.apply_event(self.db,1,self.event_type('Contrôle réussi'),'Scenario',20) # 122.40
        market.trade(self.db,1,1,'BUY',2) # 124.85 each
        market.trade(self.db,1,1,'SELL',1) # 123.60
        h=market.portfolio(self.db,1)[1][0]
        self.assertEqual((h['quantity'],h['cost']),(3,34028))
        self.assertEqual(self.db.execute('SELECT realized FROM trades ORDER BY id DESC').fetchone()[0],1018)
    def test_floor_ceiling(self):
        t=self.event_type('Contrôle difficile')
        for _ in range(25): market.apply_event(self.db,1,t,'Scenario',-25)
        self.assertEqual(self.price(),100)
        for _ in range(60): market.apply_event(self.db,1,t,'Scenario',25)
        self.assertEqual(self.price(),100000)
    def test_isolation(self):
        self.db.execute("INSERT INTO users(username,password_hash,role) VALUES('other','x','player')"); self.db.commit()
        market.trade(self.db,1,1,'BUY',1)
        self.assertEqual(market.portfolio(self.db,2)[3],100000)
        self.assertEqual(len(market.portfolio(self.db,2)[1]),0)
    def test_no_roundtrip_profit(self):
        for q in (1,5,8):
            market.reset_market(self.db)
            market.trade(self.db,1,1,'BUY',q)
            market.trade(self.db,1,1,'SELL',q)
            self.assertLess(market.portfolio(self.db,1)[0],100000)
    def test_stale_price(self):
        market.trade(self.db,1,1,'BUY',1,10000)
        with self.assertRaises(ValueError): market.trade(self.db,1,1,'BUY',1,10000)
        self.assertEqual(self.price(),10100)
    def test_reset(self):
        market.trade(self.db,1,1,'BUY',2); simulator.configure(self.db,True,10,10)
        market.reset_market(self.db)
        self.assertEqual(market.portfolio(self.db,1)[3],100000)
        for table in ('holdings','events','trades','schedule'):
            self.assertEqual(self.db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0],0)
        self.assertEqual(self.db.execute('SELECT DISTINCT price FROM stocks').fetchall()[0][0],10000)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM prices').fetchone()[0],20)
        self.assertEqual(self.db.execute('SELECT enabled FROM sim').fetchone()[0],0)
    def test_delete_stock(self):
        market.trade(self.db,1,1,'BUY',2)
        value=market.portfolio(self.db,1)[3]
        market.delete_stock(self.db,1)
        self.assertEqual(market.portfolio(self.db,1)[0],value)
        for table in ('holdings','trades','events','prices'):
            self.assertEqual(self.db.execute('SELECT COUNT(*) FROM '+table+' WHERE stock_id=1').fetchone()[0],0)
        market.init(self.db)
        self.assertIsNone(self.db.execute('SELECT id FROM stocks WHERE id=1').fetchone())
    def test_migration(self):
        self.db.execute('PRAGMA user_version=0')
        self.db.execute("INSERT INTO stocks(ticker,name,price) VALUES('RURU','ruben ruru',10000),('NSM','nsm prout',10000)")
        self.db.execute("UPDATE event_types SET impact=20 WHERE label='Projet E5/E6 réussi'")
        self.db.commit(); market.init(self.db)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM stocks').fetchone()[0],20)
        self.assertIsNotNone(self.db.execute("SELECT id FROM stocks WHERE ticker='RUBEN'").fetchone())
        self.assertEqual(self.db.execute("SELECT impact FROM event_types WHERE label='Projet E5/E6 réussi'").fetchone()[0],5)
    def test_manual_validation(self):
        for impact in (-100,26,2.5):
            with self.assertRaises(ValueError): market.apply_event(self.db,1,self.event_type('Contrôle réussi'),'x',impact)
        with self.assertRaises(ValueError): market.apply_event(self.db,1,self.event_type(market.TRADE_TYPES['BUY']),'x',1)
        self.assertEqual(self.price(),10000)
    def test_common_independent(self):
        simulator.common_school(self.db,0,rng=random.Random(42))
        rows=self.db.execute('SELECT impact FROM events').fetchall()
        self.assertEqual(len(rows),20)
        self.assertTrue(any(r[0]>0 for r in rows)); self.assertTrue(any(r[0]<0 for r in rows))
    def test_auto_delay_and_categories(self):
        simulator.configure(self.db,True,10,10)
        self.assertTrue(simulator.tick(self.db,now=1000,rng=random.Random(1)))
        self.assertIsNone(simulator.tick(self.db,now=1009))
        self.assertTrue(simulator.tick(self.db,now=1010,rng=random.Random(1)))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM events WHERE title LIKE 'Scénario fictif%' ").fetchone()[0],1)
        self.assertTrue(simulator.tick(self.db,now=1040,rng=random.Random(1)))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM events WHERE title LIKE 'Scénario fictif%' ").fetchone()[0],2)
    def test_long_simulation(self):
        rng=random.Random(81); simulator.configure(self.db,True,10,10)
        for i in range(2000): simulator.tick(self.db,now=i*10,rng=rng)
        values=[r[0] for r in self.db.execute('SELECT price FROM prices')]
        self.assertTrue(all(100<=p<=100000 for p in values))
        labels={r[0] for r in self.db.execute('SELECT DISTINCT t.label FROM events e JOIN event_types t ON t.id=e.type_id')}
        self.assertTrue(set(simulator.PERSONAL)<=labels)
        self.assertTrue(self.db.execute('SELECT 1 FROM events WHERE new_price<old_price').fetchone())
        self.assertTrue(self.db.execute('SELECT 1 FROM events WHERE new_price>old_price').fetchone())
        self.assertFalse(labels & set(market.TRADE_TYPES.values()))

if __name__=='__main__': unittest.main()
