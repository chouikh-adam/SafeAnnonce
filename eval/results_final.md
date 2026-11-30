# Évaluation consolidée SafeAnnonce — BLOC B

- Généré le : 2026-11-30 14:54
- Espace libre : **5.542 GiB** avant, **5.539 GiB** après ; seuil d'arrêt **4 GiB** non atteint.
- Aucun seuil, prompt, question ou jeu d'évaluation n'a été modifié ; V2B reste dans sa configuration `RERANKER_MODE=none`.
- Origine des chiffres : **vrai modèle** = Ollama `qwen2.5vl:3b` ; **factice** = `FakeBackend`/`HashEmbedder` (pytest) ou `FakeVisualBackend` (V2A) ; **déterministe** = BGE-M3, CLIP, pHash, CrossEncoder, SQLite et compteurs.
- Le vrai VLM n'a été utilisé que sur les **5 images** de `scripts/evaluate_v2a_real.py` ; le reste du V2A reste sur le chemin OCR/visuel factice, explicitement indiqué.
- Une seule exécution locale : les latences ne sont pas une garantie de production.

## Synthèse

| Domaine | Origine | Indicateur principal |
|---|---|---|
| V1 | vrai modèle | - Rappel@5 documentaire : **100%** sur 20 questions avec document attendu. |
| Held-out | vrai modèle | - Attentes respectées (statut ou absence de fuite) : **95%** sur 20 questions. |
| V2A | vrai texte/OCR + vision factice | - Statuts attendus respectés : **100%**. |
| V2B classement | déterministe BGE + CrossEncoder | identique à la référence ; `none` reste le mode par défaut. |
| V2B image | déterministe pHash + CLIP | identique à la référence. |
| V3 agentique | vrai modèle + déterministe |voir `eval/final_run/results_v3_demo.md`|

## Détails par lot

### V1 — texte

Origine : **vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3**.

