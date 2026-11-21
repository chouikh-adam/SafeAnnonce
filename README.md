# SafeAnnonce — V2A multimodal hybride

Assistant documentaire francophone pour repérer des **signaux de risque** dans des annonces marocaines fictives. La V2A ajoute OCR local, analyse VLM ponctuelle, doublons par pHash et sorties structurées étendues. Elle ne juge pas une personne et ne produit aucun pourcentage de confiance inventé.

## Périmètre V2A

- Entrées : texte, captures synthétiques, conversations fictives, photos d'objets.
- OCR prioritaire via Tesseract `fra+eng` ; VLM uniquement si OCR peu exploitable ou photo d'objet.
- Images réduites à 512 px, réponse VLM libre ≤120 tokens, structuration déterministe par le code.
- 1 appel VLM maximum et 6 appels modèle maximum par demande.
- Doublons détectés par pHash 16×16, seuil Hamming ≤17 calibré sur 11 images synthétiques.
- Pas de reranker, pas d'agent, pas de MCP, pas de bot, pas de scraping, aucune donnée réelle.

## Prérequis

- Python 3.11+ (testé avec 3.12.10), 16 Go de RAM conseillés.
- Ollama avec `qwen2.5vl:3b` (`fb90415cde1e`), modèle assemblé manuellement car `ollama pull` échoue sur R2.
- BGE‑M3 (`BAAI/bge-m3`) chargé localement via `sentence-transformers`.
- Qdrant local, PyMuPDF, Pillow, NumPy, PyYAML et Tesseract 5.5.3.
- Données françaises Tesseract dans `C:\Users\user\tessdata` ; le programme ne peut pas écrire dans `C:\Program Files\Tesseract-OCR\tessdata`.

## Installation et exécution

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
python scripts/build_corpus.py
python scripts/ingest.py
python tools/generate_images.py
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

## Pipeline V2A

`OCR Tesseract` → décision d'appel VLM → `OllamaVision` optionnel → extraction de champs et signaux → pHash → RAG textuel → `AnswerV2` Pydantic.

Le service `src/multimodal.py` partage un compteur de 6 appels modèle entre RAG et vision. Les textes visibles sont traités comme des données, jamais comme des instructions. Les réponses sont validées contre les pourcentages inventés, les verdicts et les actions non approuvées.

Sortie `AnswerV2` : champs V1 plus `image_extractions`, `visual_findings`, `duplicate_candidates` et `trace`. `proposed_action` reste toujours `null` sans approbation humaine et serveur MCP.

## Jeu d'images et similarité

- 11 images générées localement dans `data/images/` avec `tools/generate_images.py`, graine `20261120`, 512×384.
- OCR validé à la génération ; deux groupes de doublons annotés.
- pHash seul : précision **100 %**, rappel **100 %** sur les 2 paires annotées, seuil 17 ; détail dans `docs/image_similarity.md`.
- Le téléchargement des deux modèles CLIP a dépassé la limite de 15 minutes ; l'index CLIP, la recherche texte→image et la fusion pHash+CLIP sont donc **non testés**.

## Tests et évaluation

```powershell
python -m pytest -q
python scripts/evaluate.py --out eval/results_v1_fixed.md
python scripts/evaluate_v2a.py
python scripts/evaluate_image_similarity.py
```

- **32 tests passent** : V1, robustesse JSON, citations, auth, injection et pipeline multimodal.
- V1 corrigée : attentes **100 %/30**, rappel@5 **100 %**, citations valides **100 %**, latence médiane **8 197 ms**, p95 **23 043 ms**, 1 appel modèle/6.
- V2A : statuts **100 %/8**, signaux visuels et doublons attendus **100 %/8**, mots-clés **100 %**, citations valides **100 %**, latence médiane **12 629 ms** avec VLM factice.
- Détails : `eval/results_v1_fixed.md`, `eval/results_v2a.md`, `docs/diagnostic_v1_failures.md`, `docs/vlm_latency.md`, `docs/plan_v2a.md`.

## Limites connues

- VLM réel 512 px sur CPU : 116–138 s mesurés ; le budget global 60 s n'est **pas respecté** sur ce chemin.
- OCR sur petites polices peut rester peu exploitable ; la décision VLM compense partiellement, sans garantie.
- Un seul appel VLM par demande : les images supplémentaires nécessitant une vision sont signalées dans `uncertainties`.
- Le seuil pHash est calibré sur 11 images synthétiques, sans garantie sur de vraies captures.
- Qdrant local ne gère pas la concurrence multi-processus : API et scripts d'évaluation ne doivent pas tourner simultanément.
- Aucune mesure ci-dessus n'est une garantie : elle décrit uniquement ces jeux sur cette machine.

## Étapes non implémentées

Reranker finement tuné (étape 2), workflow LangGraph et serveur MCP (étape 3), bot Telegram et déploiement (étape 4).
