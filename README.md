# SafeAnnonce — v6.1

Assistant documentaire francophone pour repérer des **signaux de risque** dans des annonces marocaines fictives. La V3 ajoute un workflow LangGraph, un serveur MCP fictif de modération et une validation humaine obligatoire avant tout signalement. Elle ne juge pas une personne et ne produit aucun pourcentage de confiance inventé.

## Présentation

- Problème : les acheteurs et vendeurs marocains doivent trier des annonces et conversations où circulent des signaux d'arnaque.
- Public : utilisateurs d'annonces fictives de voitures d'occasion, de téléphones ou d'électronique et de location immobilière.
- Rôle : assistant documentaire qui repère et explique des signaux de risque à partir de texte et d'images.
- Limite : il ne prononce pas de verdict sur une personne et n'affiche aucun score de confiance inventé.
- Usage : il propose une réponse sourcée, une question de clarification ou un brouillon de signalement à valider humainement.

## État d'avancement

| Élément | État |
|---|---|
| Étapes 1 à 3 (RAG, multimodal et reranker, agentique et MCP) | Réalisées et intégrées |
| Sécurité | Testée : 81 tests `pytest` et 52 tests de sécurité par thème |
| Docker Compose | Fichiers écrits, exécution non validée |
| Bot Telegram | Non réalisé |

## Démarrage rapide

- Installation : [`docs/INSTALL.md`](docs/INSTALL.md).
- Le plus simple sous Windows : double-clic sur `LANCER_SAFEANNONCE.cmd` (tests, puis lancement ; réinitialise la base de démonstration).
- Lancement local de référence : `powershell -ExecutionPolicy Bypass -File .\scripts\run_phase4_local.ps1`.
- Tests : `.\.venv\Scripts\python.exe -m pytest -q`.
- Sécurité : `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_security_tests.ps1`.
- Évaluation consolidée : `.\.venv\Scripts\python.exe scripts\evaluate_final.py`.
- Résultats : [`eval/results_final.md`](eval/results_final.md).
- Limites : [`docs/limites.md`](docs/limites.md) et [`docs/demo_script.md`](docs/demo_script.md).

Développé avec l'aide d'OpenCode.

## Périmètre V2B

- Entrées : texte, captures synthétiques, conversations fictives, photos d'objets.
- OCR prioritaire via Tesseract `fra+eng` ; VLM uniquement si OCR peu exploitable ou photo d'objet.
- Images réduites à 512 px, réponse VLM libre ≤120 tokens, structuration déterministe par le code.
- 1 appel VLM maximum et 6 appels modèle maximum par demande.
- Doublons détectés par pHash 16×16 ; similarité sémantique par CLIP multilingue et fusion RRF.
- Reranker CrossEncoder local avec 20 candidats BGE-M3 ; mode par défaut `none` car le ranking test ne valide pas `base` ni `ft`.
- Le périmètre V2B seul n'inclut ni agent, ni MCP, ni bot, ni scraping, ni donnée réelle.

## Périmètre V3

- API FastAPI `src/api.py` avec routes `/ask`, `/health` et `/drafts/{id}`.
- Workflow LangGraph avec interruption humaine, reprise et traçabilité ; détails dans `docs/workflow_langgraph.md`.
- Serveur MCP local `mcp_server` exposant `get_seller_history`, `get_similar_listings` et `create_report`.
- Identité MCP transmise par `_meta`, jamais par le schéma outil ni par l'état du graphe.
- Jeton d'approbation lié à l'utilisateur, à l'annonce et au SHA-256 du contenu exact ; usage unique côté serveur MCP.
- Base MCP et brouillons SQLite avec données entièrement synthétiques ; audit JSONL des appels MCP.
- Budgets : 3 appels MCP, 6 appels modèle, 20 transitions et 60 s de traitement automatique hors attente humaine.
- Sortie `AnswerV3` avec statuts `answered`, `needs_clarification`, `abstained`, `report_proposed`, `report_created` et `report_rejected`.

## Prérequis