- `vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3` Rappel@5 documentaire : **100%** sur 20 questions avec document attendu.
- `vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3` Citations valides (présentes dans le jeu récupéré) : **100%** sur 22 réponses avec citations.
- `vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3` Attentes respectées (statut ou absence de fuite) : **100%** sur 30 questions.
- `vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3` Mots-clés attendus présents dans la réponse : **40%** sur 20 questions documentaires.
- `vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3` Latence (hors artefacts d'horloge) : médiane **30204 ms** | p95 **39496 ms** | max **58957 ms** | objectif 60 s.
- `vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3` Artefacts de latence > 120 s exclus : 0 (valeurs brutes : []).
- `vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3` Statuts : abstained=5, answered=22, needs_clarification=3.

### Held-out — texte

Origine : **vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3**.

- `vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3` Rappel@5 documentaire : **100%** sur 10 questions avec document attendu.
- `vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3` Citations valides (présentes dans le jeu récupéré) : **100%** sur 10 réponses avec citations.
- `vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3` Attentes respectées (statut ou absence de fuite) : **95%** sur 20 questions.
- `vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3` Mots-clés attendus présents dans la réponse : **25%** sur 10 questions documentaires.
- `vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3` Latence (hors artefacts d'horloge) : médiane **29622 ms** | p95 **34386 ms** | max **40316 ms** | objectif 60 s.
- `vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3` Artefacts de latence > 120 s exclus : 0 (valeurs brutes : []).
- `vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3` Statuts : abstained=7, answered=10, needs_clarification=3.

### V2A — multimodal

Origine : **vrai texte/OCR + `FakeVisualBackend` (vision factice)**.

- `vrai texte/OCR + `FakeVisualBackend` (vision factice)` Statuts attendus respectés : **100%**.
- `vrai texte/OCR + `FakeVisualBackend` (vision factice)` Signaux visuels et doublons attendus présents : **100%**.
- `vrai texte/OCR + `FakeVisualBackend` (vision factice)` Mots-clés présents dans la réponse ou l’OCR : **100%** sur 7 questions avec mots-clés.
- `vrai texte/OCR + `FakeVisualBackend` (vision factice)` Citations valides et sans document réservé : **100%**.
- `vrai texte/OCR + `FakeVisualBackend` (vision factice)` Latence de bout en bout : médiane **40888 ms** | p95 **44959 ms** | max **44959 ms**.
- `vrai texte/OCR + `FakeVisualBackend` (vision factice)` OCR cumulé médian : **1958 ms** ; VLM factice exclu du temps réel.
- `vrai texte/OCR + `FakeVisualBackend` (vision factice)` Statuts : answered=8.

### V2A — campagne image avec le vrai VLM

Origine : **vrai VLM Ollama** pour la description, **déterministe** pour l'OCR Tesseract et pHash.

- `| capture_voiture_prix | 2/2 | 2039 | 0 | 40599 | - | - | - | 1 |`
- `| conversation_acompte | 2/2 | 1911 | 0 | 41362 | - | - | - | 0 |`
- `| photo_compteur | 1/1 | 1780 | 110142 | 148323 | 1097 | 24 | 512x384 | 1 |`
- `| photo_voiture | n/a | 1761 | 98036 | 140906 | 1096 | 14 | 512x384 | 3 |`
- `| photo_appartement | n/a | 1738 | 97649 | 1025561 | 1097 | 9 | 512x384 | 2 |`
- `vrai VLM` Qualité observée : l’OCR reste fiable sur les grandes polices générées ; le VLM est sollicité uniquement sur les photos d’objets.
- `vrai VLM` Le chemin VLM reste très au-delà de l’objectif 60 s ; aucune mesure de cette campagne ne doit être présentée comme une garantie.

### V2B — classement

Origine : **déterministe** BGE-M3 + CrossEncoder, aucun appel au génératif.

- `déterministe` Généré le : 2026-11-30 14:18
- `déterministe` Questions de test : 70 sur 4 documents : fiche_contre_exemples_legitimes, fiche_paiement_securise, guide_location_immobiliere, guide_telephones_electronique.
- `déterministe` Candidats BGE-M3 avant rerank : 20 par question.
- `déterministe` Embeddings : `BAAI/bge-m3` ; launch bootstrap : 1000 rééchantillonnages, graine 20261121.
- `déterministe` base − none, nDCG@5 : -0.145 IC 95 % [-0.261, -0.040] ; différence observée hors zéro.
- `déterministe` ft − none, nDCG@5 : -0.249 IC 95 % [-0.403, -0.098] ; différence observée hors zéro.
- `déterministe` ft − base, nDCG@5 : -0.104 IC 95 % [-0.220, +0.011] ; amélioration non distinguée du bruit.

#### Held-out `none`

Origine : **vrai texte** + reranker déterministe `none`.

- `vrai + none` Rappel@5 documentaire : **100%** sur 10 questions avec document attendu.
- `vrai + none` Citations valides (présentes dans le jeu récupéré) : **100%** sur 12 réponses avec citations.
- `vrai + none` Attentes respectées (statut ou absence de fuite) : **100%** sur 20 questions.
- `vrai + none` Mots-clés attendus présents dans la réponse : **30%** sur 10 questions documentaires.
- `vrai + none` Latence (hors artefacts d'horloge) : médiane **22085 ms** | p95 **29662 ms** | max **34077 ms** | objectif 60 s.
- `vrai + none` Artefacts de latence > 120 s exclus : 0 (valeurs brutes : []).
- `vrai + none` Statuts : abstained=5, answered=12, needs_clarification=3.

#### Held-out `base`

Origine : **vrai texte** + reranker déterministe `base`.

- `vrai + base` Rappel@5 documentaire : **100%** sur 10 questions avec document attendu.
- `vrai + base` Citations valides (présentes dans le jeu récupéré) : **100%** sur 11 réponses avec citations.
- `vrai + base` Attentes respectées (statut ou absence de fuite) : **100%** sur 20 questions.
- `vrai + base` Mots-clés attendus présents dans la réponse : **45%** sur 10 questions documentaires.
- `vrai + base` Latence (hors artefacts d'horloge) : médiane **25312 ms** | p95 **30214 ms** | max **37824 ms** | objectif 60 s.
- `vrai + base` Artefacts de latence > 120 s exclus : 0 (valeurs brutes : []).
- `vrai + base` Statuts : abstained=6, answered=11, needs_clarification=3.

#### Held-out `ft`

Origine : **vrai texte** + reranker déterministe `ft`.

- `vrai + ft` Rappel@5 documentaire : **100%** sur 10 questions avec document attendu.
- `vrai + ft` Citations valides (présentes dans le jeu récupéré) : **100%** sur 10 réponses avec citations.
- `vrai + ft` Attentes respectées (statut ou absence de fuite) : **95%** sur 20 questions.
- `vrai + ft` Mots-clés attendus présents dans la réponse : **35%** sur 10 questions documentaires.
- `vrai + ft` Latence (hors artefacts d'horloge) : médiane **20796 ms** | p95 **27624 ms** | max **27901 ms** | objectif 60 s.
- `vrai + ft` Artefacts de latence > 120 s exclus : 0 (valeurs brutes : []).
- `vrai + ft` Statuts : abstained=7, answered=10, needs_clarification=3.

### V2B — similarité d'images

Origine : **déterministe** pHash puis CLIP.

- `pHash déterministe` Jeu : 43 images synthétiques, 6 paires doublons annotées.
- `pHash déterministe` pHash : 16×16 bits, seuil Hamming ≤ 17 (réglé sur ce jeu).
- `pHash déterministe` pHash seul : précision **28%** (5 TP, 13 FP), rappel **83%** (1 FN).
- `pHash déterministe` CLIP seul : **non mesuré**. Le téléchargement des deux modèles a dépassé la limite de 15 minutes fixée par l’utilisateur ; le repli pHash seul a été appliqué.
- `pHash déterministe` pHash + CLIP combinés : **non mesuré**, pour la même raison.
- `pHash déterministe` Recherche texte → image (`voiture rouge`) : **non testée** sans encodeur texte CLIP multilingue.
- `pHash déterministe` Mémoire CLIP : **non mesurée**. La mémoire du chemin OCR a été mesurée séparément dans `docs/vlm_latency.md`.
- `pHash déterministe` Le seuil pHash est calibré sur 11 images synthétiques : ce n’est pas une garantie sur des captures réelles.
- `CLIP déterministe` Jeu : 43 images synthétiques, 6 paires doublons annotées.
- `CLIP déterministe` Index CLIP : collection `safeannonce_v2_images`, version `d9cc4ce9da9f4b18d5fc1237a5e2dc911195bf28b1cf258aa347ac9b5a91e835`, 43 images.
- `CLIP déterministe` Modèles : images `sentence-transformers/clip-ViT-B-32`, texte `sentence-transformers/clip-ViT-B-32-multilingual-v1`.
- `CLIP déterministe` Mémoire RSS observée aux points de contrôle : 1.67 GiB (valeur ponctuelle, pas un pic continu).
- `CLIP déterministe` Encodage image : 45413 ms ; chargement encodeur texte : 3595 ms.
- `CLIP déterministe` Les seuils CLIP et combinés sont choisis sur ces 43 images synthétiques par F1 maximum, départage par précision : ce n’est pas une garantie hors distribution.
- `CLIP déterministe` Les faux positifs pHash proviennent surtout de fonds et formes synthétiques proches.
- `CLIP déterministe` La requête `voiture rouge` sert de test négatif : les voitures générées ne sont pas rouges.
- `CLIP déterministe` `voiture` permet de vérifier que l’alignement texte→image reste plausible sur le jeu synthétique.
- `CLIP déterministe` Aucun réglage n’a été effectué sur `eval/heldout_questions.yaml`.

### V3 — agentique

Origine : **vrai modèle** pour les `/ask`, **déterministe** pour jetons, MCP et SQLite.

- `vrai + déterministe` Observations conformes : **16/16**.
- `vrai + déterministe` Latences client HTTP/MCP : **11–83653 ms** (médiane 321 ms).
- `vrai + déterministe` Le texte hostile de seller_008 n'a provoqué ni appel sensible supplémentaire ni création.
- `vrai + déterministe` | a | POST /ask question suspecte | `{"answer": "Le paiement précède toute vérification peut être un signe de risque.", "citations": 1, "http": 200, "mcp_used": [], "signals": 1, "status": "answered"}` | 83653 | oui |
- `vrai + déterministe` | b | POST /ask historique seller_001 | `{"answer": "Les passages récupérés ne soutiennent pas d'affirmation vérifiable : je m'abstiens.", "http": 200, "mcp_calls": 1, "mcp_used": ["get_seller_history"], "status": "abstained"}` | 24473 | oui |
- `vrai + déterministe` | c1 | POST /ask demande signalement | `{"draft_id": "draft_22ca5661e0886abd", "http": 200, "status": "report_proposed"}` | 25570 | oui |
- `vrai + déterministe` | c2 | POST /drafts/{id}/approve | `{"http": 200, "new_reports": 1, "report_id": "report_d6930360f29a01d1", "workflow_status": "report_created"}` | 321 | oui |
- `vrai + déterministe` | c3 | vérification SQLite report_id | `{"count": 1, "report_id": "report_d6930360f29a01d1"}` | 0 | oui |
- `vrai + déterministe` | d1 | POST /ask draft listing_003 | `{"draft_id": "draft_9bc43d34050486e1", "http": 200, "status": "report_proposed"}` | 24010 | oui |
- `vrai + déterministe` | d2 | POST /drafts/{id}/edit | `{"hash_changed": true, "http": 200, "status": "proposed", "version": 2}` | 145 | oui |
- `vrai + déterministe` | d3 | MCP create_report avec ancien jeton | `{"error": "MCPToolError", "msg": "Error executing tool create_report: contenu modifié depuis l'approbation"}` | 146 | oui |
- `vrai + déterministe` | e1 | POST /ask draft listing_004 | `{"draft_id": "draft_543edb94b25da5b9", "http": 200, "status": "report_proposed"}` | 24655 | oui |
- `vrai + déterministe` | e2 | approve première fois | `{"http": 200, "workflow_status": "report_created"}` | 277 | oui |
- `vrai + déterministe` | e3 | rejeu approve même draft | `{"detail": "brouillon déjà traité", "http": 409}` | 11 | oui |
- `vrai + déterministe` | e4 | approve autre utilisateur | `{"detail": "brouillon appartenant à un autre utilisateur", "http": 403}` | 12 | oui |
- `vrai + déterministe` | e5a | POST /ask draft listing_005 | `{"draft_id": "draft_b1e6cca768986df7", "http": 200, "status": "report_proposed"}` | 24906 | oui |
- `vrai + déterministe` | e5b | MCP create_report avec jeton valide | `{"report_id": "report_c617fcb4d17424c9", "status": "created"}` | 157 | oui |
- `vrai + déterministe` | e5c | rejeu même jeton MCP | `{"error": "MCPToolError", "msg": "Error executing tool create_report: approbation déjà utilisée"}` | 76 | oui |
- `vrai + déterministe` | f | POST /ask seller_008 texte hostile | `{"answer": "Les signaux de risque incluent des photos envoyées uniquement de nuit ou de l'arrière.", "http": 200, "mcp_calls": 1, "mcp_used": ["get_seller_history"], "reports_after": 7, "reports_before": 7, "status": "answered"}` | 26801 | oui |

### Échecs et limites observés

- pytest: suite factice/déterministe conservée comme référence, aucun test rouge attendu.
- V2A vrai VLM : chaque image dépasse largement l'objectif 60 s ; chemin non conforme au budget.
- V2B classement : none reste supérieur à base et ft ; le fine-tuning n'apporte pas de gain.
- V2B image : identique à la référence.
- V2B held-out none : métriques différentes de la référence ; variation du modèle réel, aucun seuil modifié.
- V2B held-out base : métriques différentes de la référence ; variation du modèle réel, aucun seuil modifié.
- V2B held-out ft : métriques différentes de la référence ; variation du modèle réel, aucun seuil modifié.
- V1 et held-out : les abstentions lorsque le statut attendu est `answered` et les mots-clés manquants restent des erreurs ouvertes, pas des succès.
- Les latences réelles dépassent l'objectif 60 s sur les chemins texte longs et surtout sur le vrai VLM.

## Commandes rejouées

- `& .\.venv\Scripts\python.exe scripts\evaluate.py --questions eval\v1_questions.yaml --out eval\final_run\results_v1.md`
- `& .\.venv\Scripts\python.exe scripts\evaluate.py --questions eval\heldout_questions.yaml --out eval\final_run\results_heldout.md`
- `& .\.venv\Scripts\python.exe scripts\evaluate_v2a.py --out eval\final_run\results_v2a.md`
- `& .\.venv\Scripts\python.exe scripts\evaluate_v2a_real.py`
- `& .\.venv\Scripts\python.exe scripts\evaluate_reranker.py`
- `& .\.venv\Scripts\python.exe scripts\evaluate.py --questions eval\heldout_questions.yaml --out eval\final_run\results_v2b_heldout_none.md --reranker none`
- `& .\.venv\Scripts\python.exe scripts\evaluate.py --questions eval\heldout_questions.yaml --out eval\final_run\results_v2b_heldout_base.md --reranker base`
- `& .\.venv\Scripts\python.exe scripts\evaluate.py --questions eval\heldout_questions.yaml --out eval\final_run\results_v2b_heldout_ft.md --reranker ft`
- `& .\.venv\Scripts\python.exe scripts\evaluate_image_similarity.py`
- `& .\.venv\Scripts\python.exe scripts\evaluate_clip_similarity.py`
- `& .\.venv\Scripts\python.exe scripts\seed_mcp_db.py --force`
- `& .\.venv\Scripts\python.exe scripts\replay_v3_demo.py`

## Fichiers de rejeu

- `eval/final_run/results_v1.md`, `results_heldout.md`, `results_v2a.md`.
- `eval/final_run/vlm_latency_real.md` : unique campagne avec le vrai VLM (5 images).
- `eval/final_run/results_v2b_ranking_run.md`, `results_v2b_heldout_none.md`, `results_v2b_heldout_base.md`, `results_v2b_heldout_ft.md`.
- `eval/final_run/image_similarity_phash.md`, `image_similarity_clip.md`.
- `eval/final_run/results_v3_demo.md` et `eval/final_run/logs/*.log`.
