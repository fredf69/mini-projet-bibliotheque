# Conception technique : Sprint 1 et trajectoire

## Références et périmètre

Cette conception découle de `docs/exigences.md` (EX-01 à EX-57), des arbitrages humains 1 à 10 et des choix délégués 5 à 17. Elle intègre les décisions humaines validées. Python 3.15 remplace la version précédemment imposée pour la suite ; l'environnement testé `.venv` est en Python 3.15.3 selon l'humain. FastAPI, SQLite via `sqlite3` et pytest restent imposés ; aucune interface graphique, authentification ou nouvelle dépendance n'est prévue. Les dépendances existantes comprennent aussi uvicorn et httpx. Les instructions de `.github/` restent inchangées.

Le Sprint 1 prépare uniquement le socle technique et son contrôle de santé. Les contrats métier ci-dessous décrivent les sprints suivants : aucune règle de gestion ni aucun endpoint métier ne sont à coder au Sprint 1.

## Architecture et responsabilités

Le chemin est `routers -> services -> db`. Les routers traduisent HTTP et délèguent aux services ; ils ne contiennent ni règle de gestion ni accès direct à la base. Les services valident les règles métier, orchestrent les transactions, utilisent l'horloge et signalent des erreurs de domaine. `db.py` possède connexions, schéma, transactions et requêtes paramétrées. Aucun SQL n'est placé ailleurs que dans `db.py` ou les services ; le choix retenu est de centraliser le SQL dans `db.py`. Les paramètres sont liés avec `?` ; aucune concaténation ni f-string de SQL, y compris pour les filtres. Les combinaisons de filtres utilisent des requêtes statiques paramétrées.

Arborescence cible, à réaliser progressivement :

```text
src/bibliotheque/
  __init__.py
  main.py                 application FastAPI, GET /health et traduction des erreurs
  db.py                   connexions, schéma, transactions et accès aux données
  clock.py                today(), date civile UTC
  schemas.py              contrats stricts de requêtes et réponses
  routers/                adaptation HTTP : books, members, loans, stats
  services/               règles et orchestration : books, members, loans, stats
tests/
  conftest.py             fixtures de base, horloge et client
  test_health.py
  test_books.py, test_members.py, test_loans.py, test_stats.py
```

La structure des modules métier est indicative et peut être adaptée sans changer les responsabilités. `main.py` est le point d'entrée ; `/health` ne consulte pas la base et répond actuellement `200 {"status": "ok"}` ; seul le statut est exigé. La gestion actuelle des erreurs HTTP `404` et `405` renvoie un message en français. Les routes techniques existantes sans filtre (`/health`, `/openapi.json`, `/docs` et `/redoc` lorsqu'elles sont activées) rejettent leurs paramètres de requête inconnus avec `422`. Ce contrôle est limité aux routes concernées : il ne doit pas bloquer les paramètres déclarés par de futurs endpoints. Les fonctions sont courtes, annotées et nommées en anglais. La seule lecture de la date courante est dans `bibliotheque.clock.today()` ; les services appellent cette fonction via le module pour faciliter son remplacement en test. Une opération capture une seule date UTC et la transmet à toutes ses vérifications et écritures.

### Livrable exact du Sprint 1

- Créer `src/bibliotheque/__init__.py`, `main.py` avec `GET /health`, `db.py` avec connexion et création du schéma structurel, `clock.py` avec `today()`, et `schemas.py` vide.
- Créer `tests/conftest.py` pour les fixtures de base en mémoire, d'horloge figée et de client, ainsi que `tests/test_health.py` pour le `200` et le corps choisi.
- Tester également l'initialisation du schéma dans le socle de tests, sans implémenter ni tester de règles métier à ce stade. Ne pas ajouter de dépendance ni créer de router ou service métier pour ce sprint.
- La connexion de production est configurable, persistante et extérieure aux fichiers suivis ; le fichier SQLite n'est jamais committé. Activer `PRAGMA foreign_keys = ON` sur chaque connexion et configurer le délai d'attente des verrous.