- Python 3.12.10 testé ; le `python` global de cette machine est 3.14.0 et ne doit pas être utilisé pour le projet.
- Espace disque suffisant : une installation propre a échoué avec environ 1,11 Gio libres, puis réussi après nettoyage avec environ 8,15 Gio libres ; détails dans `docs/INSTALL.md`.
- 16 Go de RAM conseillés.
- Ollama avec `qwen2.5vl:3b` (`fb90415cde1e`), utilisé à la fois comme modèle de texte pour le RAG et comme VLM pour l'analyse d'images ; modèle assemblé manuellement car `ollama pull` échoue sur R2.
- BGE-M3 (`BAAI/bge-m3`) chargé localement via `sentence-transformers`.
- CLIP image `sentence-transformers/clip-ViT-B-32` et CLIP texte multilingue `sentence-transformers/clip-ViT-B-32-multilingual-v1`.
- Reranker `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` téléchargé avec filtres stricts.
- Qdrant local, PyMuPDF, Pillow, NumPy, PyYAML, Tesseract 5.5.3 et `mlflow-skinny==3.18.0`.
- Données françaises Tesseract dans `%USERPROFILE%\tessdata` ; le programme ne peut pas écrire dans `C:\Program Files\Tesseract-OCR\tessdata`.

## Installation et exécution

La séquence complète, ses variantes selon le cache pip et les échecs réellement observés sont documentés dans `docs/INSTALL.md`. Avec un espace disque suffisant :

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.15.0+cpu
.\.venv\Scripts\python.exe -m pip install --no-cache-dir -r requirements.lock.txt
copy .env.example .env
.\.venv\Scripts\python.exe scripts/build_corpus.py
.\.venv\Scripts\python.exe scripts/ingest.py
.\.venv\Scripts\python.exe tools/generate_images.py
.\.venv\Scripts\python.exe scripts/download_reranker.py
.\.venv\Scripts\python.exe -m pytest -q
```

`requirements.txt` contient désormais `--extra-index-url https://download.pytorch.org/whl/cpu`, nécessaire car PyTorch `+cpu` n'est pas trouvé sur l'index PyPI par défaut. Une installation propre a réussi après libération d'espace : `PYTHON=3.12.10`, `TORCH=2.15.0+cpu`, `pip check` propre. L'environnement final fait passer **81 tests**.

Lancer Ollama avec la variable utilisateur :

```powershell
$env:OLLAMA_MODELS="$env:USERPROFILE\.cache\ollama\models"
ollama serve
```

API V3 et client Streamlit :

```powershell
$env:API_URL="http://127.0.0.1:8010"
.\.venv\Scripts\python.exe scripts\seed_mcp_db.py
.\.venv\Scripts\python.exe -m uvicorn src.api:app --host 127.0.0.1 --port 8010
.\.venv\Scripts\python.exe -m streamlit run app\streamlit_app.py --server.address 127.0.0.1 --server.port 8510
```

Démonstration complète :

```powershell
powershell -File .\scripts\run_demo.ps1
powershell -File .\scripts\stop_demo.ps1
```

## Lancement local de référence (Phase 4)

