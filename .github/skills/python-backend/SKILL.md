---
name: python-backend
description: Implémenter du code Python FastAPI et SQLite en trois couches. À utiliser pour tout ajout ou modification d'endpoint, de service ou d'accès à la base.
---

# Procédure
1. Place la règle de gestion dans un service, l'accès HTTP dans un router, le SQL dans db ou le service.
2. Valide les entrées avec un modèle Pydantic (422) ; lève HTTPException 404 ou 409 selon le cas.
3. Utilise des requêtes paramétrées et la date de bibliotheque.clock.today().
4. Garde chaque fonction courte et annotée.

# Vérification
Lance python -m pytest -q et rapporte le résultat. Cherche tout SQL construit par f-string ou
concaténation : il ne doit pas y en avoir.