Le DDL complet ci-dessous est la cible finale : ses `CHECK` métier et ses index d'unicité active codent déjà des règles de gestion. Les installer dès le Sprint 1 serait incompatible avec l'interdiction de coder ces règles pendant ce sprint. Décision validée : créer au Sprint 1 les tables, colonnes, types, clés, valeurs par défaut et index non métier, mais différer les `CHECK` et index uniques métier aux sprints concernés. L'évolution vers le schéma cible devra préserver les données existantes et être testée ; SQLite ne permettant pas d'ajouter directement un `CHECK` à une table existante, une migration transactionnelle vérifiée sera nécessaire. `CREATE ... IF NOT EXISTS` ne constitue pas cette migration. Aucun effacement de données ni réinitialisation ne doit être supposé.

## Schéma SQLite

Les dates sont des chaînes ISO `YYYY-MM-DD` ; les dates calendaires valides sont contrôlées par les services. Le schéma structurel initial est créé par `CREATE ... IF NOT EXISTS`, sans effacer les données ; les migrations ultérieures sont explicites. Les clés étrangères sont restrictives ; aucune suppression physique en cascade n'est prévue. Les contrôles SQL cibles complètent, sans remplacer, la validation stricte des requêtes et les règles transactionnelles. `deleted` vaut 0 pour une ressource active, 1 pour une ressource supprimée logiquement.

```sql
CREATE TABLE IF NOT EXISTS books (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    isbn TEXT NOT NULL CHECK (
        length(replace(isbn, '-', '')) IN (10, 13)
        AND replace(isbn, '-', '') NOT GLOB '*[^0-9]*'
    ),
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    author TEXT NOT NULL CHECK (length(trim(author)) > 0),
    year INTEGER NOT NULL CHECK (year >= 1450),
    copies INTEGER NOT NULL CHECK (copies >= 1),
    deleted INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1))
);

CREATE UNIQUE INDEX IF NOT EXISTS books_active_isbn_unique
    ON books (replace(isbn, '-', '')) WHERE deleted = 0;

CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT COLLATE BINARY NOT NULL CHECK (instr(email, '@') > 0),
    deleted INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1))
);

CREATE UNIQUE INDEX IF NOT EXISTS members_active_email_unique
    ON members (email COLLATE BINARY) WHERE deleted = 0;

CREATE TABLE IF NOT EXISTS loans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE RESTRICT,
    member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE RESTRICT,
    borrowed_on TEXT NOT NULL,
    due_on TEXT NOT NULL,
    returned_on TEXT,
    penalty_cents INTEGER,
    CHECK (
        (returned_on IS NULL AND penalty_cents IS NULL)
        OR (returned_on IS NOT NULL AND penalty_cents IS NOT NULL
            AND penalty_cents BETWEEN 0 AND 1000 AND penalty_cents % 20 = 0)
    )
);

CREATE INDEX IF NOT EXISTS loans_book_open ON loans (book_id, returned_on);
CREATE INDEX IF NOT EXISTS loans_member_open ON loans (member_id, returned_on);
```

L'ISBN original est stocké inchangé ; l'index compare uniquement après retrait des tirets. Le service vérifie que tous les autres caractères sont des chiffres ASCII et que leur nombre vaut 10 ou 13, sans contrôle de clé ni contrainte sur les positions des tirets. Les index partiels libèrent ISBN et e-mail après suppression logique sans supprimer l'historique. La comparaison d'e-mail est exacte, sensible à la casse et aux espaces. `AUTOINCREMENT` protège les identifiants attribués et validés, par table, dans la base existante ; il ne garantit pas ceux d'une base restaurée ou réinitialisée.

Le service retire les espaces aux extrémités du titre et de l'auteur, rejette les résultats vides et vérifie l'année jusqu'à l'année UTC courante. L'e-mail doit seulement contenir `@` ; le nom, même vide, et l'e-mail sont conservés sans normalisation. Les valeurs `year`, `copies`, identifiants et autres entiers persistés doivent tenir dans un entier signé sur 64 bits ; les entiers d'identifiant sont strictement positifs. Les validations d'entrée restent nécessaires car l'affinité SQLite peut convertir des valeurs et `trim` SQL ne couvre pas tous les espaces reconnus par Python.

