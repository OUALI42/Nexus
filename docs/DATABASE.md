# Base de données — Nexus

MySQL 8.4 · InnoDB · `utf8mb4` / `utf8mb4_0900_ai_ci` · dates en UTC.
Toutes les clés primaires sont des `BIGINT` auto-incrémentés (`DEFAULT_AUTO_FIELD = BigAutoField`).

## Diagramme entité-relation

```mermaid
erDiagram
    USER ||--|| SUBSCRIPTION : has
    USER ||--|| PROFILE : has
    USER ||--o{ PRIVACY_CONSENT : accepts
    USER ||--o{ EMAIL_VERIFICATION_TOKEN : receives
    PLAN ||--o{ SUBSCRIPTION : "applies to"
    USER ||--o{ SUBJECT : owns
    USER ||--o{ DOCUMENT : owns
    SUBJECT |o--o{ DOCUMENT : classifies
    DOCUMENT ||--o{ CHUNK : "split into"
    USER ||--o{ REVISION_SHEET : owns
    SUBJECT |o--o{ REVISION_SHEET : classifies
    REVISION_SHEET }o--o{ DOCUMENT : "generated from"
    USER ||--o{ QUIZ : owns
    SUBJECT |o--o{ QUIZ : classifies
    QUIZ }o--o{ DOCUMENT : "generated from"
    QUIZ ||--o{ QUESTION : contains
    QUESTION ||--o{ CHOICE : offers
    QUIZ ||--o{ QUIZ_ATTEMPT : "played in"
    USER ||--o{ QUIZ_ATTEMPT : makes
    QUIZ_ATTEMPT ||--o{ ATTEMPT_ANSWER : records
    QUESTION ||--o{ ATTEMPT_ANSWER : "answered by"
    ATTEMPT_ANSWER }o--o{ CHOICE : selects
    USER ||--o{ EVENT : owns
    SUBJECT |o--o{ EVENT : classifies
    EVENT ||--o{ REMINDER : triggers
    USER ||--o{ CONVERSATION : owns
    SUBJECT |o--o{ CONVERSATION : "scoped to"
    CONVERSATION }o--o{ DOCUMENT : "scoped to"
    CONVERSATION ||--o{ MESSAGE : contains
    USER ||--o{ AI_JOB : requests
    AI_JOB |o--o{ REVISION_SHEET : produces
    AI_JOB |o--o{ QUIZ : produces
    AI_JOB |o--o{ MESSAGE : produces
    USER ||--o{ NOTIFICATION : receives

    USER {
        bigint id PK
        varchar email UK
        varchar password
        varchar first_name "optional"
        varchar last_name "optional"
        varchar timezone
        bool is_email_verified
        bool is_active
        bool is_staff
        datetime date_joined
    }
        PROFILE {
        bigint id PK
        bigint user_id FK,UK
        varchar username UK
        varchar track
        datetime onboarding_completed_at
    }
    PRIVACY_CONSENT {
        bigint id PK
        bigint user_id FK
        varchar policy_version
        datetime accepted_at
    }
    EMAIL_VERIFICATION_TOKEN {
        bigint id PK
        bigint user_id FK
        char token_hash UK
        datetime created_at
        datetime expires_at
        datetime used_at
    }
    PLAN {
        bigint id PK
        varchar code UK
        varchar name
        int monthly_price_cents
        bigint storage_quota_bytes
        bigint max_file_size_bytes
        int monthly_ai_credits
        bool is_active
    }
    SUBSCRIPTION {
        bigint id PK
        bigint user_id FK,UK
        bigint plan_id FK
        varchar status
        datetime started_at
        datetime current_period_end
    }
    SUBJECT {
        bigint id PK
        bigint owner_id FK
        varchar name
        char color
        smallint position
    }
    DOCUMENT {
        bigint id PK
        bigint owner_id FK
        bigint subject_id FK
        varchar title
        varchar kind
        varchar file
        varchar original_filename
        varchar mime_type
        bigint size_bytes
        char sha256
        varchar status
        int page_count
        text error_message
    }
    CHUNK {
        bigint id PK
        bigint document_id FK
        int position
        text content
        int token_count
    }
    REVISION_SHEET {
        bigint id PK
        bigint owner_id FK
        bigint subject_id FK
        bigint ai_job_id FK
        varchar title
        longtext content
        varchar source
    }
    QUIZ {
        bigint id PK
        bigint owner_id FK
        bigint subject_id FK
        bigint ai_job_id FK
        varchar title
        varchar difficulty
        varchar source
    }
    QUESTION {
        bigint id PK
        bigint quiz_id FK
        smallint position
        varchar kind
        text statement
        text explanation
    }
    CHOICE {
        bigint id PK
        bigint question_id FK
        smallint position
        varchar label
        bool is_correct
    }
    QUIZ_ATTEMPT {
        bigint id PK
        bigint quiz_id FK
        bigint user_id FK
        decimal score
        smallint max_score
        datetime finished_at
    }
    ATTEMPT_ANSWER {
        bigint id PK
        bigint attempt_id FK
        bigint question_id FK
        decimal points
        bool is_correct
    }
    EVENT {
        bigint id PK
        bigint owner_id FK
        bigint subject_id FK
        varchar title
        varchar kind
        datetime starts_at
        datetime ends_at
        bool all_day
        text description
    }
    REMINDER {
        bigint id PK
        bigint event_id FK
        datetime remind_at
        varchar channel
        datetime sent_at
    }
    CONVERSATION {
        bigint id PK
        bigint owner_id FK
        bigint subject_id FK
        varchar title
    }
    MESSAGE {
        bigint id PK
        bigint conversation_id FK
        bigint ai_job_id FK
        varchar role
        longtext content
        json sources
    }
    AI_JOB {
        bigint id PK
        char public_id UK
        bigint user_id FK
        varchar kind
        varchar status
        smallint cost
        json input
        json result
        text error
        int prompt_tokens
        int completion_tokens
        datetime started_at
        datetime finished_at
    }
    NOTIFICATION {
        bigint id PK
        bigint user_id FK
        varchar kind
        varchar title
        text body
        varchar link
        datetime read_at
    }
```

