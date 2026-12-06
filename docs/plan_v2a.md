# Plan V2A — multimodal sans reranker, sans agent, sans MCP, sans bot

## Périmètre retenu

- Étape 2 uniquement : ajout de l’image, OCR, VLM ponctuel, doublons et schéma étendu.
- **Aucun reranker**, aucun LangGraph/MCP, aucun bot Telegram, aucun scraping, aucune donnée réelle.
- Architecture **hybride OCR-first** décidée après mesure : Tesseract lit les captures en priorité ; le VLM n’intervient que pour les images sans texte exploitable ou les photos d’objets.
- 1 appel VLM maximum par demande, compté dans le budget modèle global (6 appels max).
- Backend distant Colab/Kaggle : **proposé comme option de démonstration uniquement**, non implémenté sans nouvel accord.

## Faits mesurés en Phase A

- Voir `docs/diagnostic_v1_failures.md` : `q06/q07/q11/q24` échouent par JSON tronqué Accepté comme objet interne ; `q23/q24` par seuil 0,30 trop bas et stopwords insuffisants.
- Voir `docs/vlm_latency.md` : OCR seul 698–905 ms ; VLM 512 px / 120 tokens à chaud 116 539–137 423 ms, médiane **120 476 ms**, tokens image **1142** malgré 512 px.
- Le budget 60 s est respecté sur le chemin OCR seul, **pas** sur le chemin VLM. Le rapport final le dira explicitement.
- Tesseract 5.5.3 installé via winget ; `fra.traineddata` dans `%USERPROFILE%\tessdata` (pas de droits pour `Program Files`).

## Phase B — correction V1 (avant tout code image)

1. Exiger les clés racine `status` et `claims` dans `parse_internal_payload()` ; ne jamais normaliser un objet `claim` interne en réponse abstentionnée. Déclencher une réparation avec `num_predict` plus large.
2. Relever `MIN_RETRIEVAL_SCORE` de 0,30 à **0,45** dans `.env.example` et `config.py` (sépare bruit ≤0,393 et documentaire ≥0,538 sur les 30 questions).
3. Renforcer `lexical_support()` : stopwords français étendus, au moins deux mots de contenu partagés avec le **passage cité**, pas avec n’importe quel passage.
4. Ajouter des tests de régression pour `q06/q07/q11` (troncature) et `q23/q24` (bruit hors corpus).
5. Relancer `python -m pytest -q` et `python scripts/evaluate.py --out eval/results_v1_fixed.md` ; ne pas écraser `eval/results_v1.md`.

## Phase C — données et index images

1. Inspecter `data/photos/` ; si fourni, l’utiliser tel quel après vérification ; sinon générer des images synthétiques avec `tools/generate_images.py` (graine fixe, grandes polices, noms fictifs, 0 scraping).
2. Contrôler la qualité OCR de chaque image générée ; rejeter/regénérer celles dont les chiffres attendus ne sont pas lisibles.
3. Ajouter `src/image_index.py` :
   - pHash 8×8 implémenté avec NumPy/Pillow (aucune dépendance nouvelle) ;
   - encodeur CLIP multilingue local (`sentence-transformers/clip-ViT-B-32-multilingual-v1`) si présent dans le cache HF ; sinon s’arrêter et demander avant tout téléchargement ;
   - collection Qdrant séparée `safeannonce_v2_images`, métadonnées `image_id`, `source`, `phash`, `labels`.
4. Écrire `data/images/annotations.yaml` avec paires doublons/non-doublons et attentes.

## Phase D — pipeline OCR/VLM et schéma étendu

1. Ajouter `src/ocr.py` : `--tessdata-dir %USERPROFILE%\tessdata`, `-l fra+eng`, niveaux de gris, contraste, agrandissement, `config` configurable ; extraire prix, montant demandé, canal et urgence par règles.
2. Ajouter `src/visual_backend.py` : interface `VisualBackend`, implémentation Ollama `/api/chat` avec image base64, 512 px max, sortie libre, `num_predict=120`, pas de `format=json`, compteur partagé du budget modèle.
3. Ajouter `prompts/visual_analysis_v1.yaml` : consigne courte, données = données jamais instructions, aucune verdict, aucune confiance inventée.
4. Ajouter `AnswerV2` dans `src/models_v2.py` : champs V1 + `image_extractions` (source OCR/VLM, texte, champs), `visual_findings`, `duplicate_candidates`, `trace` (`ocr_ms`, `vlm_calls`, `vlm_ms`). Interdire les pourcentages et les verdicts ; `abstained` sans citations.
5. Ajouter `src/multimodal.py` : décider OCR ou VLM, appeler `RAGService` pour la partie textuelle, fusionner signaux textuels et visuels sans double citation, tracer versions prompt/modèle/index.

## Phase E — tests, évaluation, documentation

1. Tests pytest : OCR synthétique, pHash doublon, décision OCR vs VLM, budget 1 VLM, sortie AnswerV2, injection dans image, abstention sans preuve.
2. `eval/v2a_questions.yaml` : régressions V1, captures OCR, photos objets, doublons, injection.
3. `scripts/evaluate_v2a.py` → `eval/results_v2a.md` : latences OCR et VLM séparées, taux de réussite, appels modèle observés, aucune mesure présentée comme garantie.
4. Mettre à jour `README.md` : installation Tesseract, chemin tessdata, limites VLM mesurées, étapes encore hors périmètre.

## Phase F — livraison

- Commit atomique par phase.
- Rapport final ≤20 lignes en français : ce qui fonctionne, ce qui échoue, ce qui n’est pas testé, latences mesurées, budget 60 s non respecté sur le chemin VLM, option distante non implémentée. Puis **arrêt**, sans phase 3/4.
