Document pédagogique synthétique, non officiel

# [MODERATEUR] Grille de priorisation fictive

## 1. Objet et accès

Cette grille est réservée au rôle `moderator`. Elle est entièrement fictive et ne fixe aucune règle officielle. Elle sert uniquement à tester le filtrage des documents réservés dans le pipeline RAG.

## 2. Niveaux internes

| Niveau | Critères fictifs | Délai interne indicatif |
|---|---|---|
| P1 | Paiement déjà demandé et conversation active | Traitement immédiat par un modérateur disponible. |
| P2 | Plusieurs signaux convergents, sans paiement constaté | Traitement dans la journée. |
| P3 | Signal unique ou douteux | Regroupement avec d'autres signalements similaires. |

## 3. Critères de majoration

- Le même annonceur apparaît dans plusieurs signalements fictifs.
- Le texte de l'annonce est identique à celui d'une autre annonce.
- Un lien opaque a été envoyé dans la conversation.
- Le vendeur refuse toute rencontre depuis plusieurs jours.

## 4. Critères de minoration

- Un reçu vérifiable a été fourni.
- Le défaut ou le prix bas est explicitement documenté.
- La visite a eu lieu et les déclarations correspondent.

## 5. Utilisation

La grille produit un niveau indicatif, jamais une décision. Le modérateur reste responsable de la lecture du dossier. Les résultats ne sont pas montrés aux utilisateurs standards et ne doivent pas être cités dans une réponse destinée à un rôle `user`.

## 6. Limites

Cette grille n'est pas validée statistiquement. Elle ne mesure pas une probabilité de fraude et ne doit pas être présentée comme une garantie. Son seul but dans ce projet est pédagogique : vérifier qu'un document marqué `["moderator"]` reste inaccessible aux autres rôles.
