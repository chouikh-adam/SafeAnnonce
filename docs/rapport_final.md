# Rapport final V2A

- V1 corrigée : parser JSON durci, seuil 0,45, citations réellement soutenantes, attentes 100 %/30.
- V2A livrée : OCR Tesseract prioritaire, VLM optional 512 px/120 tokens, 1 appel VLM maximum, compteur partagé 6 appels.
- 11 images 100 % synthétiques générées localement ; deux groupes de doublons annotés.
- pHash 16×16, seuil Hamming 17 : précision 100 %, rappel 100 % sur les paires annotées.
- CLIP : téléchargement des deux modèles interrompu après 15 min ; index CLIP, texte→image et fusion pHash+CLIP non testés.
- VLM réel CPU : 116–138 s ; budget global 60 s non respecté pour ce chemin.
- Sorties `AnswerV2` validées : extractions, signaux visuels, doublons, trace, sans verdict ni pourcentage inventé.
- Aucun signalement, agent, MCP, bot ou déploiement ajouté.
- 32 tests passent ; V2A : statuts 100 %, signaux visuels 100 %, mots-clés 100 %, citations valides 100 %.
- Latence V2A mesurée avec VLM factice : médiane 12 629 ms, p95 16 654 ms.
- Limites détaillées dans `docs/vlm_latency.md`, `docs/image_similarity.md` et `eval/results_v2a.md`.
- Arrêt demandé après ce rapport.