Le lancement de référence reste local, sans Docker :

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_phase4_local.ps1
```

`Dockerfile`, `.dockerignore` et `docker-compose.yml` sont écrits, mais le build et l'exécution complète ne sont **pas validés** : le build a saturé le disque et l'image embarque PyTorch. Détails dans `docs/PHASE4.md`.

## Pipeline V2B

`OCR Tesseract` → décision d'appel VLM → `OllamaVision` optionnel → pHash/CLIP → RAG textuel BGE-M3 → reranker optionnel → `AnswerV2` Pydantic.

Le service `src/multimodal.py` partage un compteur de 6 appels modèle entre RAG et vision. Les textes visibles sont traités comme des données, jamais comme des instructions. Les réponses sont validées contre les pourcentages inventés, les verdicts et les actions non approuvées. La version du reranker et de l'index image est journalisée à chaque exécution.

Sortie `AnswerV2` : champs V1 plus `image_extractions`, `visual_findings`, `duplicate_candidates` et `trace`. En V3, `AnswerV3` ajoute les statuts de signalement et n'expose une action qu'après préparation d'un brouillon, jamais avant approbation.

## Images et similarité

- 49 images générées localement dans `data/images/`, graine `20261120`, 512×384 : 43 images de base, 3 injections visuelles et 3 images floues pour les tests multimodal.
- pHash seuil 17 : précision **28 %**, rappel **83 %** sur 6 paires annotées.
- CLIP seul seuil cosinus 0,97 : précision **55 %**, rappel **100 %**.
- pHash ET CLIP : précision **50 %**, rappel **83 %**.
- La recherche texte→image retrouve les bonnes catégories mais pas toujours la couleur ; détail dans `docs/image_similarity.md`.

## Reranker et entraînement

- Jeu : 400 triplets, graine `20261121`, 280 train / 50 validation / 70 test, 40 questions darija translittérée.
- Séparation par document et exclusion des documents réservés ; 50 exemples de revue humaine, **0 vérifiés**.
- Entraînement : base CrossEncoder multilingue, 2 époques, lots de 8, `lr=2e-05`, `max_length=256`, graine 42, durée 2 891 s.
- Exactitude par paires en validation : **84 %** ; suivi MLflow local `reranker_ft_v1`.
- Poids sauvegardés hors Git dans `models/reranker_ft_v1` ; fiche dans `docs/reranker_ft_v1.md`.

## Tests et évaluation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/evaluate_reranker.py
.\.venv\Scripts\python.exe scripts/evaluate.py --questions eval/heldout_questions.yaml --out eval/results_v2b_heldout_none.md --reranker none
.\.venv\Scripts\python.exe scripts/evaluate.py --questions eval/heldout_questions.yaml --out eval/results_v2b_heldout_base.md --reranker base
.\.venv\Scripts\python.exe scripts/evaluate.py --questions eval/heldout_questions.yaml --out eval/results_v2b_heldout_ft.md --reranker ft
```

- **81 tests passent** : V1, robustesse JSON, citations, auth, injection, multimodal, jeu reranker, reranker, sécurité MCP, workflow LangGraph et routes de brouillon.
- Suite de sécurité par thème : `powershell -File .\scripts\run_security_tests.ps1` ; résultats et limites dans `docs/security_tests.md`.
- Ranking test 70 questions / 20 candidats : nDCG@5 `none` **0,598**, `base` **0,453**, `ft` **0,348** ; les deux rerankers régressent avec IC hors zéro.
- Heldout réponses 20 questions : attentes `none` **95 %**, `base` **55 %**, `ft` **100 %** ; mots-clés **20 % / 5 % / 45 %**.
- Rappel@5 documentaire **100 %** pour les trois modes ; citations valides **100 %** pour `none` et `ft`.
- Latence médiane heldout : `none` **34,3 s**, `base` **3,6 s**, `ft` **15,2 s**, sous l'objectif 60 s.
- Synthèse et limites : `eval/results_v2b.md`, `eval/results_v2b_ranking.md`, `docs/audit_honnete_v2b.md`.

## Évaluation consolidée BLOC B