Les prêts gardent les identifiants et liens vers les lignes supprimées logiquement. Avant retour, `returned_on` et `penalty_cents` sont tous deux `NULL` ; après retour, ils sont tous deux renseignés. Les lignes supprimées ne sont pas réactivées par la réutilisation d'ISBN ou d'e-mail.

## Contrats HTTP

Tous les corps d'entrée attendus sont des objets JSON. Champs obligatoires et aucun champ supplémentaire ; chaînes et entiers sont des types JSON stricts, sans coercition des chaînes, nombres fractionnaires ou booléens en entiers. `PUT` remplace tous les champs modifiables. Les dates renvoyées sont au format `YYYY-MM-DD`. Les listes sont des tableaux JSON complets, sans pagination. Les réponses autres que `204` sont JSON ; `204` est sans corps.

Représentations communes :

```json
{"id": 1, "isbn": "978-1234567890", "title": "Titre", "author": "Auteur", "year": 2026, "copies": 2, "available_copies": 2}
{"id": 1, "name": "Nom", "email": "nom@example.org"}
{"id": 1, "book_id": 1, "member_id": 1, "borrowed_on": "2026-01-20", "due_on": "2026-02-03", "returned_on": null, "penalty_cents": null}
```

| Méthode et route | Corps ou filtres | Succès et réponse | Erreurs principales |
| --- | --- | --- | --- |
| `GET /health` | aucun | `200`, objet de santé | `422` pour paramètre inconnu |
| `POST /books` | `isbn`, `title`, `author`, `year`, `copies` | `201`, livre | `422`, `409` ISBN actif |
| `GET /books` | `q`, `author`, `available` facultatifs | `200`, livres actifs | `422` filtre invalide ou répété |
| `GET /books/{id}` | aucun | `200`, livre actif | `404`, `422` |
| `PUT /books/{id}` | mêmes cinq champs que création | `200`, livre modifié | `404`, `409`, `422` |
| `DELETE /books/{id}` | aucun | `204` | `404`, `409` prêt ouvert, `422` |
| `POST /members` | `name`, `email` | `201`, adhérent | `409` e-mail actif, `422` |
| `GET /members` | aucun | `200`, adhérents actifs | `422` |
| `GET /members/{id}` | aucun | `200`, adhérent actif | `404`, `422` |
| `DELETE /members/{id}` | aucun | `204` | `404`, `409` prêt ouvert, `422` |
| `GET /members/{id}/loans` | aucun | `200`, prêts de l'adhérent actif | `404`, `422` |
| `POST /loans` | `book_id`, `member_id` | `201`, prêt | `404`, `409`, `422` |
| `GET /loans` | `status` facultatif | `200`, prêts | `422` |
| `GET /loans/{id}` | aucun | `200`, prêt | `404`, `422` |
| `POST /loans/{id}/return` | aucun corps requis | `200`, prêt retourné | `404`, `409` déjà rendu, `422` |
| `GET /stats` | aucun | `200`, statistiques ci-dessous | `422` |

Tout paramètre de requête inconnu ou répété est rejeté avec `422`, y compris sur les routes sans filtre. `available` accepte seulement `true` ou `false` ; `status` seulement `open`, `late` ou `returned`. Un identifiant de chemin mal formé, non positif ou hors plage 64 bits donne `422`, de même qu'un corps requis absent ou mal formé. L'adaptation des erreurs de validation du framework doit produire un message français, sans exposer de détails internes.

