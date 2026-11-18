# Corpus synthétique — SafeAnnonce

Tous les documents sont **pédagogiques, synthétiques et non officiels**. Aucun texte de loi, chiffre officiel, statistique ou nom d'organisme n'est cité. Les noms, numéros et comptes sont fictifs.

Les fichiers PDF sont générés depuis `corpus/src/*.md` par `python scripts/build_corpus.py`. Les PDF contiennent du texte sélectionnable.

| document_id | Objet | Catégorie | Type d'arnaque | Niveau d'accès |
|---|---|---|---|---|
| `guide_general_prevention` | Principes généraux pour annonces et messageries | general | aucun | user, moderator |
| `fiche_acompte_avant_visite` | Repérer une demande d'acompte avant toute rencontre | general | acompte_avant_visite | user, moderator |
| `fiche_prix_bas_urgence` | Distinguer bonne affaire et pression artificielle | general | prix_bas_urgence | user, moderator |
| `fiche_faux_vendeur_distance` | Repérer transporteur fictif et refus de rencontre | general | faux_vendeur_distance | user, moderator |
| `fiche_faux_lien_paiement_livraison` | Vérifier les liens reçus dans une messagerie | general | faux_lien_paiement_livraison | user, moderator |
| `fiche_fausse_preuve_paiement` | Ne pas se fier à une capture de virement | general | fausse_preuve_paiement | user, moderator |
| `fiche_annonce_copiee` | Repérer texte et photos réutilisés sous plusieurs comptes | general | annonce_copiee | user, moderator |
| `guide_voitures_occasion` | Vérifications avant d'acheter une voiture d'occasion | voitures | aucun | user, moderator |
| `guide_telephones_electronique` | Vérifications avant d'acheter un téléphone ou un appareil électronique | telephones | aucun | user, moderator |
| `guide_location_immobiliere` | Vérifications avant de louer un logement | immobilier | aucun | user, moderator |
| `fiche_paiement_securise` | Choisir un moyen de paiement traçable | paiement | aucun | user, moderator |
| `fiche_remise_main_propre` | Organiser une rencontre et une vérification sereines | paiement | aucun | user, moderator |
| `fiche_contre_exemples_legitimes` | Éviter de confondre signal de risque et certitude | general | aucun | user, moderator |
| `fiche_comment_signaler` | Procédure générique de signalement | procedure | aucun | user, moderator |
| `mod_proc_traitement_signalements` | Procédure interne fictive de modération | moderation | aucun | moderator |
| `mod_grille_priorisation` | Grille interne fictive de priorisation | moderation | aucun | moderator |

Les deux derniers documents sont réservés au rôle `moderator` : ils servent à vérifier que le filtre d'accès est appliqué avant la récupération et revérifié avant l'affichage.
