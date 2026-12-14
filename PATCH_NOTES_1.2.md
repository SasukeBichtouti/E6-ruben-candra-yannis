# ClassMarket — Patch notes 1.2

| Demande | Réalisation |
|---|---|
| Réguler le marché | Paires réussite/difficulté, amplitude aléatoire, retour vers 100 ◈, borne 1–1 000 ◈ |
| Reset | Nouvelle partie globale : comptes et catalogue conservés, prix 100 ◈, soldes 1 000 ◈, historique et positions effacés, auto désactivé |
| Suppression | Formulaire admin, liquidation au dernier prix et suppression des historiques associés |
| Deux actions de test | Recherche normalisée du nom et du ticker « ruben ruru » / « nsm prout » à la migration ; le Ruben normal n'est pas supprimé. Les deux tests ne figuraient pas dans le ZIP reçu, mais le mécanisme est testé avec des données créées pour l'occasion |
| Min/max | 1–10 unités par ordre, validation Python et HTML |
| Achat/vente | ±1 % par unité, linéaire et borné, exécution au nouveau cours ; nom du compte et quantité dans le titre |
| Événements scolaires | Épreuve commune ou individuelle ; résultats et intensités tirés séparément |
| Événements personnels | Une échéance indépendante avec tirage pondéré ; mariages, divorces et enfants rares, mais possibles |
| Monnaie | ◈, symbole fictif d'affichage |

## Choix et limites

- Jeu fictif sans paiement, pas un modèle de finance réaliste. Le plafond de 1 000 est un choix pédagogique, pas une contrainte du SQL. Les anciennes actions hors limites doivent être réinitialisées avant de pouvoir être négociées.
- Un achat immédiatement suivi d'une vente identique ne rapporte pas de bénéfice dans les conditions normales ; l'arrondi ou les bornes peuvent conduire à une variation nulle. Cela ne garantit pas l'impossibilité de manipulation entre plusieurs comptes ou ordres de taille variable. Pas de carnet d'ordres ni de liquidité réelle.
- La réinitialisation remet aussi les comptes à 1 000 ◈ pour éviter de conserver des profits de l'ancien marché ; elle est destructive et nécessite confirmation.
- La suppression d'action liquide les positions au dernier cours et supprime aussi les anciens ordres associés. Ce n'est pas un journal financier permanent.
- Les résultats communs sont indépendants : même si un groupe mixte est fréquent, il reste possible que tous réussissent ou échouent par hasard.
- Les scénarios personnels ne modélisent pas un état matrimonial ou familial, ni la santé réelle. Ne pas utiliser les noms ou événements réels des camarades. Les libellés du catalogue existant sont conservés ; l'admin peut remplacer les entrées par des pseudonymes fictifs. L'identifiant de compte est public dans les actualités d'ordre : ne pas y mettre un nom réel.
- Le ZIP reçu ne contenait que six anciennes actions dans la base fournie, mais 20 dans le catalogue Python. Aucune action de test demandée n'y était présente. Le ZIP final exclut la base et les caches Python.
- Les mises à jour de la simulation sont liées aux requêtes HTTP, pas à un planificateur qui fonctionne quand personne n'est connecté. Le délai réel dépend de la fréquence des consultations. Une catégorie peut déclencher au plus une échéance par appel.
- L'administrateur peut publier des variations personnalisées, entre −25 et +25 % ; elles ne sont pas soumises au tirage aléatoire. L'application n'est pas auditée pour une exposition publique.
