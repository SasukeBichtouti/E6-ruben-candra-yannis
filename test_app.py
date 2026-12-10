import os, tempfile, unittest
os.environ['CLASSMARKET_DB'] = os.path.join(tempfile.mkdtemp(), 'test.db')
import market, simulator
from app import app

class AppTest(unittest.TestCase):
    def setUp(self):
        app.test_cli_runner().invoke(args=['init-db'])
        self.db = market.connect(app.config['DATABASE'])
    def tearDown(self):
        simulator.configure(self.db, False, 60, 180); self.db.close()
    def test_auto_event_respects_delay(self):
        self.assertIsNone(simulator.tick(self.db, now=1000))
        simulator.configure(self.db, True, 60, 60)
        self.assertTrue(simulator.tick(self.db, now=1000))
        self.assertIsNone(simulator.tick(self.db, now=1059))
        self.assertTrue(simulator.tick(self.db, now=1060))
    def test_disclaimer_and_labels(self):
        c = app.test_client()
        c.get('/login')
        with c.session_transaction() as s: token = s['csrf']
        c.post('/login', data={'csrf': token, 'username': 'admin', 'password': 'admin1234'})
        for url in ['/', '/marche', '/action/1', '/informations', '/portefeuille', '/admin', '/absente']:
            self.assertIn('Site de fiction', c.get(url).get_data(as_text=True), url)
        for row in self.db.execute('SELECT label FROM event_types'):
            self.assertNotIn('fict', row['label'])
if __name__ == '__main__': unittest.main()
