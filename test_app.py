import os, tempfile, unittest
try:
    import flask
except ImportError:
    raise unittest.SkipTest('Flask absent : installez requirements.txt pour exécuter les tests HTTP.')
import market
from app import app

class AppTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.old=app.config['DATABASE']; app.config['DATABASE']=os.path.join(self.temp.name,'test.db')
        app.config['TESTING']=True
        result=app.test_cli_runner().invoke(args=['init-db']); self.assertEqual(result.exit_code,0,result.output)
        self.db=market.connect(app.config['DATABASE']); self.c=app.test_client()
    def tearDown(self):
        self.db.close(); app.config['DATABASE']=self.old; self.temp.cleanup()
    def token(self):
        with self.c.session_transaction() as s: return s['csrf']
    def login(self,name='admin',password='admin1234'):
        self.c.get('/login'); self.c.post('/login',data={'csrf':self.token(),'username':name,'password':password},follow_redirects=True)
    def post(self,path,**data): return self.c.post(path,data={'csrf':self.token(),**data},follow_redirects=True)
    def test_pages(self):
        self.login()
        for url in ['/', '/marche', '/action/1', '/informations', '/portefeuille', '/admin', '/absente']:
            r=self.c.get(url); self.assertIn('Site de fiction',r.get_data(as_text=True),url)
            self.assertEqual(r.status_code,404 if url=='/absente' else 200)
        self.assertEqual(self.c.get('/api/pulse').status_code,200)
    def test_admin_reset_delete(self):
        self.login(); self.post('/admin',kind='stock',ticker='TEST',name='Test')
        sid=self.db.execute("SELECT id FROM stocks WHERE ticker='TEST'").fetchone()[0]
        self.post('/admin',kind='delete',stock_id=sid)
        self.assertIsNone(self.db.execute('SELECT id FROM stocks WHERE id=?',(sid,)).fetchone())
        self.post('/admin',kind='common',pair_index=0)
        self.assertEqual(self.db.execute('SELECT count(*) FROM events').fetchone()[0],20)
        self.post('/admin',kind='reset')
        self.assertEqual(self.db.execute('SELECT count(*) FROM events').fetchone()[0],0)
    def test_order_and_security(self):
        self.login('demo','demo1234')
        self.assertEqual(self.c.get('/admin').status_code,403)
        self.assertEqual(self.c.post('/trade/1',data={'side':'BUY','quantity':1}).status_code,400)
        self.post('/trade/1',side='BUY',quantity=2,expected_price=10000)
        self.assertEqual(self.db.execute('SELECT price FROM stocks WHERE id=1').fetchone()[0],10200)
        self.assertEqual(self.db.execute('SELECT title FROM events ORDER BY id DESC').fetchone()[0],'demo a acheté 2 actions')
        self.post('/trade/1',side='SELL',quantity=2,expected_price=10200)
        self.assertEqual(self.db.execute('SELECT count(*) FROM holdings').fetchone()[0],0)

if __name__=='__main__': unittest.main()
