# Diagnostic de l'environnement — SafeAnnonce

> Date : 2026-11-17. Session **sans aucune installation** : aucun paquet, modèle ou conteneur n'a été téléchargé ou démarré.
> Toutes les valeurs ci-dessous sont des **mesures ponctuelles** observées depuis `C:\Users\user\Desktop\RAG` ; elles ne constituent pas une garantie de performances.

## 1. État réel du dépôt

| Observation | Détail |
|---|---|
| Chemin | `C:\Users\user\Desktop\RAG` |
| Contenu initial | **vide** (0 entrée) avant cette session |
| Git | **non initialisé** (`fatal: not a git repository`) ; aucun `git log`, aucun `git status` exploitable |
| Fichiers produits cette session | uniquement `AGENTS.md` et `docs/diagnostic_env.md` |
| Code applicatif | **aucun** |

## 2. Mesures machine

| Élément | Valeur observée |
|---|---|
| OS | Microsoft Windows 11 Professionnel, 10.0.26300 (build 26300), 64 bits, culture `fr-FR` |
| Processeur | Intel Core i5-1145G7 @ 2,60 GHz (11e gén.) — 4 cœurs physiques / 8 processeurs logiques |
| RAM | 15,73 Go installés ; **1,62 Go libres** au moment de la mesure |
| Disque | `C:` 237,38 Go au total, **9,50 Go libres** (seul disque fixe détecté) |
| GPU NVIDIA | **aucun** — `nvidia-smi` absent de l'environnement |
| GPU présent | Intel Iris Xe Graphics, pilote 32.0.101.7088 ; `AdapterRAM` rapporte 2 147 479 552 octets (~2 Go), valeur Windows peu fiable (mémoire **partagée** avec la RAM système, pas de VRAM dédiée) |
| Docker | Docker 29.8.0 (build 88096ef), Docker Compose v5.5.1 |
| WSL | Distribution par défaut `docker-desktop`, version 2 (WSL2 opérationnel) |
| Python | 3.14.0 (`C:\Python314\python.exe`), également `py` 3.14.0 |
| pip | 25.2 (pour Python 3.14) |
| uv | **absent** |
| Git | 2.55.0.windows.5 |
| Réseau PyPI | `https://pypi.org/simple/` → HTTP 200 |
| Réseau Hugging Face | `https://huggingface.co/` → HTTP 200 |
| Réseau Docker Hub | `https://registry-1.docker.io/v2/` → HTTP 401 (challenge d'authentification **normal**, registre joignable) |

### Paquets Python déjà présents (constat, sans installation)

Présents : `torch==2.11.0`, `torchvision==0.26.0`, `fastapi==0.140.0`, `langchain==1.2.15`, `langchain-core==1.2.28`, `langchain-community==0.4.1`, `langchain-ollama==1.1.0`, `langgraph==1.1.6`, `pydantic==2.13.0`, `pydantic-settings==2.13.1`, `pillow==12.1.1`, `pytest==9.1.1`.

Absents : `transformers`, `qdrant_client`, `streamlit`, `pymupdf`/`fitz`, `mlflow`, `sentence_transformers`, `open_clip`, `bitsandbytes`, `accelerate`, `telegram`/`aiogram`. `pytesseract` est présent mais **n'est qu'un wrapper** : le binaire système `tesseract` est **absent** → OCR indisponible en l'état. `ollama` (binaire) est absent.

## 3. Peut-on exécuter Qwen2.5-VL-7B en local (avec quantification) ?

Ordre de grandeur des besoins mémoire (Qwen2.5-VL-7B-Instruct, ~7 à 8,3 Md de paramètres selon que la tour de vision est comptée ; chiffres **estimés**, non mesurés ici) :

| Précision | Poids par paramètre | Poids seuls | Avec tour visuelle, activations et cache KV | Mémoire utile requise |
|---|---|---|---|---|
| FP16 / BF16 | 2 octets | ~14–16,6 Go | +3–5 Go | ~18–22 Go |
| INT8 | 1 octet | ~7–8,3 Go | +2–3 Go | ~10–12 Go |
| INT4 (AWQ / GPTQ / NF4) | 0,5 octet | ~3,5–4,2 Go | +2–3 Go | ~6–9 Go |

**Verdict : non, pas de façon exploitable sur cette machine.**

1. Aucun GPU NVIDIA donc pas de CUDA. `bitsandbytes`, les noyaux AWQ/GPTQ et la plupart des backends de VLM quantifiés en dépendent. `torch-directml` sur Intel Iris Xe ne remplace pas ces noyaux de manière fiable ; la mémoire « dédiée » annoncée (~2 Go) est partagée avec la RAM.
2. Même en INT4, l'inférence retomberait sur le CPU (4 cœurs / 8 threads). Ordre de grandeur non mesuré : ~1–4 tokens/s pour un 7B en Q4. Avec une image en entrée et 150–250 tokens de sortie structurée, le budget de **60 s** serait vraisemblablement dépassé. À valider par une mesure réelle avant de l'affirmer.
3. La RAM libre mesurée (1,62 Go) ne permet pas de charger 6–9 Go sans fermer d'autres applications.
4. Le disque libre (9,5 Go) devrait contenir les poids (~4,2 Go), BGE-M3 (~1,1 Go en FP16), le CLIP multilingue (~0,5–1 Go), le reranker (~0,5–1,1 Go), l'index Qdrant et les images Docker : environ 8–10 Go, trop juste.

## 4. Alternatives évaluées

| Option | Mémoire estimée | Avantages | Limites |
|---|---|---|---|
| **A. Modèle plus petit local** : Qwen2.5-VL-3B-Instruct en GGUF `Q4_K_M` via `llama.cpp`/Ollama | ~2,0–2,3 Go de poids, ~3–4 Go RAM avec KV/overhead ; CPU 4 cœurs ≈ 4–10 tokens/s (estimé) | Hors-ligne, aucun secret, aucun quota, données synthétiques 100 % locales, poids ouverts | Qualité inférieure au 7B ; vitesse à mesurer ; `llama.cpp`/Ollama non installés |
| **B. GPU distant gratuit** (Colab T4 16 Go ou Kaggle) exposé derrière une API légère | T4 16 Go → 7B INT8 ~10–12 Go ou INT4 ~6–9 Go avec marge | Qualité 7B, aucune contrainte RAM/disque locale | Token secret à placer dans `.env` (jamais Git/prompts/logs), session éphémère, quota, latence à inclure dans les 60 s |
| **C. Autre poids ouverts** : Qwen2-VL-2B / InternVL2-2B en Q4, ou CLIP + pHash seuls pour la détection d'annonces copiées | ~1,3–1,8 Go de poids ; CLIP ~0,5–1 Go | Très léger, rapide, suffisant pour le type 6 sans génération | Qualité moindre sur les conversations et les preuves de paiement |

**Recommandation proposée** : rendre le backend VLM interchangeable par configuration (`VLM_BACKEND=local_3b | remote_7b`). Valeur par défaut recommandée = **A (3B local en Q4)** pour le développement, les tests, le respect des 60 s et l'absence de secrets ; activer **B** pour les cas où la qualité du 7B est nécessaire à l'évaluation. Le signal 6 (« annonce copiée ») peut être traité par **CLIP + pHash sans appel VLM**, ce qui économise le budget de 6 appels modèle. Décision finale à trancher par l'utilisateur.

## 5. Arborescence proposée (non créée)

```
SafeAnnonce/
├── AGENTS.md
├── .gitignore                  # exclut .env, .venv/, models/, data/, __pycache__/, *.pyc
├── .env.example                # valeurs factices uniquement
├── pyproject.toml              # Python 3.11/3.12 cible, dépendances verrouillées
├── docker-compose.yml
├── app/
│   ├── main.py                 # API FastAPI
│   ├── api/                    # routes, auth (user/moderator), schemas Pydantic
│   ├── graph/                  # workflow LangGraph, state, nodes, guards (budgets, injection)
│   ├── rag/                    # ingest, chunking, embeddings BGE-M3, image_index CLIP+pHash,
│   │                           # retrieve (fusion RRF), rerank
│   ├── vlm/                    # client interchangeable (local/remote), extraction structurée
│   ├── mcp/                    # client MCP (3 appels maximum)
│   ├── observability/          # journal des versions modèle/prompt/reranker/index
│   └── config.py               # Pydantic Settings, lecture de .env
├── mcp_server/
│   ├── server.py
│   ├── tools.py                # get_seller_history, get_similar_listings, create_report
│   ├── approvals.py            # token lié à user + contenu exact, idempotence
│   └── permissions.py          # vérifiées côté serveur à chaque appel
├── prompts/                    # *.yaml versionnés (rag_answer, vlm_extract, clarify, report_draft)
├── corpus/                     # raw/, normalized/, images/, manifest.csv — synthétique uniquement
├── data/                       # sqlite/, qdrant/ — exclus de Git
├── models/                     # poids / GGUF — exclus de Git
├── clients/                    # streamlit_app.py, telegram_bot.py
├── tests/                      # citations, injection de prompt, approval_token, budgets, schéma
├── eval/                       # cases.jsonl, metrics.py, report.md
├── docs/                       # diagnostic_env.md, architecture.md, data_policy.md, danger_notes.md
└── scripts/                    # ingest_corpus.py, check_env.py
```

## 6. Dépendances principales proposées (RIEN n'est installé)

- **API / agent** : `fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings`, `python-multipart`, `langchain`, `langgraph`, `langchain-core`, `pyyaml`, `python-dotenv` ; auth simple : `python-jose[cryptography]` ou `passlib[bcrypt]`.
- **RAG multimodal** : `qdrant-client`, `sentence-transformers` ou `transformers` + `FlagEmbedding` (BGE-M3, reranker), `open_clip_torch`, `pillow`, `imagehash` (pHash), `pymupdf`, `pytesseract` + binaire Tesseract, `numpy`.
- **VLM** : backend local `llama-cpp-python` (GGUF) **ou** Ollama ; backend distant : `httpx` + `tenacity`. `accelerate`/`bitsandbytes` uniquement si un GPU NVIDIA apparaît.
- **MCP** : SDK `mcp` officiel ; `aiosqlite`/`sqlalchemy` pour les métadonnées SQLite.
- **Clients** : `streamlit` ; `python-telegram-bot` **ou** `aiogram` (à trancher).
- **Tests / observabilité** : `pytest`, `pytest-asyncio`, `httpx`, `pytest-cov`, `mlflow-skinny`, `structlog`.
- **Système** : Docker + Docker Compose (déjà présents), Tesseract OCR (à fournir), `.env` + `.env.example`.
- **Version Python** : l'environnement fournit Python **3.14.0**, mais de nombreuses roues (`transformers`, `qdrant-client`, `streamlit`, `llama-cpp-python`, `pymupdf`) peuvent ne pas être disponibles pour 3.14. Recommandation : créer un `.venv` en **Python 3.11 ou 3.12** et y verrouiller les versions. Décision à trancher, aucune action effectuée.

## 7. Limites de ce diagnostic (rapport honnête)

- Aucun modèle téléchargé, aucun débit token/s mesuré : les estimations de la section 3 et du tableau A sont des **ordres de grandeur**, pas des mesures.
- Aucun conteneur démarré, aucun paquet installé, aucun fichier de configuration créé.
- Le nombre exact de paramètres de Qwen2.5-VL-7B et la compatibilité exacte des roues Python 3.14 n'ont pas été vérifiés en ligne.
- Le challenge HTTP 401 de Docker Hub est interprété comme un fonctionnement normal, mais aucun `docker pull` n'a été tenté.
- Seuls deux fichiers de documentation ont été écrits ; l'arborescence de la section 5 est une **proposition**.
