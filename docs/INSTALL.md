# Installation — SafeAnnonce

> Date du test : 2026-11-30. Ce rapport consigne une tentative réelle d'installation dans un environnement Python propre, hors du dépôt. Les résultats négatifs sont conservés tels quels.

## 1. Environnement observé

| Élément | Valeur observée |
|---|---|
| `python --version` global | `Python 3.14.0` |
| `py -3.12 --version` | `Python 3.12.10` |
| Environnement propre utilisé | `C:\Users\user\AppData\Local\Temp\opencode\clean_venv` |
| Python du venv propre | `3.12.10` |
| pip du venv propre | `25.0.1` |
| Espace libre initial | `1 112 788 992` octets (environ 1,11 Go) |
| Espace libre après échec | `272 633 856` octets, puis `270 225 408` octets |
| Taille du venv propre partiel | 629,59 Mio |
| Taille du cache pip mesuré | 389,89 Mio |

Le `python` global pointe vers 3.14.0 : les commandes du projet doivent utiliser `py -3.12` ou l'interpréteur explicite du venv.

## 2. Commandes exécutées et résultats

### 2.1 Création du venv propre

```powershell
& "C:\Users\user\AppData\Local\Programs\Python\Python312\python.exe" -m venv "C:\Users\user\AppData\Local\Temp\opencode\clean_venv"
```

Résultat : venv créé, Python 3.12.10 et pip 25.0.1 confirmés.

### 2.2 Installation depuis `requirements.txt`

```powershell
& "C:\Users\user\AppData\Local\Temp\opencode\clean_venv\Scripts\python.exe" -m pip install -r "C:\Users\user\Desktop\RAG\requirements.txt"
```

Échec réel :

```text
ERROR: Could not find a version that satisfies the requirement torch==2.15.0+cpu (from versions: 2.15.0)
ERROR: No matching distribution found for torch==2.15.0+cpu
```

Cause observée : l'index PyPI par défaut expose `2.15.0` mais pas la variante locale `2.15.0+cpu`. Le README initial utilisait cette commande : il est corrigé pour utiliser l'index PyTorch CPU puis le lock.

### 2.3 Installation de PyTorch depuis l'index CPU

Première tentative avec le cache pip :

```powershell
& "C:\Users\user\AppData\Local\Temp\opencode\clean_venv\Scripts\python.exe" -m pip install --index-url https://download.pytorch.org/whl/cpu "torch==2.15.0+cpu"
```

Échec réel : la validation du hash d'une roue téléchargée a échoué. Le message détaillé n'a pas été conservé dans la sortie visible ; seul le type d'erreur est affirmé ici.

Nouvelle tentative sans cache :

```powershell
& "C:\Users\user\AppData\Local\Temp\opencode\clean_venv\Scripts\python.exe" -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu "torch==2.15.0+cpu"
```

Résultat : succès. Vérification :

```text
PYTHON=3.12.10
TORCH=2.15.0+cpu
```

Un avertissement NumPy mineur est émis par PyTorch parce que NumPy n'était pas encore installé à ce stade.

### 2.4 Installation depuis `requirements.lock.txt`

```powershell
& "C:\Users\user\AppData\Local\Temp\opencode\clean_venv\Scripts\python.exe" -m pip install -r "C:\Users\user\Desktop\RAG\requirements.lock.txt"
```

Échec réel pendant les téléchargements :

```text
OSError: [Errno 28] No space left on device
```

État après l'échec : 11 distributions seulement présentes sur les 133 exigées par le lock ; 122 manquantes. `pip check` répond `No broken requirements found`, ce qui signifie seulement qu'aucune dépendance installée n'est cassée : ce n'est pas une preuve d'installation complète.

Les étapes suivantes n'ont donc **pas** pu être validées depuis l'environnement propre : génération du corpus, ingestion, génération des images, téléchargement du reranker et suite pytest.

## 3. Procédure validée après libération d'espace