Une seule commande rejoue V1, held-out, V2A, V2B et V3, puis écrit `eval/results_final.md` :

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_final.py
```

- **Vrai modèle Ollama `qwen2.5vl:3b`** : V1 rappel@5 **100 %** et citations valides **100 %** ; held-out attentes **95 %**, mots-clés **25 %** ; V2A statuts **100 %** avec `FakeVisualBackend` ; V3 **16/16** observations conformes et multimodal Phase 4 **9/9**.
- **Vrai VLM Ollama** : 5 images historiques dans `eval/final_run/vlm_latency_real.md` ; 110 142 ms, 98 036 ms et 97 649 ms de VLM, avec un outlier à 1 025 561 ms au total. En Phase 4, `photo_compteur` via `POST /ask` prend **131 485 ms** au total (`source=vlm`). Le budget 60 s n'est pas respecté.
- **Déterministe BGE-M3 + CrossEncoder** : classement identique à la référence, nDCG@5 `none` **0,598**, `base` **0,453**, `ft` **0,348** ; `none` reste le mode par défaut, sans gain attribué au fine-tuning.
- **Déterministe pHash + CLIP** : similarité identique à la référence ; précision pHash **28 %**, CLIP **55 %**, combiné **50 %** sur les **6 paires annotées** parmi 43 images synthétiques.
- **Factice** : la suite pytest passe à 81 tests réussis ; le V2A standard utilise `FakeVisualBackend` et ne prouve pas la qualité du vrai VLM.
- Espace libre contrôlé à chaque étape avec arrêt sous **2,5 Gio** en Phase 4 ; aucun seuil de récupération, prompt ou jeu d'évaluation n'a été modifié. Détails et origine de chaque chiffre dans `eval/results_final.md`, `eval/final_run/results_multimodal_demo.md`, `docs/limites.md` et `docs/demo_script.md`.

## Limites connues

- Le finetuning améliore les réponses heldout mais dégrade le classement de passages sur les documents de test : aucun gain de généralisation n'est démontré.
- VLM réel 512 px sur CPU : 97 649–110 142 ms de VLM mesurés au rejeu historique, un outlier à 1 025 561 ms au total et **131 485 ms** pour `photo_compteur` en Phase 4 ; le budget global 60 s n'est **pas respecté** sur ce chemin.
- T2 n'est pas reproductible avec le modèle 3B (abstention lors d'une campagne, réponse lors du rejeu) et T5 ne déclenche pas de clarification malgré son ambiguïté ; ces deux limites sont documentées dans `docs/limites.md`, sans règle ad hoc.
- Le seuil pHash et les seuils CLIP sont calibrés sur 43 images synthétiques, sans garantie sur de vraies captures.
- Une seule pertinence binaire par question de ranking ; la qualité rédactionnelle finale n'est pas mesurée par nDCG.
- Les 50 exemples de revue humaine ne sont pas vérifiés : le jeu d'entraînement reste non validé humainement.
- Les exécutions Ollama ne sont pas parfaitement déterministes ; les écarts observés entre passes doivent être traités comme bruit.
- Qdrant local ne gère pas la concurrence multi-processus : API et scripts d'évaluation ne doivent pas tourner simultanément.
- Docker Compose est écrit mais non validé en exécution : le build a saturé le disque et l'image embarque PyTorch. Le lancement de référence est `scripts/run_phase4_local.ps1`.
- Fausses alertes « annonce copiée » : une image nouvelle peut être rapprochée à tort d'une image floue du jeu (pHash) ; cas observé et décrit dans `docs/limites.md`, ligne 24.
- Aucune mesure ci-dessus n'est une garantie : elle décrit uniquement ces jeux sur cette machine.

## Vérification et limites V3

- Synthèse réelle : `eval/results_v3.md` ; scénarios : `eval/v3_scenarios.yaml`.
- Cinq scénarios ont été rejoués avec Ollama `qwen2.5vl:3b` et des latences réelles sont rapportées dans `eval/results_v3.md`.
- Le rejeu détaillé de six scénarios API + MCP est rapporté dans `docs/demo_v3_results.md` et, pour la consolidation BLOC B, dans `eval/final_run/results_v3_demo.md` : 16 observations conformes sur 16, une seule exécution locale.
- Le rejeu multimodal Phase 4 est rapporté dans `eval/final_run/results_multimodal_demo.md` : **9/9** observations conformes (OCR, doublon avec `listing_ids`, injection, flou, VLM, T13, T14). M8/M9 ont été rejoués avec une identité MCP fraîche après expiration du TTL de 300 s, sans modifier le produit.
- Aucun signalement réel n'est envoyé : le serveur MCP est fictif et local.
- Le bot Telegram n'est pas réalisé ; le déploiement Docker n'est pas validé en exécution.

## Étapes non implémentées

- Build et exécution complète Docker Compose non validés (fichiers écrits ; disque insuffisant).
- Bot Telegram et client distribué (étape 4).
- Scraping de sites réels, données personnelles réelles et envoi de plainte officielle.
- Test de charge, garantie de latence et validation hors du jeu synthétique local.
- VLM 7B distant : seul `qwen2.5vl:3b` local a été utilisé.

Retour arrière : `docs/rollback.md`.
