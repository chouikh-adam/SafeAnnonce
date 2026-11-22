# Plan V2B — assainissement, CLIP et reranker adapté

## Périmètre

- Étape 2 uniquement : aucune phase agentique, aucun MCP, aucun bot, aucun scraping.
- Aucune donnée réelle : corpus PDF synthétique et 43 images générées avec graine fixe.
- Sorties inchangées : signaux de risque uniquement, sans verdict sur une personne ni pourcentage de confiance inventé.

## Modèle reranker retenu

- `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`.
- Vérification Hugging Face du 21/11/2026 : disponible, non gated, licence `apache-2.0`, 15 langues dont français, architecture `XLMRobertaForSequenceClassification`.
- Taille : 117 641 603 paramètres (~0,1 B), `model.safetensors` 470 592 698 octets ; dépôt complet plus volumineux car il contient ONNX et OpenVINO.
- Raison du choix : cross-encodeur multilingue,CPU-compatible, suffisamment petit pour un réglage local ; candidat à comparer à la base avant de conclure.
- Téléchargement effectué le 22/11/2026 avec `scripts/download_reranker.py` : 6 fichiers, 470 592 698 octets de poids safetensors, journal `logs/reranker_download.log`.

## Assainissement disque

- Espace libre mesuré au démarrage de la V2B : **18,53 GiB**.
- Espace libre après CLIP : **2,92 GiB**, sous le seuil d’arrêt de 8 GiB.
- Diagnostic sans suppression écrit dans `docs/disk_audit.md`.
- Suppression autorisée et journalisée : 14 fichiers HF redondants ONNX/OpenVINO/TensorFlow (`3,894 GiB`) et cache pip (`2,806 GiB`).
- Aucune suppression d’Ollama, de poids PyTorch/safetensors actifs, de révisions référencées, de `.venv`, `data/`, `models/`, `corpus/`, `logs/` ni du dépôt Git.
- Espace libre après suppression : **13,41 GiB**, puis **17,13 GiB** après purge complète et **16,69 GiB** après entraînement.
- Les deux révisions BGE‑M3 sont référencées par `main` et `refs/pr/130` : elles n’ont pas été supprimées.

## Jeu de données Phase B

- Graine : `20261121`.
- 400 triplets dans `data/reranker/dataset_v2b.json`.
- Champs : `id`, `question`, `passage_positif`, `passage_negatif`, `document_source`, `document_negatif`, `element_id_positif`, `element_id_negatif`, `type_arnaque`, `type_negatif`, `langue`, `split`.
- 280 train / 50 validation / 70 test ; 40 questions en darija translittérée, soit 10 %.
- Négatifs minés avec BGE‑M3 : 172 `top_bge`, 171 `meme_categorie`, 57 `contre_exemple`.
- Préambules génériques exclus des positifs et des négatifs.
- Documents réservés `mod_grille_priorisation` et `mod_proc_traitement_signalements` exclus de tous les splits.
- Séparation par document : aucun document ni passage ne passe d’un split à un autre.
- Documents de test : `fiche_contre_exemples_legitimes`, `fiche_paiement_securise`, `guide_location_immobiliere`, `guide_telephones_electronique`.
- Documents de validation : `fiche_faux_vendeur_distance`, `guide_voitures_occasion`.
- `data/reranker/review_sample.md` contient 50 exemples à cocher ; nombre vérifié par un humain : **0**.

## Phase C exécutée

1. Espace libéré puis vérifié à **13,41 GiB**, au-dessus du seuil de 8 GiB.
2. Téléchargement filtré du cross-encodeur avec 3 relances et journal.
3. Entraînement avec graine 42, 2 époques, lots de 8, `max_length=256`, 2 891 s sans dépasser le plafond 60 min.
4. Poids sauvegardés hors Git dans `models/reranker_ft_v1` ; fiche `docs/reranker_ft_v1.md`.
5. MLflow local activé via `MLFLOW_ALLOW_FILE_STORE=true` ; paramètres, métriques et chemin du modèle journalisés.
6. `reranker = none | base | ft` branché dans la récupération, avec 20 candidats, RRF image et version journalisée dans `logs/runs.jsonl`.

## Phase D exécutée

1. Ranking sur 70 questions de test et 20 candidats : nDCG@5 `none` 0,598, `base` 0,453, `ft` 0,348.
2. IC bootstrap 95 % : `base−none` -0,145 [-0,261,-0,040] et `ft−none` -0,249 [-0,403,-0,098].
3. Heldout réponses : attentes `none` 95 %, `base` 55 %, `ft` 100 % ; mots-clés 20 %, 5 %, 45 %.
4. Régression de ranking et amélioration apparente des réponses assumées sans ajustement du test.
5. Tests, README, rapports détaillés et synthèse ≤20 lignes écrits ; aucun commit créé sans demande explicite.