Toutes les tables métier ont aussi `created_at` et `updated_at` (via un modèle abstrait `TimeStampedModel`), sauf `accounts_privacyconsent` et `accounts_emailverificationtoken`, qui portent leurs propres dates. Ces colonnes ne figurent pas dans le diagramme pour le garder lisible.

## Détail des tables

### `accounts_user`

| Colonne               | Type         | Contraintes                                                        |
| --------------------- | ------------ | ------------------------------------------------------------------ |
| email                 | VARCHAR(254) | UNIQUE, NOT NULL, identifiant de connexion, stocké en minuscules   |
| first_name, last_name | VARCHAR(150) | Facultatifs : non demandés à l'inscription (minimisation, ADR-017) |
| timezone              | VARCHAR(64)  | défaut `Europe/Paris`                                              |
| is_email_verified     | BOOL         | défaut `false`, passe à `true` par la vérification de l'e-mail     |

La filière, présente ici en S1 sous forme de texte libre, a été déplacée dans `accounts_profile` en S4.

### `accounts_profile`

- `user_id` UNIQUE : un profil par utilisateur, créé dans la même transaction que le compte.
- `username` : 3 à 30 caractères (lettres sans accent, chiffres, `.`, `-`, `_`).
  Unicité **insensible à la casse** par un index unique sur `LOWER(username)` : « Ada » et « ada » ne peuvent pas coexister.
- `track` : liste fermée (classes préparatoires, BTS, BUT, licence, master, écoles, autre),
  définie dans `apps/accounts/tracks.py` et exposée par l'API pour le formulaire.
- Le plan n'est pas stocké ici : il est porté par `billing_subscription` (ADR-017).
- `onboarding_completed_at` : NULL tant que l'onboarding n'est pas terminé. Les comptes
  sans profil (créés avant la S4) ne passent pas par l'onboarding.

### `accounts_privacyconsent`

- Une ligne par version de la politique de confidentialité acceptée : preuve RGPD de la version et de la date.
- `UNIQUE (user_id, policy_version)`.
- La version en vigueur est définie dans les settings (`PRIVACY_POLICY_VERSION`).

### `accounts_emailverificationtoken`

- `token_hash` : empreinte SHA-256 du jeton envoyé par e-mail, UNIQUE (donc indexée).
  Le jeton en clair n'est jamais stocké (ADR-016).
