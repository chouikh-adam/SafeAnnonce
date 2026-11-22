# SafeAnnonce — V2B multimodal et reranker adapté

Assistant documentaire francophone pour repérer des **signaux de risque** dans des annonces marocaines fictives. La V2B ajoute la recherche d'images CLIP, un reranker commutable `none|base|ft` et une comparaison honnête sur documents jamais vus. Elle ne juge pas une personne et ne produit aucun pourcentage de confiance inventé.

## Périmètre V2B

- Entrées : texte, captures synthétiques, conversations fictives, photos d'objets.
- OCR prioritaire via Tesseract `fra+eng` ; VLM uniquement si OCR peu exploitable ou photo d'objet.
- Images réduites à 512 px, réponse VLM libre ≤120 tokens, structuration déterministe par le code.
- 1 appel VLM maximum et 6 appels modèle maximum par demande.
- Doublons détectés par pHash 16×16 ; similarité sémantique par CLIP multilingue et fusion RRF.
- Reranker CrossEncoder local avec 20 candidats BGE-M3 ; mode par défaut `none` car le ranking test ne valide pas `base` ni `ft`.
- Pas d'agent, pas de MCP, pas de bot, pas de scraping, aucune donnée réelle.

## Prérequis

- Python 3.11+ (testé avec 3.12.10), 16 Go de RAM conseillés.
- Ollama avec `qwen2.5vl:3b` (`fb90415cde1e`), modèle assemblé manuellement car `ollama pull` échoue sur R2.
- BGE-M3 (`BAAI/bge-m3`) chargé localement via `sentence-transformers`.
- CLIP image `sentence-transformers/clip-ViT-B-32` et CLIP texte multilingue `sentence-transformers/clip-ViT-B-32-multilingual-v1`.
- Reranker `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` téléchargé avec filtres stricts.
- Qdrant local, PyMuPDF, Pillow, NumPy, PyYAML, Tesseract 5.5.3 et `mlflow-skinny==3.18.0`.
- Données françaises Tesseract dans `C:\Users\user\tessdata` ; le programme ne peut pas écrire dans `C:\Program Files\Tesseract-OCR\tessdata`.

## Installation et exécution

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
python scripts/build_corpus.py
python scripts/ingest.py
python tools/generate_images.py
.\.venv\Scripts\python.exe scripts/download_reranker.py
python -m pytest -q
```

Lancer Ollama avec la variable utilisateur :

```powershell
$env:OLLAMA_MODELS="C:\Users\user\.cache\ollama\models"
ollama serve
```

API V1 et client minimal :

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.api:app --host 127.0.0.1 --port 8000
.\.venv\Scripts\python.exe -m streamlit run app/streamlit_app.py
```

## Pipeline V2B

`OCR Tesseract` → décision d'appel VLM → `OllamaVision` optionnel → pHash/CLIP → RAG textuel BGE-M3 → reranker optionnel → `AnswerV2` Pydantic.

Le service `src/multimodal.py` partage un compteur de 6 appels modèle entre RAG et vision. Les textes visibles sont traités comme des données, jamais comme des instructions. Les réponses sont validées contre les pourcentages inventés, les verdicts et les actions non approuvées. La version du reranker et de l'index image est journalisée à chaque exécution.

Sortie `AnswerV2` : champs V1 plus `image_extractions`, `visual_findings`, `duplicate_candidates` et `trace`. `proposed_action` reste toujours `null` sans approbation humaine et serveur MCP.

## Images et similarité

- 43 images générées localement dans `data/images/`, graine `20261120`, 512×384.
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
python -m pytest -q
.\.venv\Scripts\python.exe scripts/evaluate_reranker.py
.\.venv\Scripts\python.exe scripts/evaluate.py --questions eval/heldout_questions.yaml --out eval/results_v2b_heldout_none.md --reranker none
.\.venv\Scripts\python.exe scripts/evaluate.py --questions eval/heldout_questions.yaml --out eval/results_v2b_heldout_base.md --reranker base
.\.venv\Scripts\python.exe scripts/evaluate.py --questions eval/heldout_questions.yaml --out eval/results_v2b_heldout_ft.md --reranker ft
```

- **40 tests passent** : V1, robustesse JSON, citations, auth, injection, multimodal, jeu reranker et reranker.
- Ranking test 70 questions / 20 candidats : nDCG@5 `none` **0,598**, `base` **0,453**, `ft` **0,348** ; les deux rerankers régressent avec IC hors zéro.
- Heldout réponses 20 questions : attentes `none` **95 %**, `base` **55 %**, `ft` **100 %** ; mots-clés **20 % / 5 % / 45 %**.
- Rappel@5 documentaire **100 %** pour les trois modes ; citations valides **100 %** pour `none` et `ft`.
- Latence médiane heldout : `none` **34,3 s**, `base` **3,6 s**, `ft` **15,2 s**, sous l'objectif 60 s.
- Synthèse et limites : `eval/results_v2b.md`, `eval/results_v2b_ranking.md`, `docs/audit_honnete_v2b.md`.

## Limites connues

- Le finetuning améliore les réponses heldout mais dégrade le classement de passages sur les documents de test : aucun gain de généralisation n'est démontré.
- VLM réel 512 px sur CPU : 116–138 s mesurés ; le budget global 60 s n'est **pas respecté** sur ce chemin.
- Le seuil pHash et les seuils CLIP sont calibrés sur 43 images synthétiques, sans garantie sur de vraies captures.
- Une seule pertinence binaire par question de ranking ; la qualité rédactionnelle finale n'est pas mesurée par nDCG.
- Les 50 exemples de revue humaine ne sont pas vérifiés : le jeu d'entraînement reste non validé humainement.
- Les exécutions Ollama ne sont pas parfaitement déterministes ; les écarts observés entre passes doivent être traités comme bruit.
- Qdrant local ne gère pas la concurrence multi-processus : API et scripts d'évaluation ne doivent pas tourner simultanément.
- Aucune mesure ci-dessus n'est une garantie : elle décrit uniquement ces jeux sur cette machine.

## Étapes non implémentées

Workflow LangGraph et serveur MCP (étape 3), bot Telegram et déploiement (étape 4).
