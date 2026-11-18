# Rapport de mise en place de l'environnement — SafeAnnonce

> Date : 2026-11-17 / 2026-11-18. Session **uniquement environnement** : aucun code applicatif, aucun corpus, aucun pipeline créé.
> Toutes les mesures ci-dessous ont été relevées pendant cette session ; elles ne sont pas des garanties de performance.

## 1. Décisions appliquées

- Python **3.12.10** dans un environnement virtuel dédié `.venv` (`py -3.12 -m venv .venv`) ; Python 3.14 du système non utilisé.
- Backend VLM par défaut : Ollama local avec `qwen2.5vl:3b` quantifié.
- Qdrant en mode local intégré (`qdrant-client` installé, aucun conteneur démarré).
- Git initialisé sur `master`, deux commits (voir §2).
- Tesseract reporté à la V2, choix du bot Telegram reporté à la V4 : non installés.

## 2. Versions exactes installées

| Composant | Version |
|---|---|
| OS | Windows 11 Professionnel, build 26300, x64, `fr-FR` |
| Python (venv) | 3.12.10 |
| pip (venv) | 26.3 |
| Git | 2.55.0.windows.5 |
| Docker / Compose | 29.8.0 / v5.5.1 (présents, non utilisés) |
| Ollama | 0.40.16 (binaire `C:\Users\user\AppData\Local\Programs\Ollama\ollama.exe`) |
| Modèle VLM | `qwen2.5vl:3b`, identifiant `fb90415cde1e`, 3,2 Go, `model_format=gguf`, `model_family=qwen25vl`, `model_type=3.8B`, `file_type=Q4_K_M` |
| Torch | 2.15.0+cpu (index `https://download.pytorch.org/whl/cpu`, **aucun CUDA**) |

Dépendances V1 épinglées dans `requirements.txt` : `torch==2.15.0+cpu`, `fastapi==0.163.2`, `uvicorn[standard]==0.54.0`, `streamlit==1.67.0`, `pydantic==2.14.3`, `langchain==1.5.0`, `langchain-community==0.4.2`, `langchain-text-splitters==1.1.3`, `langgraph==1.2.22`, `qdrant-client==1.20.0`, `PyMuPDF==2.1`, `sentence-transformers==6.3.0`, `pytest==9.2.0`, `python-dotenv==1.2.4`, `PyYAML==6.0.3`.

Verrouillage complet : `requirements.lock.txt` (113 paquets, sortie de `pip freeze`, dont `transformers==5.23.0`, `pillow==13.0.0`, `numpy==2.5.5`, `onnxruntime==1.32.0`). `transformers` et `Pillow` sont venus **transitivement** de `sentence-transformers` et `Streamlit`, pas comme backends VLM. CLIP, MLflow, `imagehash`, `bitsandbytes`, `accelerate` et Tesseract n'ont pas été installés.

Commits Git : `f2311fe chore: initial project setup`, puis `0a8f772 chore: pin V1 dependencies`. `.env`, `.venv/`, `models/`, `data/` et les caches sont exclus via `.gitignore`.

## 3. Espace disque (lecteur `C:`unique, 237,38 GiB)

| Moment | Libre (GiB) |
|---|---|
| Phase A, avant toute modification | 33,85 |
| Après création du `.venv` et des paquets V1 | 26,21 |
| Après premier `ollama pull` échoué (partiel ~2,98 GiB) | 21,87 |
| Après deuxième tentative échouée | 21,15 |
| Avant nettoyage de l'installateur temporaire | 19,47 |
| Après suppression de l'installateur Ollama (1,73 GiB) | 21,20 |
| Après téléchargement direct du calque du modèle | 18,08 |
| **Final** | **17,96** |

Occupation mesurée : `.venv` 1,522 GiB ; cache Hugging Face 4,251 GiB (26 fichiers) ; cache Ollama 2,981 GiB (19 fichiers) ; cache pip 2,611 GiB. Le reste (~4,5 GiB) n'a pas été attribué précisément (fichiers de page, temporaires Windows, artefacts de téléchargement). **Le seuil de 20 GiB fixé en Phase A est désormais franchi.**

## 4. Configuration des caches

Variables positionnées au niveau **utilisateur** (persistantes) et documentées dans `.env.example`, avec les mêmes valeurs dans `.env` (non versionné) :

```
OLLAMA_MODELS=C:\Users\user\.cache\ollama\models
HF_HOME=C:\Users\user\.cache\huggingface
HUGGINGFACE_HUB_CACHE=C:\Users\user\.cache\huggingface\hub
HF_ASSETS_CACHE=C:\Users\user\.cache\huggingface\assets
```

Dossiers créés et vérifiés. Le dossier `C:\Users\user\.ollama\models` contenait **0 fichier / 0 octet** avant le premier téléchargement : aucun modèle préexistant n'a été réutilisé ni supprimé. Les fichiers partiels générés par les tentatives infructueuses ont été **déplacés** (jamais supprimés) vers le cache configuré.

## 5. Mesures

### BGE-M3 (`BAAI/bge-m3`, `sentence-transformers` 6.3.0, CPU)

- Phrase de test : « Le vendeur demande un acompte avant la visite du logement. »
- **Premier passage (téléchargement + chargement + embedding)** : chargement 2 347,27 s, embedding 1,34 s. Le temps de chargement inclut le téléchargement réseau (~2,2 Go à environ 1 Mo/s).
- **Deuxième passage (cache chaud, `HF_HUB_OFFLINE=1`)** : chargement 2,06 s, embedding 0,33 s.
- Dimension de l'embedding : **1024**.
- Mémoire (RSS du processus Python) : 420,6 Mo avant → 754,6 Mo après chargement → **1 917,4 Mo** après embedding.
- Espace disque occupé par le cache HF : **4,251 GiB**. Avertissement Hugging Face : symlinks non supportés sur ce profil Windows → mode de cache dégradé, occupant davantage d'espace.
- Avertissement : requêtes non authentifiées vers le Hub (aucun `HF_TOKEN` utilisé, aucun secret introduit).

