import unittest
import market

class MarketTest(unittest.TestCase):
    def setUp(self):
        self.db=market.connect(':memory:'); market.init(self.db)
        self.db.execute("INSERT INTO users(username,password_hash,role) VALUES('test','x','player')");self.db.commit()
    def tearDown(self): self.db.close()
    def test_buy_event_sell(self):
        market.trade(self.db,1,1,'BUY',5)
        self.assertEqual(market.portfolio(self.db,1)[0],50000)
        self.assertEqual(market.apply_event(self.db,1,1,'Scenario',20),12000)
        self.assertEqual(market.portfolio(self.db,1)[3],110000)
        market.trade(self.db,1,1,'SELL',5)
        self.assertEqual(market.portfolio(self.db,1)[0],110000)
        self.assertEqual(self.db.execute('SELECT realized FROM trades ORDER BY id DESC').fetchone()[0],10000)
    def test_reject(self):
        for side,qty in [('BUY',11),('SELL',1),('BUY',0),('BUY',-2)]:
            with self.assertRaises(ValueError): market.trade(self.db,1,1,side,qty)
        self.assertEqual(market.portfolio(self.db,1)[3],100000)
        self.assertEqual(self.db.execute('SELECT count(*) FROM trades').fetchone()[0],0)
    def test_weighted_average_and_partial_sale(self):
        market.trade(self.db,1,1,'BUY',2); market.apply_event(self.db,1,1,'Scenario',20);market.trade(self.db,1,1,'BUY',2)
        market.trade(self.db,1,1,'SELL',1)
        h=market.portfolio(self.db,1)[1][0]
        self.assertEqual((h['quantity'],h['cost']),(3,33000))
        self.assertEqual(self.db.execute('SELECT realized FROM trades ORDER BY id DESC').fetchone()[0],1000)
    def test_floor(self):
        for _ in range(5): market.apply_event(self.db,1,1,'Scenario',-90)
        self.assertEqual(self.db.execute('SELECT price FROM stocks WHERE id=1').fetchone()[0],100)
    def test_isolation(self):
        self.db.execute("INSERT INTO users(username,password_hash,role) VALUES('other','x','player')");self.db.commit()
        market.trade(self.db,1,1,'BUY',1)
        self.assertEqual(market.portfolio(self.db,2)[3],100000)
        self.assertEqual(len(market.portfolio(self.db,2)[1]),0)
if __name__=='__main__': unittest.main()
