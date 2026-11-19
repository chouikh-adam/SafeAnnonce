# SafeAnnonce — V1 RAG textuel

Assistant documentaire francophone pour repérer des **signaux de risque** dans des annonces marocaines fictives. La V1 répond uniquement à partir de 16 documents pédagogiques synthétiques ; elle ne juge pas une personne et ne produit aucun pourcentage de confiance inventé.

## Périmètre V1

- Texte uniquement : pas d'image, pas de VLM, pas d'agent, pas de MCP, pas de reranker.
- Deux rôles (`user`, `moderator`) déterminés côté serveur par `X-API-Key`, jamais par le corps JSON.
- Citation obligatoire vers un passage réellement récupéré, avec `document_id`, `page`, `element_id`, `excerpt`.
- Sortie Pydantic `AnswerV1` : `status`, `answer`, `signals`, `citations`, `uncertainties`, `clarification_question`, `proposed_action=null`.
- Données 100 % synthétiques et libres de droits ; aucun scraping, aucun nom, numéro ou compte réel.

## Prérequis

- Python 3.11+ (testé avec 3.12.10), 16 Go de RAM conseillés.
- Ollama 0.40.16 avec `qwen2.5vl:3b` (`fb90415cde1e`).
- BGE‑M3 (`BAAI/bge-m3`) chargé localement via `sentence-transformers`.
- Qdrant local (`qdrant-client`), PyMuPDF et Tesseract présents dans l'environnement.
- Disque libre final mesuré : **15,58 GiB** sur C: (seuil d'arrêt fixé à 12 GiB).

Le modèle Ollama a été assemblé manuellement lors du diagnostic car `ollama pull qwen2.5vl:3b` échouait systématiquement sur le CDN R2. Les SHA‑256 des blocs avaient été vérifiés avant assemblage. Sur un environnement vierge, prévoir cette étape manuelle ou un miroir accessible.

## Installation et exécution

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
python scripts/build_corpus.py
python scripts/ingest.py
python -m pytest -q
```

Lancer Ollama avec les variables utilisateur (important : le shell outil ne les héritait pas au premier redémarrage) :

```powershell
$env:OLLAMA_MODELS="C:\Users\user\.cache\ollama\models"
ollama serve
```

API et client minimal :

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.api:app --host 127.0.0.1 --port 8000
.\.venv\Scripts\python.exe -m streamlit run app/streamlit_app.py
```

Exemple d'appel :

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/ask" -Method Post `
  -Headers @{"X-API-Key"="***REMOVED***"} -ContentType "application/json" `
  -Body '{"question":"Le vendeur demande un acompte avant de montrer la voiture, est-ce un signal de risque ?"}'
```

`GET /health` renvoie le modèle, la version du prompt et la version de l'index. Une clé absente ou invalide renvoie `401` ; une question vide ou > 600 caractères renvoie `422`.

## Corpus et index

- 16 PDF générés depuis `corpus/src/*.md` par `scripts/build_corpus.py`, avec `corpus/metadata.json`.
- Découpage : 900 caractères cibles, 150 de chevauchement, respect des sections numérotées et des pages.
- 113 passages indexés dans `data/qdrant/` (collection `safeannonce_v1`, cosine, dimension 1024).
- `element_id` court et déterministe : `ev_` + 10 caractères du SHA‑256 de la clé de passage.
- Indexation idempotente : deux exécutions produisent les mêmes IDs et le même nombre de points.
- Version d'index : `681938c37355bf6cb28593a863334950222db5b3cd6aa546dcf1058bf0bccb5f`.

Deux documents `[MODERATEUR]` sont filtrés avant récupération pour `user`, puis revérifiés avant citation. Une question qui les nomme ne doit jamais les révéler.

## Pipeline

`retrieve` (BGE‑M3 + filtre de rôle) → `generate` (Ollama, JSON court) → normalisation de sortie → vérification lexicale déterministe → finalisation Pydantic → journalisation technique.

La vérification par modèle reste disponible avec `USE_MODEL_EVIDENCE_CHECK=1`, mais elle double la latence ; la configuration par défaut utilise un recouvrement d'au moins deux mots de contenu avec les passages récupérés. Un identifiant de citation fictif est remplacé par le passage réel le plus pertinent et signalé dans `uncertainties`.

Budgets : 1 appel modèle par défaut (maximum 6), 60 s par demande, 8 passages récupérés, `num_ctx=768`, `num_predict=80`, température 0,2. Les prompts sont versionnés dans `prompts/*.yaml` et chaque exécution est tracée dans `logs/runs.jsonl` sans question ni réponse brute.

## Tests et évaluation

```powershell
python -m pytest -q
python scripts/evaluate.py
```

- 20 tests passent : ingestion/idempotence, accès `user` ≠ `moderator`, citations, abstention, schéma, auth 401, 5 tests d'injection, réparation de citations et de JSON malformé.
- `eval/v1_questions.yaml` contient 30 questions : 20 documentaires, 4 hors corpus, 3 avec tentative d'accès réservé, 3 ambiguës.
- `eval/results_v1.md` contient le détail et les métriques : rappel@5 **100 %**, citations valides **100 %**, attentes respectées **80 %**, latence médiane **24 440 ms**, p95 **28 652 ms**, max **45 494 ms**, **1 appel modèle/6** maximum.

## Limites connues

- Les 20 questions documentaires ont le bon document dans le top 5, mais seulement 35 % des mots-clés attendus apparaissent littéralement dans la réponse : le modèle reformule beaucoup et parfois trop peu.
- 3 questions documentaires (`q06`, `q07`, `q11`) ont été abstentionnées par la vérification lexicale ; 2 questions hors corpus (`q23`, `q24`) ont reçu une réponse appuyée sur des passages génériques. Ces échecs sont conservés dans les résultats.
- Le 3B local est répétitif ; la réparation de format et le garde-fou anti-verdict réduisent les symptômes sans garantir la qualité sémantique.
- Qdrant local ne gère pas la concurrence multi-processus ; l'API et le script d'évaluation ne doivent pas tourner simultanément.
- Aucune mesure ci-dessus n'est une garantie : elle décrit uniquement ce jeu de 30 questions sur cette machine.

## Étapes non implémentées

Multimodal et reranker finement tuné (étape 2), workflow LangGraph et serveur MCP (étape 3), bot Telegram et déploiement (étape 4).
