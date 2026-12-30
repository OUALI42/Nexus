Nexus, interface de suivi scolaire en ligne, VS CODE PYTHON TYPESCRIPT MYSQL
[![CI](https://github.com/<OUALI42>/nexus/actions/workflows/ci.yml/badge.svg)](https://github.com/<OUALI42>/nexus/actions/workflows/ci.yml)

## Prérequis

| Outil          | Version                                                |
| -------------- | ------------------------------------------------------ |
| Docker Desktop | récent, avec Docker Compose v2                         |
| Python         | 3.12 (voir `.python-version`)                          |
| Node.js        | 24 LTS (voir `.nvmrc`)                                 |
| VS Code        | extensions recommandées dans `.vscode/extensions.json` |

## Démarrage

    cp .env.example .env   # PowerShell : Copy-Item .env.example .env
    docker compose up -d
    - Design system (développement) : http://localhost:5173/design

- API : http://localhost:8000/api/v1/health/
- Documentation API : http://localhost:8000/api/docs/
- Mailpit : http://localhost:8025

## Avant la mise en production

Points relevés pendant le développement, à traiter lors du déploiement :

| Sujet                        | Action                                                                                                       | Origine |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------ | ------- |
| Fournisseur d'IA             | `LLM_PROVIDER=mistral`, clé API, version de modèle figée (pas d'alias `-latest`), plafonds de tokens relevés | S9      |
| Politique de confidentialité | Mettre à jour la section IA et changer de version si le cours part chez un prestataire                       | S9      |
| File IA dédiée               | Une file Celery « ia » avec un seul processus si plusieurs élèves génèrent en même temps                     | S9      |
| Purges                       | Ajouter les anciens `AIJob` (par exemple au-delà de 12 mois)                                                 | S9      |
| Bundle                       | Charger l'éditeur TipTap à la demande (`React.lazy`) si le poids de l'application devient gênant             | S8      |
| Listes blanches HTML         | Garder identiques `apps/revision/sanitizer.py` et `features/sheets/safe-html.ts`                             | S8      |
| Taille des envois            | `client_max_body_size` dans nginx, aligné sur la plus grande offre                                           | S7      |
| Fichiers des cours           | **Aucun** bloc `location /media` dans nginx : les cours ne passent que par l'API                             | S7      |
| API navigable                | N'activer que `JSONRenderer` dans DRF (désactiver la page HTML de DRF)                                       | S7      |
| CSP                          | Autoriser les styles inline des couleurs de casier (`style-src-attr`) ou passer par des variables CSS        | S7      |
| IP réelle                    | Configurer l'IP du client derrière le proxy, pour que django-axes bloque la bonne adresse                    | S5      |
| Purges                       | Tâches périodiques : journaux d'axes, sessions expirées, jetons de vérification d'e-mail                     | S4, S5  |
| QCM avec Mistral             | Relever `QUIZ_MAX_QUESTIONS` (10), `QUIZ_MAX_INPUT_TOKENS` (défaut) et baisser le timeout                    | S10     |
| Tâches perdues               | `visibility_timeout` (30 min) toujours supérieur à la tâche la plus longue                                   | S10     |

## Hors périmètre (S7 à S10)

- Supprimer un QCM ou une tentative (avec la suppression des casiers, S12).
- Statistiques de progression à partir des tentatives (tableau de bord, S16).
- Générer plus de 5 questions avec le modèle local.
- Supprimer et renommer un casier ou un cours (la suppression est exigée par le RGPD).
- Barre de progression pendant l'envoi (`XMLHttpRequest`) et glisser-déposer.
- OCR des cours scannés.
- Découpage fin et embeddings des cours (RAG, citations « document + page ») : prévu pour les QCM et l'assistant.
- Crédits IA mensuels (ADR-008) : seul le quota quotidien de fiches existe.

## IA locale (Ollama)

La génération de fiches utilise un modèle d'IA installé sur la machine, gratuit, sans envoi des cours à l'extérieur (ADR-031).

```powershell
irm https://ollama.com/install.ps1 | iex
ollama pull qwen2.5:3b
```

Puis, dans `.env` :

    LLM_PROVIDER=ollama
    LLM_MAX_INPUT_TOKENS=3000
    LLM_MAX_OUTPUT_TOKENS=1200

Pour les QCM, mesurés sur un processeur de portable :

    QUIZ_MAX_QUESTIONS=5
    QUIZ_MAX_INPUT_TOKENS=1500
    OLLAMA_TIMEOUT_SECONDS=420

Un QCM de 5 questions prend alors environ 3 minutes.

Recréer les conteneurs pour qu'ils relisent `.env`, puis vérifier la connexion :

    docker compose up -d
    docker compose exec backend python manage.py llm_ping

Sans Ollama, laisser `LLM_PROVIDER=fake` : les fiches générées sont alors des exemples fixes.

Après une modification du code des tâches : `docker compose restart worker` (le worker ne recharge pas le code à chaud).
