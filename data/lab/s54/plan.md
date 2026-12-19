# S54 - Plan pour brancher le reste des IA

Etat au 15 decembre 2026 : 96 declarations, 26 organes actifs, 24 organes non executes, 26 enseignants, 20 reserves. Aucune fusion de poids ; chaque etape respecte les trois portes S48 (declare, isole, ablatable)
et le test d'identite 8/8 du coeur S40.

## Etape 1 - Terminer les organes directs (24 organes non executes)

### audio

| Organe | Format | Blocage mesure | Action proposee |
|---|---|---|---|
| `s51/audiogen-medium` | bin | format .bin AudioGen sans bibliotheque audiocraft installee | ecrire un executeur local dedie (sans installation) ou garder non execute |
| `s51/audioldm2-large` | safetensors | pipeline AudioLDM2 personnalise sans diffusers installe | ajouter une implementation locale de l'architecture, ou garder l'organe en reserve |
| `s51/musicgen-large` | bin | format .bin MusicGen sans bibliotheque audiocraft installee | ecrire un executeur local dedie (sans installation) ou garder non execute |

### embodied

| Organe | Format | Blocage mesure | Action proposee |
|---|---|---|---|
| `s50/smolvla` | safetensors | politique LeRobot SmolVLA sans runtime local installe | ecrire un executeur local dedie (sans installation) ou garder non execute |
| `s51/act-aloha` | safetensors | politique LeRobot ACT sans runtime local installe | ecrire un executeur local dedie (sans installation) ou garder non execute |
| `s51/diffusion-policy` | safetensors | politique de diffusion personnalisee (CNN+DDPM) sans runtime local | ajouter une implementation locale de l'architecture, ou garder l'organe en reserve |

### langage

| Organe | Format | Blocage mesure | Action proposee |
|---|---|---|---|
| `s52/qwen2.5-7b-abliterated` | gguf | quantification GGUF Q4_0_4_4 (type 31) supprimee de llama.cpp 0.3.37 (TYPE_Q4_0_4_4 REMOVED) : chargement impossible ; conversion de poids non faite | garder non execute, ou obtenir une conversion Q4_0 du meme modele (non faite ici) |

### temps

| Organe | Format | Blocage mesure | Action proposee |
|---|---|---|---|
| `s50/chronos-2` | safetensors | classe Chronos2 absente de transformers 5.27.1 ; AutoModel a charge T5Model, sans tete de prevision | ajouter une implementation locale de l'architecture, ou garder l'organe en reserve |

### vision

| Organe | Format | Blocage mesure | Action proposee |
|---|---|---|---|
| `s50/paddleocr-vl` | paddle, safetensors | format Paddle (.pdiparams/.pdmodel) et architecture PaddleOCRVL sans executeur local | ecrire un executeur local dedie (sans installation) ou garder non execute |

### vision-3d

| Organe | Format | Blocage mesure | Action proposee |
|---|---|---|---|
| `s50/da3-base` | safetensors | architecture Depth Anything 3 personnalisee (config sans model_type) non prise en charge | ajouter une implementation locale de l'architecture, ou garder l'organe en reserve |
| `s50/da3-small` | safetensors | architecture Depth Anything 3 personnalisee (config sans model_type) non prise en charge | ajouter une implementation locale de l'architecture, ou garder l'organe en reserve |
| `s51/depth-pro` | safetensors | processeur DepthPro exige torchvision (absent, aucune installation autorisee) | ecrire un pre-traitement manuel equivalent (comme RF-DETR) ou garder non execute |
| `s51/video-depth-anything-small` | pth | format .pth personnalise sans code local executable | ajouter une implementation locale de l'architecture, ou garder l'organe en reserve |

### vlm

| Organe | Format | Blocage mesure | Action proposee |
|---|---|---|---|
| `s50/minicpm-v-4` | safetensors | architecture VLM MiniCPMV personnalisee non prise en charge (8,12 Go) | ajouter un worker multimodal local (llama_cpp mtmd ou transformers) qui charge le projecteur declare |
| `s50/qwen3-vl-8b` | gguf | GGUF multimodal : llama_cpp 0.3.37 local ne charge pas le projecteur mmproj | ajouter un worker multimodal local (llama_cpp mtmd ou transformers) qui charge le projecteur declare |
| `s51/minicpm-v-2.6` | gguf | GGUF multimodal : llama_cpp local ne charge pas le projecteur mmproj | ajouter un worker multimodal local (llama_cpp mtmd ou transformers) qui charge le projecteur declare |
| `s51/pelican-vl-7b` | gguf | GGUF multimodal : llama_cpp local ne charge pas le projecteur mmproj | ajouter un worker multimodal local (llama_cpp mtmd ou transformers) qui charge le projecteur declare |
| `s51/qwen2.5-vl-7b` | gguf | GGUF multimodal : llama_cpp local ne charge pas le projecteur mmproj | ajouter un worker multimodal local (llama_cpp mtmd ou transformers) qui charge le projecteur declare |