Les erreurs ont la forme `{"detail": "message en français"}` : `422` pour une entrée invalide, `404` pour une ressource active ou un prêt inconnu, `409` pour un conflit métier ou d'unicité, `503` pour un verrou SQLite persistant sans mutation partielle. L'ordre est validation du chemin, des paramètres et du corps, puis existence, puis règles métier. Pour `POST /loans`, vérifier l'existence active du livre avant celle de l'adhérent, puis les conflits dans l'ordre indisponibilité, limite de trois prêts, retard. Une réduction des exemplaires sous les prêts ouverts retourne exactement `Le nombre d'exemplaires ne peut pas être inférieur au nombre de prêts en cours.` avec `409` ; aucun champ n'est modifié. Les contraintes d'unicité détectées à l'écriture sont aussi traduites en `409` et la transaction est annulée. Les valeurs fournies par l'utilisateur ne doivent pas déclencher de `500` ; les erreurs d'infrastructure ne sont pas présentées comme des conflits métier.

### Recherche, listes et statistiques

`q` cherche une sous-chaîne littérale dans le titre, l'auteur ou l'ISBN original ; `author` cherche une sous-chaîne littérale dans l'auteur. La comparaison respecte casse, accents et espaces ; une chaîne vide correspond à tous les livres. Utiliser une recherche littérale SQLite telle que `instr`, pas `LIKE` dont `%` et `_` seraient des jokers. Les filtres se combinent par ET. `available=true` exige au moins un exemplaire disponible ; `false` exige zéro. Les livres actifs sont triés par identifiant croissant.

`open` comprend tous les prêts non rendus, même en retard ; `late` est le sous-ensemble dont l'échéance est strictement antérieure à aujourd'hui ; `returned` contient les prêts rendus. Sans filtre, tous sont renvoyés. Les listes de prêts et d'adhérents actifs sont triées par identifiant croissant. Les prêts restent visibles par `/loans` après suppression logique de leurs ressources, mais `/members/{id}/loans` exige un adhérent actif.

`GET /stats` retourne :

```json
{"open_loans": 1, "late_loans": 1, "most_borrowed_books": [{"book_id": 1, "title": "Titre", "loan_count": 2}]}
```

Les comptes portent sur les prêts actuellement ouverts et actuellement en retard. Le classement couvre tous les livres ayant au moins un prêt dans l'historique, y compris les livres supprimés ; il est trié par nombre décroissant puis identifiant croissant, sans limite. Le titre est celui conservé à la consultation ou à la suppression, pas un instantané au moment du prêt. Une base vide donne les deux comptes à zéro et un tableau vide.

## Transactions et règles de gestion

La disponibilité est calculée comme `copies - nombre de prêts dont returned_on est NULL`, jamais stockée comme seconde source de vérité. Les lectures qui combinent plusieurs requêtes utilisent un instantané transactionnel cohérent. Un prêt est dû 14 jours calendaires après l'emprunt. Plusieurs prêts simultanés du même livre au même adhérent sont autorisés sous réserve des limites. Le retour calcule une fois `min(1000, 20 * max(0, jours entre échéance et retour))` en centimes entiers ; une nouvelle lecture ne recalcule rien.

Chaque création de prêt, retour, suppression logique et modification de livre ouvre une transaction d'écriture `BEGIN IMMEDIATE` avant les lectures d'existence, de disponibilité et de règles, puis effectue l'écriture et `COMMIT`, ou `ROLLBACK` intégral en cas d'erreur. La création et la modification soumises à unicité utilisent également une transaction et les index sont l'arbitre final en concurrence. Ainsi le contrôle d'exemplaires, de limite et de retard, la suppression et la réduction d'exemplaires ne peuvent pas être intercalés entre vérification et écriture. L'existence est vérifiée dans la même transaction que la mutation ; une tentative sur une ressource logiquement supprimée répond `404`.

Chaque requête concurrente dispose de sa connexion ; celles-ci ne sont pas partagées simultanément entre threads. Configurer `busy_timeout` et gérer explicitement les verrous transitoires avec une nouvelle tentative bornée de la transaction entière. Après attente, un concurrent qui acquiert le verrou relit l'état et renvoie le `409` métier approprié si le dernier exemplaire ou la dernière place a été pris. Un verrou d'infrastructure persistant ne doit pas être maquillé en `409` : la décision validée impose une réponse de service temporairement indisponible `503` en français, sans mutation partielle. Tester aussi les codes SQLite de verrouillage propres à la mémoire partagée ; ne jamais attendre avec une transaction partiellement ouverte.

## Stratégie de vérification

La commande de référence future est `python -m pytest -q` depuis la racine. Les tests de comportement utilisent pytest, le client FastAPI, une base SQLite en mémoire isolée et `clock.today()` figée. Pour les tests nécessitant plusieurs connexions, utiliser une URI SQLite de mémoire partagée `file::memory:?cache=shared`, avec `uri=True`, une connexion gardienne ouverte et des connexions distinctes ; isoler chaque test et activer les clés étrangères partout. Tester séparément les particularités de verrouillage de cette configuration. Ne pas affirmer qu'une suite passe sans l'avoir exécutée. Pour chaque changement futur, écrire d'abord le test qui échoue pour la bonne raison ; vérifier également l'absence de mutation après erreur et les messages français.

| Règle | Cas minimaux à automatiser |
| --- | --- |
| RG1 | 10 et 13 chiffres, tirets arbitraires et ISBN original ; 9, 11, 12, 14 chiffres, espace, lettre, caractères spéciaux ; absence de contrôle de clé ; doublons normalisés en création et modification, réutilisation après suppression. |
| RG2 | Titre et auteur absents, vides ou espaces, espaces extrêmes retirés ; années 1449, 1450, année UTC figée, suivante, absente, chaîne, fraction et booléen ; modification sans mutation sur erreur. |
| RG3 | Exemplaires absents, zéro, négatifs, fraction, chaîne, booléen, un ; disponibilité après prêts et retour ; réduction sous les prêts ouverts `409` exact et sans mutation, égalité acceptée. |
| RG4 | Nom vide accepté, absent ou non textuel rejeté ; e-mail sans `@`, présence de `@`, conservation exacte ; doublons actifs, variantes de casse et d'espaces, réutilisation après suppression. |
| RG5 | Échéance à 14 jours, changement de mois et d'année ; à échéance et lendemain ; filtres ouvert, en retard et rendu. |
| RG6 | Troisième prêt accepté, quatrième refusé sans mutation ; deux prêts du même livre autorisés avec disponibilité suffisante. |
| RG7 | Indisponibilité, plafond, retard strict ; à l'échéance autorisé ; conflits simultanés et ordre de priorité ; aucune création en cas de refus. |
| RG8 | Retour anticipé, à échéance, puis retards de 1, 49, 50 et 51 jours : 0, 0, 20, 980, 1000, 1000 centimes ; double retour refusé ; montant et date immuables après changement d'horloge. |
| RG9 | Suppression sans prêt, avec prêt ouvert refusée, et après retour acceptée ; lecture active `404`, listes excluant les supprimés, prêt et statistiques conservés, emprunt ultérieur `404`. |
| RG10 | Inspection des trois `AUTOINCREMENT`, identifiants distincts après suppression et recréation, indépendance des tables et persistance sur la même base existante. |
| RG11 | Horloge figée pilotant année, échéance, retard et retour ; revue de l'unique accès à la date courante. |

Compléter la matrice des EX-01 à EX-57 au fil des sprints, notamment : tous les endpoints et types stricts ; priorité `422` puis `404` puis `409` ; livre absent avant adhérent absent ; corps invalide sur identifiant inconnu ; champs supplémentaires, JSON mal formé ou absent, identifiants et entiers hors 64 bits ; filtres inconnus, invalides et répétés ; recherche littérale avec `%`, `_`, casse, accents et espaces ; intersections et ordres déterministes ; listes vides et complètes ; statistiques, égalités et historique ; tentative d'injection traitée comme donnée ; schéma, clés étrangères, index, réponses JSON et `204` vide ; verrou persistant `503` et migrations préservant les données. Vérifier les contraintes architecturales et l'absence de secrets et de fichiers `*.db` suivis par revue documentaire et du code.

Pour la concurrence, lancer deux requêtes sur des connexions distinctes, synchronisées avant l'entrée en transaction : dernier exemplaire, puis dernière place de l'adhérent. Pour chaque scénario, attendre les deux réponses et vérifier exactement un `201`, un `409`, aucun dépassement et les données persistées. Couvrir aussi suppression contre emprunt, réduction contre emprunt, deux retours et deux créations au même ISBN ou e-mail ; vérifier atomicité, résultat cohérent et absence de mutation partielle. Ajouter un scénario de verrou prolongé pour distinguer `503` d'un conflit métier. Les essais de concurrence doivent pouvoir reproduire les entrelacements, sans supposer qu'un simple lancement de threads suffit.

Limite de vérification : une vraie base `:memory:` disparaît à la fermeture de sa dernière connexion et ne survit pas à un redémarrage de processus. Une connexion gardienne permet de tester une reconstruction de l'application sur la même base mémoire, pas une persistance après redémarrage complet. Pour démontrer aussi EX-38 après redémarrage réel, un test d'intégration futur distinct sur un fichier SQLite temporaire isolé est explicitement autorisé, sans toucher aux données existantes ni committer ce fichier. Cette autorisation déroge à la consigne générale « les tests utilisent une base `:memory:` », sans modifier les instructions de `.github/` ; les tests métier continuent à utiliser une base mémoire et une date figée. Aucune base réelle ne doit être supprimée ou réinitialisée dans le cadre du travail.

## Découpage et dépendances

1. **Sprint 1, socle** : livrables explicités ci-dessus, schéma structurel, horloge, santé et fixtures ; aucun métier. Les contraintes SQL métier sont différées aux sprints concernés par des migrations préservant les données.
2. **Sprint 2, livres** : contrats stricts, erreurs communes, création/lecture/liste/modification/suppression logiques, RG1 à RG3 et RG10 applicables ; disponibilité initiale et garde de réduction prêtes pour les prêts. Dépend du socle.
3. **Sprint 3, adhérents** : création, lecture, liste, suppression logique ; RG4, RG9 et RG10 applicables, unicité active et réutilisation. Dépend du socle et réutilise la gestion d'erreurs du sprint 2.
4. **Sprint 4, emprunts** : création, lecture, listes et prêts par adhérent ; RG3, RG5 à RG7, RG9 et RG11, transactions et concurrence. Dépend des livres et adhérents ; finalise et teste leurs gardes en présence de prêts.
5. **Sprint 5, retours** : retour, calcul et persistance RG8, double retour, libération des exemplaires ; tests d'historique après suppressions et courses retour/suppression. Dépend du sprint 4.
6. **Sprint 6, recherche** : filtres combinés, disponibilité, recherche littérale et ordre ; tests exhaustifs des paramètres et de leur interaction avec les prêts. Dépend des sprints 2, 4 et 5.
7. **Sprint 7, statistiques et consolidation** : statistiques sur historique, classement, tests transverses EX-01 à EX-57, concurrence, robustesse, revue sécurité et architecture. Dépend des sprints précédents. À chaque sprint, tests ciblés puis suite complète, sans nouvelle dépendance non approuvée.

Les sprints 2 et 3 ne peuvent tester les gardes RG9 face à de vrais prêts via l'API avant le sprint 4 ; ces cas sont explicitement achevés à ce dernier. Les opérations de lecture de prêts nécessaires aux tests des retours sont livrées avant le sprint 5.

## Choix écartés et limites

- Suppression physique ou anonymisation automatique : écartées dans le choix délégué 9 car elles effacent ou modifient l'historique conservé. La conservation nominative par suppression logique est validée ; les données personnelles et les prêts restent en base, sans durée de conservation ni purge définie. Les éventuelles contraintes légales non fournies restent non évaluées, sans obligation supplémentaire supposée.
- Unicité globale sans index partiel : écartée car elle empêche la réutilisation après suppression ; colonne d'ISBN normalisé supplémentaire écartée au profit de l'index d'expression pour éviter une seconde valeur à synchroniser.
- Disponibilité stockée ou vérification hors transaction : écartées car une course pourrait dépasser le stock ou la limite. Pagination, contrôle de clé ISBN, normalisation d'e-mail et dépendance de validation d'e-mail : écartés car non demandés ou contraires aux arbitrages.
- Les limites physiques de SQLite, de Python et du serveur empêchent de promettre une capacité réellement illimitée et une disponibilité absolue face à l'épuisement des ressources. Aucun plafond métier supplémentaire ni troncature silencieuse n'est introduit ; les limites techniques et la traduction des erreurs doivent être examinées à l'implémentation.
- La portée de RG10 est limitée à chaque table de la base existante, y compris après redémarrage. Une restauration ancienne ou une réinitialisation ne garantit pas la non-réutilisation des identifiants attribués auparavant.
- L'énoncé initial fourni en conversation n'impose pas de règles supplémentaires de conservation ni de restauration. Les instructions du mode master concernent l'orchestration et n'ajoutent pas de règles métier sur ces sujets. La suppression de données dans le cadre du travail reste interdite ; ISBN et e-mail peuvent être réutilisés après suppression logique de leur ressource.