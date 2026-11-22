# Audit disque V2B — diagnostic sans suppression

- Généré le : 2026-11-22.
- Espace libre relevé au premier contrôle V2B : **2,92 GiB**.
- Espace libre relevé pendant ce diagnostic : **6,90 GiB** ; la variation vient d’activités extérieures au dépôt, aucune suppression n’a été effectuée ici.
- Référence historique donnée par l’utilisateur : **15,58 GiB libres** à la fin de la V1.
- Écart de consommation entre la fin de V1 et le point bas : **12,66 GiB** ; entre la fin de V1 et la mesure actuelle : **8,68 GiB**.

## 15 plus gros consommateurs mesurés

Les éléments du cache Hugging Face se chevauchent avec les lignes « par format » ci-dessous : ne pas additionner les deux tableaux.

| # | Emplacement | Taille | Remarque |
|---:|---|---:|---|
| 1 | `C:\Users\user\.cache\huggingface\hub\models--sentence-transformers--clip-ViT-B-32-multilingual-v1` | 4,904 GiB | Modèle ajouté pour la V2B ; contient de nombreux formats redondants. |
| 2 | `C:\Users\user\.cache\huggingface\hub\models--BAAI--bge-m3` | 4,251 GiB | Déjà utilisé en V1 ; deux révisions présentes, toutes deux référencées. |
| 3 | `C:\Users\user\.cache\ollama\models` | 2,981 GiB | Modèle `qwen2.5vl:3b`, interdit de suppression. |
| 4 | `C:\Users\user\AppData\Local\pip\cache\http-v2` | 2,613 GiB | Cache pip téléchargé ; suppression autorisée par l’utilisateur. |
| 5 | `C:\Users\user\Desktop\RAG\.venv` | 1,532 GiB | Interdit de suppression. |
| 6 | `C:\Users\user\.cache\huggingface\hub\models--sentence-transformers--clip-ViT-B-32` | 1,129 GiB | Modèle ajouté pour la V2B. |
| 7 | `C:\Users\user\AppData\Local\Temp\DockerDesktopUpdates` | 0,399 GiB | Temp extérieur au dépôt ; non supprimé à ce stade. |
| 8 | `C:\Users\user\AppData\Local\Temp\vscode-stable-user-x64` | 0,269 GiB | Temp extérieur au dépôt ; non supprimé à ce stade. |
| 9 | `C:\Users\user\AppData\Local\Temp\1C5BD13E-0FA9-4EE3-AD9E-064A047F7C95` | 0,035 GiB | Temp extérieur au dépôt. |
| 10 | `C:\Users\user\AppData\Local\Temp\opencode` | 0,018 GiB | Temp de session. |
| 11 | `C:\Users\user\AppData\Local\Temp\Diagnostics` | 0,008 GiB | Temp système. |
| 12 | `C:\Users\user\AppData\Local\Temp\DiagOutputDir` | 0,004 GiB | Temp système. |
| 13 | `C:\Users\user\Desktop\RAG\data` | 0,003 GiB | Données du projet, interdites de suppression. |
| 14 | `C:\Users\user\AppData\Local\Temp\node-compile-cache` | 0,003 GiB | Cache Node. |
| 15 | `C:\Users\user\Desktop\RAG\logs` | ~0 GiB | Journaux du projet, interdits de suppression. |

Autres mesures : `C:\Users\user\Desktop\RAG\corpus` ~0 GiB, `models\` absent, `docs\` ~0 GiB, `src\` ~0 GiB.

## Cache Hugging Face par dépôt

| Dépôt | Taille | Révisions | Références |
|---|---:|---|---|
| `sentence-transformers/clip-ViT-B-32-multilingual-v1` | 4,904 GiB | `58edf8cada9e398793dca955574a48cbb7f18be2` | `main` uniquement. |
| `BAAI/bge-m3` | 4,251 GiB | `5617a9f61b028005a4858fdac845db406aefb181`, `9a0624b896d81da7492a910ffa53731274b6cf3d` | `main` et `refs/pr/130` ; **les deux sont référencées**, donc non supprimables selon la règle donnée. |
| `sentence-transformers/clip-ViT-B-32` | 1,129 GiB | `327ab6726d33c0e22f920c83f2ff9e4bd38ca37f` | `main` uniquement. |

## Cache Hugging Face par format

| Format | Taille | Fichiers | Usage réel dans le projet |
|---|---:|---:|---|
| PyTorch / safetensors | 6,364 GiB | 9 | Utilisé par BGE-M3 et CLIP ; à conserver. |
| ONNX | 2,763 GiB | 9 | Non utilisé par le projet ; candidat autorisé à la suppression. |
| OpenVINO | 0,629 GiB | 4 | Non utilisé par le projet ; candidat autorisé à la suppression. |
| TensorFlow `.h5` | 0,502 GiB | 1 | Non utilisé par le projet ; candidat autorisé à la suppression. |
| Autres (tokenizers, configs, README) | 0,025 GiB | 67 | À conserver. |

Détail par dépôt :

| Dépôt | Format | Taille |
|---|---|---:|
| CLIP multilingue | ONNX | 2,763 GiB |
| CLIP multilingue | PyTorch / safetensors | 1,007 GiB |
| CLIP multilingue | OpenVINO | 0,629 GiB |
| CLIP multilingue | TensorFlow `.h5` | 0,502 GiB |
| CLIP multilingue | Autres | 0,003 GiB |
| CLIP ViT-B-32 | PyTorch / safetensors | 1,127 GiB |
| CLIP ViT-B-32 | Autres | 0,001 GiB |
| BGE-M3 | PyTorch / safetensors | 4,230 GiB |
| BGE-M3 | Autres | 0,021 GiB |

## Attribution prudente des ~12 GiB consommés depuis la V1

- Attribution certaine ou quasi certaine :
  - dépôts CLIP ajoutés pour la V2B : **6,033 GiB** ;
  - cache pip `http-v2` : **2,613 GiB** ;
  - temp cumulé mesuré : environ **0,914 GiB**.
- Attribution probable mais non prouvée par les seules tailles :
  - deuxième révision BGE-M3 `9a0624…` : environ **2,12 GiB**. Elle est référencée par `refs/pr/130`, donc elle ne sera pas supprimée.
- Somme de ces éléments : environ **11,68 GiB**, proche des **12,66 GiB** observés au point bas. L’écart peut venir de la variation du cache système, de la mesure arrondie des révisions BGE ou d’activités hors dépôt.
- Le modèle Ollama, le `.venv`, `data/`, `corpus/`, `models/` et `logs/` ne sont pas comptés comme nouvelle consommation V2B : ils étaient déjà nécessaires avant la fin de la V1 ou appartiennent au projet.

## Conclusion du diagnostic

- Aucun fichier n’a été supprimé pour produire ce rapport.
- Les suppressions autorisées par l’utilisateur et techniquement sans ré-téléchargement de poids utiles sont : ONNX, OpenVINO, TensorFlow/`.h5`, Flax/`.msgpack` dans le cache HF, et `pip cache purge`.
- La révision `refs/pr/130` de BGE-M3 est référencée : en cas de doute, elle reste en place.