### Ollama `qwen2.5vl:3b` (texte seul)

- Invitation : « Réponds en une phrase : que signifie le mot acompte ? »
- **Premier appel (modèle non encore chargé)** : **18,0 s**, 35 tokens de prompt, 34 tokens générés.
- **Deuxième appel (modèle déjà en mémoire)** : **3,65 s**.
- Mémoire (RSS de `llama-server` + `ollama`) : 3 300,7 Mo avant → pic 3 300,8 Mo → 3 300,8 Mo après, soit environ **3,1 GiB**.
- Réponse obtenue : « L'acompte est une somme d'argent versée à l'avance pour un service ou un produit, avant la livraison ou la livraison. » (répétition de « livraison » : qualité perfectible.)
- L'affichage PowerShell montre des accents altérés (encodage console) ; la chaîne renvoyée par l'API JSON est correcte.
- Aucun test multimodal image n'a été fait : hors périmètre de cette session.

## 6. Échecs et contournements

1. `winget install Ollama.Ollama` a dépassé un délai de 10 min (installateur de 1,73 Gio). Contournement : téléchargement avec reprise via `curl -C -`, puis installation silencieuse ; le processus installateur est resté bloqué mais l'installation a bien abouti (binaire présent, version 0.40.16). L'installateur temporaire a ensuite été supprimé (hors dossier `.ollama\models`).
2. Trois `ollama pull qwen2.5vl:3b` ont échoué sur le CDN Cloudflare R2 (EOF puis `no such host`). Contournement : récupération du manifest via `https://registry.ollama.ai/v2/library/qwen2.5vl/manifests/3b`, téléchargement du calque de 3 200 614 720 octets via `curl -C -`, vérification **SHA-256 de tous les calques**, puis assemblage manuel dans le cache Ollama. Le modèle est reconnu par `ollama list` et répond.
3. Le serveur Ollama lancé par l'application tray n'avait pas hérité de `OLLAMA_MODELS` ; les premiers fichiers sont allés dans `C:\Users\user\.ollama\models`. Contournement : arrêt du tray/serveur, déplacement des fichiers, redémarrage de `ollama.exe serve` avec la variable explicite.
4. `transformers` et `Pillow` sont présents bien que non demandés explicitement : dépendances transitives de `sentence-transformers` et `Streamlit`. Aucun backend VLM `transformers` n'a été installé ni utilisé.
5. Tesseract, Docker, CLIP, MLflow et le bot Telegram n'ont pas été installés, conformément aux décisions validées.

## 7. Risques restants

- Espace disque réduit à **17,96 GiB** : marge insuffisante pour la V2 (images Docker, OCR, corpus, éventuel reranker). Prévoir de libérer au moins 10 GiB.
- Débit réseau observé de 1 à 2 Mo/s : chaque nouveau modèle coûte 30 à 45 min de téléchargement.
- **Assemblage manuel du modèle Ollama** : fonctionne maintenant, mais reste sensible à une mise à jour d'Ollama ou d'un changement de format de cache ; à remplacer par un `ollama pull` natif dès que le CDN sera stable.
- Le redémarrage en session fraîche n'a pas été vérifié : les variables utilisateur sont positionnées, mais le comportement du tray Ollama au prochain login reste à confirmer.
- RAM : environ 3,1 GiB pour le VLM et 1,9 GiB pour BGE-M3 pendant l'embedding, sur 15,73 GiB installés mais seulement 1,62 GiB libres au départ. Le cumul avec l'OS et les navigateurs peut devenir critique.
- Vitesse VLM : 3,65 s à chaud sur une phrase courte en texte seul ; aucune mesure sur image ni sur les 60 s du budget applicatif.
- Aucun test fonctionnel de l'API, de LangGraph, de Qdrant en mode local, ni des règles de citation : ces éléments restent à valider quand le code applicatif sera écrit.

## 8. Résumé (12 lignes maximum)

1. Environnement V1 installé : Python 3.12.10 dans `.venv`, torch 2.15.0+cpu, 15 dépendances épinglées + lock de 113 paquets.
2. Git initialisé ; commits `f2311fe chore: initial project setup` et `0a8f772 chore: pin V1 dependencies`.
3. Caches Hugging Face et Ollama redirigés vers `C:` via variables utilisateur, `.env` et `.env.example`.
4. Ollama 0.40.16 installé ; `qwen2.5vl:3b` présent, testé en texte seul (18,0 s à froid, 3,65 s à chaud).
5. Mémoire VLM mesurée à ~3 300 Mo RSS ; réponse correcte mais répétitive.
6. BGE-M3 testé : embedding 1024 dimensions, 0,33 s à chaud, ~1 917 Mo RSS.
7. `ollama pull` a échoué trois fois (CDN) ; modèle assemblé via registre + curl avec SHA-256 vérifiés.
8. Espace disque : 33,85 → 17,96 GiB libres ; seuil des 20 GiB franchi, marge insuffisante pour la V2.
9. Rien n'a été supprimé dans `.ollama\models` (0 fichier avant téléchargement) ; partiels déplacés vers le cache configuré.
10. Tesseract, Docker, CLIP, MLflow et le bot Telegram non installés, conformément aux reports validés.
11. Aucun code applicatif, corpus ou pipeline créé ; seul `docs/setup_report.md` s'ajoute.
12. Risques : réseau lent, assemblage manuel du VLM, RAM/disque serrés, redémarrage en session fraîche non vérifié.
