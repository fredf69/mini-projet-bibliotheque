# Projet Bibliothèque

## Contexte
API REST de gestion de bibliothèque : livres, adhérents, emprunts.
Python 3.11, FastAPI, SQLite (module standard sqlite3), pytest.
Spécification : docs/exigences.md. Conception : docs/conception.md.
Les règles de gestion RG1 à RG11 de ces documents font foi.

## Commandes
- Installer : pip install -r requirements.txt
- Tester : python -m pytest -q (toujours depuis la racine du dépôt)
- Lancer : uvicorn --app-dir src bibliotheque.main:app --reload

## Architecture
Trois couches : routers (HTTP) -> services (règles de gestion) -> db (SQL).
- Aucune règle de gestion dans un router.
- Aucun SQL en dehors de db.py et des services.
- Un router ne parle jamais directement à la base.

## Règles de code
- Annotations de types sur toutes les fonctions ; fonctions courtes.
- Noms de code en anglais ; messages d'erreur renvoyés à l'utilisateur en français.
- Requêtes SQL toujours paramétrées (?) ; jamais de concaténation ni de f-string.
- Identifiants AUTOINCREMENT : jamais réutilisés (RG10).
- Montants en centimes (entiers), jamais en flottants (RG8).
- La date du jour s'obtient uniquement par bibliotheque.clock.today() (RG11).
- Erreurs HTTP : 404 ressource inconnue, 409 conflit de règle, 422 donnée invalide.
  Aucune erreur 500 provoquable par l'utilisateur.

## Tests
- Chaque comportement a un test. Un bug se corrige par un test qui échoue d'abord.
- Les tests utilisent une base ":memory:" et une date figée.
- Ne jamais affirmer qu'un test passe sans l'avoir lancé.

## Sécurité et limites
- Aucun secret dans le dépôt ; ne jamais committer de fichier *.db.
- Ne pas modifier le dossier .github/ sans demande explicite de l'humain.
- Aucune nouvelle dépendance sans validation de l'humain.
- Ne jamais pousser sur la branche principale ni supprimer de données.

## Façon de travailler
- Une branche par sprint (feat/sprint-N) ; commits petits et décrits.
- Tout compte rendu suit ce format :
  Fait / Fichiers / Preuves (commandes et résultats) / Non fait / Hypothèses / Questions.
- Une incertitude signalée par un agent est transmise telle quelle au suivant.