- `expires_at` : 24 heures après la création. `used_at` : date d'utilisation, NULL tant que le lien n'a pas servi.
- Un seul jeton non utilisé par utilisateur : en demander un nouveau supprime les précédents.

### `billing_plan` / `billing_subscription`

- `plan.code` UNIQUE (`basic`, `intermediate`, `premium`) ; tarifs en **centimes** (entier, jamais de float pour de l'argent).
- `subscription.user_id` UNIQUE : une souscription par utilisateur, créée automatiquement à l'inscription sur l'offre `basic`.
- `subscription.plan_id` en **PROTECT** : impossible de supprimer une offre encore utilisée.
- `status` ∈ `active`, `canceled`, `expired`.

### `subjects_subject` (casiers)

- `UNIQUE (owner_id, name)` : pas deux matières du même nom pour un utilisateur.
- `color` CHAR(7) au format `#RRGGBB`, validé par `RegexValidator`.
- Index `(owner_id, position)` pour l'ordre d'affichage.

### `documents_document`

- `kind` ∈ `course`, `report_card`, `other`.
- `status` ∈ `pending`, `processing`, `ready`, `failed` (pipeline d'ingestion).
- `subject_id` NULL : un bulletin n'appartient pas à une matière.
- `owner_id` reste obligatoire même quand une matière est renseignée : c'est lui qui sert au filtrage de sécurité et au calcul du quota de stockage.
- Index : `(owner_id, subject_id)`, `(owner_id, created_at)`, `(owner_id, sha256)`.

### `documents_chunk`

- `UNIQUE (document_id, position)`.
- L'`id` du chunk sert d'identifiant au point Qdrant : on peut ainsi citer les sources d'une réponse et reconstruire l'index vectoriel.

### `revision_sheet` + `revision_sheet_documents` (M2M)

- `content` en HTML nettoyé (LONGTEXT), voir les évolutions S8.
- `source` ∈ `manual`, `ai`.

### `quizzes_*`

- `UNIQUE (quiz_id, position)` sur `question` ; `UNIQUE (question_id, position)` sur `choice`.
- `question.kind` ∈ `single` (réponse unique), `multiple` (choix multiples). Un même QCM peut mélanger les deux types.
- Règles de cohérence, vérifiées dans le service car elles portent sur plusieurs lignes (impossible avec une contrainte SQL simple) :
  - toute question a au moins 2 choix ;
  - `single` : exactement 1 choix correct ;
  - `multiple` : au moins 1 choix correct et au moins 1 choix incorrect.
- `attempt_answer` : `UNIQUE (attempt_id, question_id)`.
- `attempt_answer_selected_choices` (M2M `attempt_answer` ↔ `choice`) : choix cochés par l'utilisateur, aucun si la question est sautée. Le service vérifie que chaque choix appartient bien à la question, et qu'une question `single` n'a qu'un seul choix sélectionné.
- **Notation** : `attempt_answer.points` DECIMAL(5,2) et `quiz_attempt.score` DECIMAL(6,2). Pour le MVP, la notation est en tout-ou-rien : 1 point si la sélection correspond exactement aux bonnes réponses, 0 sinon. Le type décimal permettra d'introduire plus tard une notation partielle pour les choix multiples **sans migration**.
- Les `points` et `is_correct` sont figés au moment de la tentative : l'historique des scores reste juste même si le QCM est modifié ensuite.
- `quiz_attempt` : index `(user_id, finished_at)` pour les statistiques de progression.
- `CHECK (score <= max_score)`.

### `planning_event` / `planning_reminder`

- `kind` ∈ `exam`, `test`, `homework`, `other`.
- `CHECK (ends_at IS NULL OR ends_at >= starts_at)`.
- Index `(owner_id, starts_at)` pour l'affichage du calendrier sur une période.
- `reminder` : `UNIQUE (event_id, remind_at, channel)` ; index `(sent_at, remind_at)` pour la tâche Beat qui recherche les rappels à envoyer.

### `assistant_conversation` / `assistant_message`

- `role` ∈ `user`, `assistant`.
- `sources` (JSON) : liste des `chunk_id` cités dans la réponse.
- Index `(conversation_id, created_at)`.

### `ai_job`

- `public_id` (UUID) exposé dans l'API pour le polling, plutôt que l'id séquentiel.
- `kind` ∈ `sheet_generation`, `quiz_generation`, `chat_answer`, `document_ingestion`.
- `status` ∈ `queued`, `running`, `succeeded`, `failed`.
- `cost` : nombre de crédits consommés (0 pour l'ingestion).
- Index `(user_id, created_at)` pour le calcul de la consommation mensuelle.

### `notifications_notification`

- Index `(user_id, read_at)` pour le compteur de notifications non lues.

## Règles de suppression

| Relation                           | `on_delete`                                | Raison                                                                             |
| ---------------------------------- | ------------------------------------------ | ---------------------------------------------------------------------------------- |
| Toute FK → `user`                  | CASCADE                                    | Droit à l'effacement (RGPD)                                                        |
| `subscription.plan`                | PROTECT                                    | Ne pas casser les abonnements existants                                            |
| `*.subject`                        | SET_NULL                                   | Supprimer un casier ne détruit jamais de contenu                                   |
| `chunk.document`                   | CASCADE                                    | Un chunk n'a pas de sens sans son document                                         |
| `question.quiz`, `choice.question` | CASCADE                                    | Composition                                                                        |
| `attempt.quiz`, `attempt_answer.*` | CASCADE                                    | L'historique suit le QCM                                                           |
| M2M `attempt_answer` ↔ `choice`    | CASCADE sur la table de liaison            | Un choix supprimé disparaît de la sélection ; les points déjà figés sont conservés |
| `reminder.event`                   | CASCADE                                    | Composition                                                                        |
| `message.conversation`             | CASCADE                                    | Composition                                                                        |
| `*.ai_job`                         | SET_NULL                                   | Le contenu généré survit à la purge des jobs                                       |
| M2M → `document`                   | CASCADE sur la table de liaison uniquement | La fiche ou le QCM reste, seul le lien disparaît                                   |

**Effets hors base**, déclenchés par un signal `post_delete` puis `transaction.on_commit` : suppression du fichier dans le stockage et des points Qdrant du document.

### Sessions et journal des connexions

- `django_session` : sessions, aussi conservées dans Redis (`cached_db`). Expiration
  glissante de 30 minutes. Purge des sessions expirées par `clearsessions`.
- Tables de django-axes (application tierce) :
  - `axes_accessattempt` : compteur d'échecs et blocages, par couple e-mail + IP ;
  - `axes_accessfailurelog` : une ligne par échec (e-mail saisi, IP, navigateur, date) ;
  - `axes_accesslog` : connexions et déconnexions réussies.
- Ces journaux contiennent des données personnelles : conservation limitée à 30 jours.

## Évolutions S7 — Casiers et cours

### `subjects_subject`

| Colonne | Type          | Contraintes                                                        |
| ------- | ------------- | ------------------------------------------------------------------ |
| `icon`  | `varchar(20)` | `NOT NULL`, défaut `'folder'`, `CHECK subjects_subject_icon_valid` |

La contrainte `subjects_subject_icon_valid` limite `icon` aux 16 valeurs de `LockerIcon` (`apps/subjects/icons.py`) : `folder`, `book-open`, `calculator`, `sigma`, `atom`, `flask-conical`, `leaf`, `globe`, `landmark`, `languages`, `pen-line`, `trending-up`, `scale`, `code`, `palette`, `music`.

Elle est vérifiée par MySQL lui-même : une écriture qui contourne la validation Django (ORM direct, script) est refusée aussi.

La colonne `color` n'a **pas** de contrainte en base. La palette de 12 couleurs est vérifiée par l'API (ADR-021) :

| Valeur    | Libellé   |
| --------- | --------- |
| `#4338ca` | Indigo    |
| `#1d4ed8` | Bleu      |
| `#0e7490` | Cyan      |
| `#0f766e` | Sarcelle  |
| `#166534` | Vert      |
| `#b45309` | Ambre     |
| `#c2410c` | Orange    |
| `#b91c1c` | Rouge     |
| `#9d174d` | Framboise |
| `#be185d` | Rose      |
| `#6d28d9` | Violet    |
| `#475569` | Ardoise   |

L'unicité `(owner, name)` existante s'appuie sur la collation `utf8mb4_0900_ai_ci` : « Maths », « maths » et « MATHS » sont considérés comme identiques.

### `documents_document` : remplissage à l'envoi d'un cours

| Colonne             | Valeur                                                                         |
| ------------------- | ------------------------------------------------------------------------------ |
| `file`              | Nom aléatoire (UUID) généré par `upload_to`                                    |
| `title`             | Nom d'origine sans extension, 255 caractères maximum                           |
| `original_filename` | Nom d'origine, sans chemin                                                     |
| `mime_type`         | `application/pdf`, établi par la signature du fichier et non par le navigateur |
| `size_bytes`        | Taille réelle du fichier                                                       |
| `sha256`            | Empreinte calculée par morceaux                                                |
| `kind`              | `course`                                                                       |
| `status`            | Valeur par défaut (`pending`) : l'analyse par l'IA n'est pas encore branchée   |

Si l'insertion en base échoue après l'écriture du fichier, le fichier est supprimé du disque : aucun fichier orphelin ne peut échapper à l'export ou à la suppression RGPD.

### Nombre de cours d'un casier

Calculé dans la même requête que la liste des casiers (pas de requête par casier) :

`Count("documents", filter=Q(documents__kind="course"))`

## Évolutions S8 — Fiches de révision

### `revision_revisionsheet`

| Colonne      | Changement                                                                                          |
| ------------ | --------------------------------------------------------------------------------------------------- |
| `subject_id` | Devient **obligatoire** (`NOT NULL`). Suppression du casier → suppression de ses fiches (`CASCADE`) |
| `title`      | Contrainte `CHECK sheet_title_not_empty` : un titre vide est refusé par MySQL                       |
| `content`    | Contient du **HTML nettoyé** (liste blanche, voir ADR-026), et non plus du Markdown                 |

Nouvel index `sheet_subject_updated_idx` sur `(subject_id, updated_at DESC)` : il sert la liste des fiches d'un casier, de la plus récente à la plus ancienne.

`CASCADE` est appliqué par Django, pas par MySQL : une suppression faite directement en SQL, sans passer par Django, ne supprimerait pas les fiches.

### Nettoyage systématique du contenu

`RevisionSheet.save()` passe toujours `content` par `sanitize_sheet_html` avant l'écriture, quel que soit le chemin : API, administration Django, données de démo, futurs traitements IA.

Seule exception : `RevisionSheet.objects.filter(...).update(content=...)` contourne `save()`. Cette méthode ne doit **jamais** être utilisée pour le contenu.

### Cohérence du propriétaire

`owner` et `subject.owner` désignent toujours le même élève. La base ne peut pas le garantir (contrainte entre deux tables). C'est le service `create_sheet` qui l'assure, en prenant le propriétaire du casier. Les lectures filtrent sur les deux champs, par sécurité.

### Données de démo

Quatre fiches : Inès (Mathématiques, Physique-Chimie), Lucas (Biologie), Emma (Économie). Le casier Histoire-géographie d'Emma reste vide pour tester l'état « aucune fiche ».

## Évolutions S9 — Fiches générées par l'IA

### `documents_chunk`

| Colonne       | Changement                                                                                                                                      |
| ------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| `page_number` | Nouvelle colonne `INT UNSIGNED NOT NULL` : numéro de la page du PDF d'où vient le texte. Prépare la citation des sources (« document + page »). |

En v1, un chunk correspond à une page (ADR-030). La migration a utilisé une valeur par défaut ponctuelle (`1`), la table étant vide.

### `documents_document`

L'analyse remplit maintenant `status` (`processing`, puis `ready` ou `failed`), `page_count`, et `error_message` en cas d'échec. Ce dernier contient le message destiné à l'élève, exposé par l'API sous le nom `analysis_error`. L'analyse est idempotente : un document déjà `ready` n'est pas retraité.

### `billing_plan`

| Colonne                   | Type                            | Valeurs                                                        |
| ------------------------- | ------------------------------- | -------------------------------------------------------------- |
| `daily_sheet_generations` | `SMALLINT UNSIGNED`, défaut `3` | Basique 3, Intermédiaire 10, Premium 30 (migration de données) |

Un compte sans abonnement reçoit `DEFAULT_DAILY_SHEET_GENERATIONS` (3).

### `ai_job` : utilisation pour les fiches

| Colonne                              | Contenu                                                                                                      |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------ |
| `kind`                               | `sheet_generation`                                                                                           |
| `input`                              | `{"document_id": 7, "prompt": "sheet_generation@v1"}` : la référence du prompt, **jamais le texte du cours** |
| `result`                             | `{"sheet_id": 12, "truncated": false, "last_page": 4}`                                                       |
| `prompt_tokens`, `completion_tokens` | Tokens réellement consommés, renvoyés par le modèle                                                          |
| `error`                              | Message lisible par l'élève                                                                                  |

Le quota du jour compte les jobs `sheet_generation` créés depuis minuit (heure de Paris), sauf les jobs échoués sans aucun token consommé (ADR-033). Il s'appuie sur l'index `(user_id, created_at)` existant.

### `revision_revisionsheet` : fiches générées

Une fiche générée a `source = "ai"`, `ai_job_id` renseigné, et le cours d'origine dans la table de liaison `revision_revisionsheet_documents`. Elle passe par `RevisionSheet.save()`, donc par le nettoyage HTML, comme toute fiche. Sa création et le passage du job à `succeeded` se font dans la même transaction.

### Conservation

Les jobs sont conservés tant que le compte existe, et supprimés avec lui (`CASCADE` sur `user`). Une purge des jobs anciens (par exemple après 12 mois) reste à planifier avec Celery Beat ; la fiche survivrait à cette purge (`ai_job` en `SET_NULL`).

## Évolutions S10 — QCM

### `quizzes_quiz`

| Colonne      | Changement                                                        |
| ------------ | ----------------------------------------------------------------- |
| `subject_id` | **Obligatoire**, `CASCADE` : supprimer un casier supprime ses QCM |
| `title`      | `CHECK quiz_title_not_empty`                                      |

Nouvel index `quiz_subject_created_idx` sur `(subject_id, created_at DESC)`, pour la liste des QCM d'un casier.

### `quizzes_question`

| Colonne              | Changement                                           |
| -------------------- | ---------------------------------------------------- |
| `kind`               | **Supprimée** : une seule bonne réponse par question |
| `source_document_id` | Cours d'où vient la question, `SET_NULL`             |
| `source_page`        | Page de ce cours, `NULL` si inconnue                 |

### `quizzes_choice`

- `position` est fixée **après le mélange** des propositions, côté serveur.
- Index unique `uniq_correct_choice_per_question` sur l'expression `CASE WHEN is_correct THEN question_id END` : **au plus une bonne réponse** par question, garanti par MySQL (ADR-035). « Au moins une » est vérifié par `quizzes/services.py`.

### `quizzes_quizattempt`

Index unique `uniq_open_attempt_per_user_quiz` sur `(quiz_id, user_id, CASE WHEN finished_at IS NULL THEN 1 END)` : **une seule tentative en cours** par élève et par QCM. Les tentatives terminées ne se bloquent pas entre elles.

### `quizzes_attemptanswer`

La table de liaison `selected_choices` (choix multiples) est remplacée par une clé étrangère **`selected_choice_id`**, vide quand la question n'a pas de réponse. À la validation, une ligne est créée pour chaque question sans réponse, et `points` et `is_correct` sont figés.

### `billing_plan`

| Colonne                  | Type                            | Valeurs                                                        |
| ------------------------ | ------------------------------- | -------------------------------------------------------------- |
| `daily_quiz_generations` | `SMALLINT UNSIGNED`, défaut `3` | Basique 3, Intermédiaire 10, Premium 30 (migration de données) |

### `ai_job` : génération d'un QCM

| Colonne                              | Contenu                                                                                         |
| ------------------------------------ | ----------------------------------------------------------------------------------------------- |
| `kind`                               | `quiz_generation`                                                                               |
| `input`                              | `{"locker_id": 1, "document_ids": [7, 9], "question_count": 5, "prompt": "quiz_generation@v2"}` |
| `result`                             | `{"quiz_id": 4, "truncated": false}`                                                            |
| `prompt_tokens`, `completion_tokens` | Somme des deux appels en cas de relance                                                         |

Le quota des QCM se compte séparément de celui des fiches, avec la même règle (ADR-033).