`requirements.txt` contient désormais `--extra-index-url https://download.pytorch.org/whl/cpu`, ce qui permet à `pip install -r requirements.txt` de trouver `torch==2.15.0+cpu` sans commande séparée.

Environnement de test réel : `C:\Users\user\AppData\Local\Temp\rag_clean_venv_v4`, Python 3.12.10, libre avant installation 8,150 Gio.

```powershell
& "C:\Users\user\AppData\Local\Programs\Python\Python312\python.exe" -m venv "C:\Users\user\AppData\Local\Temp\rag_clean_venv_v4"
& "C:\Users\user\AppData\Local\Temp\rag_clean_venv_v4\Scripts\python.exe" -m pip install --no-cache-dir --progress-bar off -r "C:\Users\user\Desktop\RAG\requirements.txt"
& "C:\Users\user\AppData\Local\Temp\rag_clean_venv_v4\Scripts\python.exe" -m pip check
& "C:\Users\user\AppData\Local\Temp\rag_clean_venv_v4\Scripts\python.exe" -m pytest -q
```

Résultats observés :

```text
PYTHON=3.12.10
TORCH=2.15.0+cpu
No broken requirements found.
63 passed in 35.10s
FREE_AFTER_INSTALL_GIB=5.994
```

La première tentative d'installation a été interrompue par la limite de temps de l'outil après 900 000 ms, avec 88 distributions présentes mais `torch` absent. La même commande a été reprise avec une limite de 1 800 000 ms et a terminé normalement ; aucun changement de dépendance n'a été nécessaire entre les deux.

`requirements.lock.txt` a été régénéré depuis cet environnement avec `pip freeze --exclude-editable`, puis l'en-tête `--extra-index-url` a été conservé. Un `pip install --dry-run -r requirements.lock.txt` a ensuite rapporté toutes les exigences comme déjà satisfaites.

Le venv propre a été supprimé après vérification : libre avant suppression 7,478 Gio, après suppression 7,771 Gio, `CLEAN_VENV_REMOVED=True`.

La suite de sécurité par thème peut toujours être lancée depuis le venv de travail :

```powershell
powershell -File .\scripts\run_security_tests.ps1
```

## 4. Intégrité après nettoyage disque

- `git status --short` vide, `git fsck --no-progress` sans erreur, tag `v3` présent.
- `PRAGMA integrity_check` remplace `ok` pour `data/sqlite/safeannonce_checkpoints.db` et `data/sqlite/mcp_moderation.db`.
- Qdrant local n'a pas pu être ouvert directement car une instance active détient `data\qdrant\.lock`. Une copie sans `.lock` a été ouverte : collections `safeannonce_v1` (113 points) et `safeannonce_v2_images` (43 points), puis copie supprimée.
- `ollama list` montre `qwen2.5vl:3b` (`fb90415cde1e`, 3,2 Go).
- Chargements offline réussis : BGE-M3 `(1, 1024)`, CLIP `(1, 512)`, CLIP multilingue `(1, 512)`, reranker `(1,)`.
- `pytest -q` dans le venv de travail : 63 passed in 40.33s.

## 5. Ce qui reste à confirmer

- Les scripts `scripts/build_corpus.py`, `scripts/ingest.py`, `tools/generate_images.py` et `scripts/download_reranker.py` n'ont pas été rejoués dans le venv propre : les données et modèles déjà générés ont été conservés et vérifiés séparément.
- `scripts/run_security_tests.ps1` n'a pas été rejoué dans le venv propre, mais ses 46 tests sont inclus dans les 63 tests pytest qui y ont réussi.
- Le venv de travail existant `C:\Users\user\Desktop\RAG\.venv` reste l'environnement de référence pour les mesures déjà rapportées ; il ne doit pas être confondu avec le venv propre utilisé pour cette validation.
- Aucune mesure ci-dessus n'est une garantie : elle décrit uniquement cette machine, ce jour, avec les caches et modèles présents.
