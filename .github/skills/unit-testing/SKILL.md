---
name: unit-testing
description: Écrire et exécuter des tests pytest pour une API FastAPI. À utiliser pour toute modification de comportement, correction de bug ou vérification d'une règle de gestion.
---

# Procédure
1. Un test par règle et par cas limite ; nom qui décrit le comportement attendu.
2. Utilise le client de test FastAPI, une base ":memory:" et la date figée de conftest.py.
3. Paramètre les cas voisins avec pytest.mark.parametrize (par exemple 0, 1, 10, 60 jours).
4. Lance le test avant le code : il doit échouer pour la bonne raison.

# Vérification
La suite complète passe ; aucun test ignoré ; chaque RG du sprint a un test.
