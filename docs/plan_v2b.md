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
- Aucun téléchargement du reranker effectué tant que l’espace disque reste sous le seuil de sécurité.

## Blocage disque

- Espace libre mesuré au démarrage de la V2B : **18,53 GiB**.
- Espace libre mesuré après CLIP : **2,92 GiB**, sous le seuil d’arrêt de 8 GiB.
- Occupation diagnostiquée : cache Hugging Face **10,28 GiB**, Ollama **2,98 GiB**, dépôt **1,53 GiB**, temp **0,93 GiB**.
- Le cache HF contient notamment deux snapshots BGE‑M3 de ~2,12 GiB et de nombreux formats redondants pour CLIP multilingue.
- Conséquence : génération du jeu de données autorisée car BGE‑M3 est déjà en cache ; téléchargement du reranker, installation de MLflow et entraînement suspendus.

## Jeu de données Phase B

- Graine : `20261121`.
- 400 triplets dans `data/reranker/dataset_v2b.json`.
- Champs : `id`, `question`, `passage_positif`, `passage_negatif`, `document_source`, `document_negatif`, `element_id_positif`, `element_id_negatif`, `type_arnaque`, `type_negatif`, `langue`, `split`.
- 280 train / 50 validation / 90 test ; 40 questions en darija translittérée, soit 10 %.
- Négatifs minés avec BGE‑M3 : 172 `top_bge`, 171 `meme_categorie`, 57 `contre_exemple`.
- Préambules génériques exclus des positifs et des négatifs.
- Documents réservés `mod_grille_priorisation` et `mod_proc_traitement_signalements` exclus de tous les splits.
- Séparation par document : aucun document ni passage ne passe d’un split à un autre.
- Documents de test : `fiche_contre_exemples_legitimes`, `fiche_paiement_securise`, `guide_location_immobiliere`, `guide_telephones_electronique`.
- Documents de validation : `fiche_faux_vendeur_distance`, `guide_voitures_occasion`.
- `data/reranker/review_sample.md` contient 50 exemples à cocher ; nombre vérifié par un humain : **0**.

## Phase C prévue, non exécutée

1. Libérer au moins 8 GiB puis vérifier à nouveau l’espace disque.
2. Télécharger uniquement les fichiers nécessaires au cross-encodeur avec relances et journal.
3. Entraîner un CrossEncoder avec graine fixe, `max_length=256`, peu d’époques, temps plafonné à 60 min, suivi MLflow local fichier.
4. Sauvegarder `models/reranker_ft_v1` hors Git et écrire sa fiche modèle.
5. Brancher `reranker = none | base | ft` dans la récupération, avec 20 candidats, RRF si l’index image est actif, et version journalisée dans `logs/runs.jsonl`.

## Phase D prévue, non exécutée

1. Évaluer `none`, `base` et `ft` uniquement sur les documents de test, avec nDCG@5, MRR@10, Recall@5 et IC bootstrap 95 %.
2. Évaluer la qualité des réponses sur `eval/heldout_questions.yaml` sans jamais régler le reranker sur ce jeu.
3. Si les intervalles se chevauchent ou si le modèle finement tuné régresse, le dire sans ajuster le test.
4. Tests, README, commits séparés, rapport final ≤20 lignes puis arrêt.
