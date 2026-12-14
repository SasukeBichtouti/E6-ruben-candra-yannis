# Modules de test : système, dossier temporaire et framework unittest de Python.
import os, tempfile, unittest
# Vérifier que Flask est disponible avant d’importer l’application.
try:
    import flask
except ImportError:
    # SkipTest indique que les tests HTTP ne sont pas exécutables sans la dépendance Flask.
    raise unittest.SkipTest('Flask absent : installez requirements.txt pour exécuter les tests HTTP.')
# Le moteur permet de vérifier directement les données SQLite produites par les requêtes.
import market
# Importer l’instance Flask réelle à tester.
from app import app

# Tests d’intégration : simuler des requêtes HTTP sans lancer un serveur externe.
class AppTest(unittest.TestCase):

    # setUp est appelé avant chaque méthode test_ pour créer un environnement indépendant.
    def setUp(self):
        # Créer un dossier temporaire, supprimé ensuite dans tearDown.
        self.temp = tempfile.TemporaryDirectory()
        # Sauvegarder le chemin habituel puis configurer une base jetable : aucune donnée réelle n’est
        # modifiée.
        self.old = app.config['DATABASE']
        app.config['DATABASE'] = os.path.join(self.temp.name, 'test.db')
        # Activer le mode de test de Flask pour faire remonter les exceptions.
        app.config['TESTING'] = True
        # Exécuter la commande init-db avec le client CLI et vérifier que son code de sortie est zéro.
        result = app.test_cli_runner().invoke(args=['init-db'])
        self.assertEqual(result.exit_code, 0, result.output)
        # Ouvrir une connexion de vérification et construire un client HTTP de test.
        self.db = market.connect(app.config['DATABASE'])
        self.c = app.test_client()

    # tearDown est appelé après chaque test pour libérer les ressources.
    def tearDown(self):
        # Fermer la connexion, restaurer le chemin d’origine et supprimer le dossier temporaire.
        self.db.close()
        app.config['DATABASE'] = self.old
        self.temp.cleanup()

    # Récupérer le jeton CSRF de la session du client.
    def token(self):
        # session_transaction donne accès à la session signée du client de test.
        with self.c.session_transaction() as s:
            return s['csrf']

    # Utilitaire de connexion : admin par défaut, mais un compte joueur peut être fourni.
    def login(self, name='admin', password='admin1234'):
        # GET crée le jeton ; POST envoie les identifiants et suit la redirection.
        self.c.get('/login')
        self.c.post(
            '/login',
            data={'csrf': self.token(), 'username': name, 'password': password},
            follow_redirects=True
        )

    # Utilitaire POST qui ajoute automatiquement le jeton CSRF à tous les champs fournis.
    def post(self, path, **data):
        return self.c.post(path, data={'csrf': self.token(), **data}, follow_redirects=True)

    # Vérifier que les différentes pages répondent et que la mention de fiction reste visible.
    def test_pages(self):
        # Se connecter en administrateur pour autoriser toutes les routes testées.
        self.login()
        # Parcourir les pages normales et une URL volontairement inexistante.
        for url in ['/', '/marche', '/action/1', '/informations', '/portefeuille', '/admin', '/absente']:
            # Vérifier la présence de la mention dans le HTML renvoyé ; url est affichée si le test échoue.
            r = self.c.get(url)
            self.assertIn('Site de fiction', r.get_data(as_text=True), url)
            # Attendre 404 pour l’URL absente et 200 pour les autres.
            self.assertEqual(r.status_code, 404 if url == '/absente' else 200)
        # Vérifier aussi que l’API de détection de changement répond normalement.
        self.assertEqual(self.c.get('/api/pulse').status_code, 200)

    # Tester création, suppression, épreuve commune et réinitialisation via l’administration.
    def test_admin_reset_delete(self):
        # Créer une action de test par un formulaire authentifié.
        self.login()
        self.post('/admin', kind='stock', ticker='TEST', name='Test')
        # Récupérer son identifiant directement dans SQLite.
        sid = self.db.execute("SELECT id FROM stocks WHERE ticker='TEST'").fetchone()[0]
        # Envoyer le formulaire de suppression de cette action.
        self.post('/admin', kind='delete', stock_id=sid)
        # Vérifier que l’identifiant n’existe plus en base.
        self.assertIsNone(self.db.execute('SELECT id FROM stocks WHERE id=?', (sid,)).fetchone())
        # Simuler la première paire d’épreuve scolaire commune.
        self.post('/admin', kind='common', pair_index=0)
        # Une épreuve commune doit produire un événement par action : ici 20.
        self.assertEqual(self.db.execute('SELECT count(*) FROM events').fetchone()[0], 20)
        # Réinitialiser la partie via le formulaire réel.
        self.post('/admin', kind='reset')
        # Vérifier que tous les événements ont été supprimés.
        self.assertEqual(self.db.execute('SELECT count(*) FROM events').fetchone()[0], 0)

    # Tester un ordre normal et deux protections HTTP : rôle et CSRF.
    def test_order_and_security(self):
        # Se connecter avec le compte joueur de démonstration.
        self.login('demo', 'demo1234')
        # L’accès direct à /admin doit être refusé avec HTTP 403.
        self.assertEqual(self.c.get('/admin').status_code, 403)
        # Un formulaire d’achat sans jeton CSRF doit être refusé avec HTTP 400.
        self.assertEqual(self.c.post('/trade/1', data={'side': 'BUY', 'quantity': 1}).status_code, 400)
        # Acheter deux actions à partir d’un cours affiché de 100 unités.
        self.post('/trade/1', side='BUY', quantity=2, expected_price=10000)
        # Vérifier que le nouveau cours atteint 102 unités (10 200 centièmes).
        self.assertEqual(self.db.execute('SELECT price FROM stocks WHERE id=1').fetchone()[0], 10200)
        # Contrôler la création du titre d’événement attendu.
        self.assertEqual(
            self.db.execute('SELECT title FROM events ORDER BY id DESC').fetchone()[0],
            'demo a acheté 2 actions'
        )
        # Revendre les deux actions, au cours attendu actualisé.
        self.post('/trade/1', side='SELL', quantity=2, expected_price=10200)
        # La liquidation entière doit supprimer la ligne de holdings.
        self.assertEqual(self.db.execute('SELECT count(*) FROM holdings').fetchone()[0], 0)
# Permet d’exécuter ce fichier seul avec python test_app.py.
if __name__ == '__main__':
    unittest.main()