### voix

| Organe | Format | Blocage mesure | Action proposee |
|---|---|---|---|
| `s50/kokoro-82m` | pt, pth | format PyTorch .pth/.pt sans module kokoro local | ecrire un executeur local dedie (sans installation) ou garder non execute |
| `s50/qwen3-asr-0.6b` | safetensors | poids qwen3_asr incompatibles avec l'implementation transformers 5.27.1 (cles thinker.* non chargees, poids manquants) | ajouter une implementation locale de l'architecture, ou garder l'organe en reserve |
| `s50/qwen3-tts-0.6b` | safetensors | classe Qwen3TTS absente de transformers 5.27.1 | ajouter une implementation locale de l'architecture, ou garder l'organe en reserve |
| `s51/f5-tts` | pt, safetensors | architecture F5-TTS personnalisee sans code local executable | ajouter une implementation locale de l'architecture, ou garder l'organe en reserve |
| `s51/faster-whisper-large-v3` | bin | format CTranslate2 .bin sans module ctranslate2 installe | ecrire un executeur local dedie (sans installation) ou garder non execute |
| `s51/xtts-v2` | pth | format Coqui XTTS .pth sans module TTS local | ecrire un executeur local dedie (sans installation) ou garder non execute |

## Etape 2 - Distiller avec les 26 enseignants

Regle : un enseignant n'est jamais appele comme organe direct. Il montre des sorties sur des entrees
declarees ; l'eleve est entraine separement ; aucun tenseur de l'enseignant n'est copie (protocole S48).
Ordre propose, par domaine et par valeur pedagogique ; chaque session future choisit un seul professeur
et scelle son jeu de test avant de l'appeler.

- **embodied** : `s50/gr00t-n1.6-3b`
- **image** : `s51/qwen-image-2.1`
- **langage** : `s50/gpt-oss-20b`, `s50/hermes-4-14b`, `s50/qwen3-30b-a3b`, `s51/deepseek-v4-flash-abliterated`, `s51/gemma-4-31b`, `s51/mistral-small-24b-abliterated`, `s51/qwen3-14b-abliterated`, `s51/qwen3.8-27b-abliterated`, `s52/gemma-4-26b-heretic`, `s52/gemma-4-31b-heretic`, `s52/lfm2.5-24b-uncensored`, `s52/qwen4-35b-a3b-abliterated`
- **vision-3d** : `s50/mast3r`, `s50/unidepth-vitb14`, `s50/unidepth-vits14`, `s50/vggt-1b`
- **vlm** : `s50/vjepa2-vitl`, `s51/gemma-3-27b`, `s51/llama-3.2-11b-vision-abliterated`, `s51/smolvlm2-2.2b`, `s52/qwen2.5-vl-7b-abliterated`
- **voix** : `s50/fun-cosyvoice3`, `s50/qwen3-asr-1.7b`, `s50/qwen3-tts-1.7b`

## Etape 3 - Reserves (20) : ne pas appeler sans decision

Les reserves restent declarees et hors service. Pour chaque reserve, une session dediee doit decider :
regle de licence, doublon avec un organe actif, ou budget. Aucune n'est appelee pendant S54.

- `s50/ace-step`, `s50/clap-large`, `s50/dolphin3-llama-8b`, `s50/dots-ocr`, `s50/metric3d-large`, `s50/octo-base`, `s50/octo-small`, `s50/openvla-7b`, `s50/smollm3-3b`, `s50/whisper-large-v3-turbo`, `s51/chroma`, `s51/flux-text-encoders`, `s51/flux-vae`, `s51/flux1-dev`, `s51/juggernaut-xl-v9`, `s51/ltx-video`, `s51/pony-v6-xl`, `s51/sdxl-base`, `s51/wan2.2-ti2v-5b`, `s51/z-image-turbo`

## Etape 4 - Regles invariables

1. Un poids sans manifeste complet (nom, revision, source, SHA256, taille, licence, loi 9) est refuse.
2. Aucune fusion de poids d'organe avec Numenia (S48 section 5.4) ; le systeme reste un orchestrateur.
3. Chaque nouvel organe ajoute un worker isole, une preuve d'appel, une ablation de service et le hash
   du coeur S40 inchange (8/8).
4. Aucune installation (`pip install`) : si un format exige un runtime absent, l'organe reste non execute.
5. Aucun chiffre de qualite sans tache nommee et sans jeu de test scelle.
