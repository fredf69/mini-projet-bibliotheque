---
name: code-review
description: Relire un diff Python et en juger la qualité et la sécurité. À utiliser après une implémentation, avant toute fusion.
---

# Procédure
1. Lis le diff complet, puis les fichiers touchés.
2. Contrôle dans l'ordre : règles de gestion, couches, validation des entrées, SQL paramétré,
   codes d'erreur, secrets, couverture des tests.
3. Classe chaque constat P1, P2 ou P3 et prouve les P1 et P2 par un test ou une reproduction.

# Vérification
Chaque constat cite fichier, ligne et preuve. Le verdict est FUSIONNABLE ou À CORRIGER.
