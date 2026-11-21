# Audit d’honnêteté V2B — correctifs V1

- Disque libre au démarrage : **18,53 GiB** ; seuil d’arrêt fixé à 8 GiB, non atteint.
- Diff audité : commit `44faf5e` (`fix: harden JSON parsing and evidence checks`) et ses fichiers `.env.example`, `src/config.py`, `prompts/answer_v1.yaml`, `src/rag.py`, tests associés.
- Aucun identifiant de question (`q01`…`q30`), aucun titre de question de `eval/v1_questions.yaml`, aucun nom propre propre à une question (`ExampleCorp`, poème japonais, pizza milanaise, match imaginaire) n’apparaît dans le diff applicatif.
- Le parser exige désormais les clés racine `status` et `claims` : règle structurelle générale, pas un test sur `q06`, `q07`, `q11` ou `q24`.
- La réparation JSON demande une réécriture complète avec `num_predict` plus large : règle générale pour toute sortie tronquée, pas une chaîne spécifique aux questions observées.
- Le contrôle de soutien retire des mots outils français génériques et exige deux mots de contenu dans le passage cité : règle lexicale générale, pas une liste de réponses attendues.
- Le seuil global `MIN_RETRIEVAL_SCORE=0,45` est bien un réglage effectué sur les 30 questions V1. Ce n’est pas une règle spécifique à une question, mais il reste un risque d’optimisation sur ce jeu.
- Pour cette raison, `eval/heldout_questions.yaml` contient 20 questions inédites, jamais utilisées pour régler un seuil ou un prompt, et `eval/results_heldout.md` rapporte les résultats bruts, y compris les échecs.
- Le prompt V1 ne contient aucune consigne propre au jeu d’évaluation ; il impose uniquement une affirmation courte, une citation réelle et l’absence de verdict.
- Conclusion : pas de triche spécifique aux questions détectée dans le diff V1 ; sur-apprentissage possible du seuil 0,45 et de la formulation du prompt sur 30 questions, mesuré séparément sur heldout.
