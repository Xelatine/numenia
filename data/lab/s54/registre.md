# S54 - Registre unique des 96 IA declarees

Date : 2026-12-15. Source anatomique : `data/lab/s53/anatomie.json`.
Total : **96** declarations. Actifs : **26**. Organes non executes : **24**. Enseignants : **26**. Reserves : **20**.

Aucune fusion de poids. Un organe n'est actif qu'apres un appel mesure dans un worker isole.

## 1. Organes actifs (appeles et mesures)

| Organe | Domaine | Capacite | Poids | Sensibilite entree | Ablation de service |
|---|---|---|---|---|---|
| `s50/clap-htsat` | audio | `audio.texte` | 614.5 Mo | oui | oui |
| `s50/dav2-small` | vision-3d | `image.profondeur` | 99.2 Mo | oui | oui |
| `s50/dinov2-base` | vision | `vecteur.image` | 346.3 Mo | oui | oui |
| `s50/dinov2-small` | vision | `vecteur.image` | 88.2 Mo | oui | oui |
| `s50/gemma-4-12b` | langage | `texte.generer` | 7121.9 Mo | oui | oui |
| `s50/granite-guardian-3.2-5b` | securite | `securite.filtrer` | 3510.1 Mo | oui | oui |
| `s50/ornith-9b-uncensored` | langage | `texte.generer` | 5629.1 Mo | oui | oui |
| `s50/parakeet-tdt-0.6b-v3` | voix | `audio.transcription` | 5731.6 Mo | oui | oui |
| `s50/qwen2.5-coder-7b` | code | `code.generer` | 4683.1 Mo | oui | oui |
| `s50/qwen3-4b` | langage | `texte.generer` | 2497.3 Mo | oui | oui |
| `s50/qwen3-8b` | langage | `texte.generer` | 5027.8 Mo | oui | oui |
| `s50/qwen3-embedding-0.6b` | memoire | `vecteur.texte` | 1191.6 Mo | oui | oui |
| `s50/rf-detr-base` | vision | `image.detection` | 128.8 Mo | oui | oui |
| `s50/rf-detr-large` | vision | `image.detection` | 135.8 Mo | oui | oui |
| `s50/sam2.1-large` | vision | `image.segmentation` | 897.9 Mo | oui | oui |
| `s50/sam2.1-small` | vision | `image.segmentation` | 184.3 Mo | oui | oui |
| `s50/seed-coder-8b` | code | `code.generer` | 5071.4 Mo | oui | oui |
| `s50/siglip2-so400m` | vision | `image.texte` | 4544.1 Mo | oui | oui |
| `s51/gemma-4-e4b-heretic` | langage | `texte.generer` | 6326.8 Mo | oui | oui |
| `s51/llama-3.1-8b-abliterated` | langage | `texte.generer` | 4920.7 Mo | oui | oui |
| `s51/phi-4-mini` | langage | `texte.generer` | 2491.9 Mo | oui | oui |
| `s51/silero-vad` | voix | `audio.vad` | 11.0 Mo | oui | oui |
| `s52/gemma-4-12b-heretic` | langage | `texte.generer` | 7381.4 Mo | oui | oui |
| `s52/qwen3.5-4b-abliterated` | langage | `texte.generer` | 2707.5 Mo | oui | oui |
| `s52/qwen3.5-9b-abliterated` | langage | `texte.generer` | 5627.0 Mo | oui | oui |
| `s52/qwen3.8-9b-heretic` | langage | `texte.generer` | 5780.1 Mo | oui | oui |

## 2. Organes declares non executes (24)

| Organe | Domaine | Format | Raison |
|---|---|---|---|
| `s50/chronos-2` | temps | safetensors | classe Chronos2 absente de transformers 5.27.1 ; AutoModel a charge T5Model, sans tete de prevision |
| `s50/da3-base` | vision-3d | safetensors | architecture Depth Anything 3 personnalisee (config sans model_type) non prise en charge |
| `s50/da3-small` | vision-3d | safetensors | architecture Depth Anything 3 personnalisee (config sans model_type) non prise en charge |
| `s50/kokoro-82m` | voix | pt, pth | format PyTorch .pth/.pt sans module kokoro local |
| `s50/minicpm-v-4` | vlm | safetensors | architecture VLM MiniCPMV personnalisee non prise en charge (8,12 Go) |
| `s50/paddleocr-vl` | vision | paddle, safetensors | format Paddle (.pdiparams/.pdmodel) et architecture PaddleOCRVL sans executeur local |
| `s50/qwen3-asr-0.6b` | voix | safetensors | poids qwen3_asr incompatibles avec l'implementation transformers 5.27.1 (cles thinker.* non chargees, poids manquants) |
| `s50/qwen3-tts-0.6b` | voix | safetensors | classe Qwen3TTS absente de transformers 5.27.1 |
| `s50/qwen3-vl-8b` | vlm | gguf | GGUF multimodal : llama_cpp 0.3.37 local ne charge pas le projecteur mmproj |
| `s50/smolvla` | embodied | safetensors | politique LeRobot SmolVLA sans runtime local installe |
| `s51/act-aloha` | embodied | safetensors | politique LeRobot ACT sans runtime local installe |
| `s51/audiogen-medium` | audio | bin | format .bin AudioGen sans bibliotheque audiocraft installee |
| `s51/audioldm2-large` | audio | safetensors | pipeline AudioLDM2 personnalise sans diffusers installe |
| `s51/depth-pro` | vision-3d | safetensors | processeur DepthPro exige torchvision (absent, aucune installation autorisee) |
| `s51/diffusion-policy` | embodied | safetensors | politique de diffusion personnalisee (CNN+DDPM) sans runtime local |
| `s51/f5-tts` | voix | pt, safetensors | architecture F5-TTS personnalisee sans code local executable |
| `s51/faster-whisper-large-v3` | voix | bin | format CTranslate2 .bin sans module ctranslate2 installe |
| `s51/minicpm-v-2.6` | vlm | gguf | GGUF multimodal : llama_cpp local ne charge pas le projecteur mmproj |
| `s51/musicgen-large` | audio | bin | format .bin MusicGen sans bibliotheque audiocraft installee |
| `s51/pelican-vl-7b` | vlm | gguf | GGUF multimodal : llama_cpp local ne charge pas le projecteur mmproj |
| `s51/qwen2.5-vl-7b` | vlm | gguf | GGUF multimodal : llama_cpp local ne charge pas le projecteur mmproj |
| `s51/video-depth-anything-small` | vision-3d | pth | format .pth personnalise sans code local executable |
| `s51/xtts-v2` | voix | pth | format Coqui XTTS .pth sans module TTS local |
| `s52/qwen2.5-7b-abliterated` | langage | gguf | quantification GGUF Q4_0_4_4 (type 31) supprimee de llama.cpp 0.3.37 (TYPE_Q4_0_4_4 REMOVED) : chargement impossible ; conversion de poids non faite |

## 3. Enseignants (26)

Declaration seulement. Aucun poids enseignant n'est appele pendant S54.

| Enseignant | Domaine | Famille | Poids |
|---|---|---|---|
| `s50/fun-cosyvoice3` | voix | TTS (texte -> audio) | 9.74 Go |
| `s50/gpt-oss-20b` | langage | transformeur causal MoE | 11.62 Go |
| `s50/gr00t-n1.6-3b` | embodied | VLA (VLM + DiT d'actions) | 6.57 Go |
| `s50/hermes-4-14b` | langage | transformeur causal dense | 9.00 Go |
| `s50/mast3r` | vision-3d | profondeur / reconstruction 3D | 2.75 Go |
| `s50/qwen3-30b-a3b` | langage | transformeur causal MoE | 17.69 Go |
| `s50/qwen3-asr-1.7b` | voix | STT (audio -> texte) | 4.70 Go |
| `s50/qwen3-tts-1.7b` | voix | TTS (texte -> audio) | 4.54 Go |
| `s50/unidepth-vitb14` | vision-3d | profondeur / reconstruction 3D | 0.46 Go |
| `s50/unidepth-vits14` | vision-3d | profondeur / reconstruction 3D | 0.14 Go |
| `s50/vggt-1b` | vision-3d | profondeur / reconstruction 3D | 5.03 Go |
| `s50/vjepa2-vitl` | vlm | encodeur video auto-supervise (ViT) | 1.30 Go |
| `s51/deepseek-v4-flash-abliterated` | langage | transformeur causal MoE | 86.72 Go |
| `s51/gemma-3-27b` | vlm | transformeur causal multimodal (VLM) | 17.40 Go |
| `s51/gemma-4-31b` | langage | transformeur causal dense | 18.32 Go |
| `s51/llama-3.2-11b-vision-abliterated` | vlm | transformeur causal multimodal (VLM) | 13.88 Go |
| `s51/mistral-small-24b-abliterated` | langage | transformeur causal dense | 14.33 Go |
| `s51/qwen-image-2.1` | image | diffusion image | 33.12 Go |
| `s51/qwen3-14b-abliterated` | langage | transformeur causal dense | 9.00 Go |
| `s51/qwen3.8-27b-abliterated` | langage | transformeur causal dense | 16.55 Go |
| `s51/smolvlm2-2.2b` | vlm | transformeur causal multimodal (VLM) | 8.99 Go |
| `s52/gemma-4-26b-heretic` | langage | transformeur causal MoE | 16.80 Go |
| `s52/gemma-4-31b-heretic` | langage | transformeur causal dense | 18.69 Go |
| `s52/lfm2.5-24b-uncensored` | langage | transformeur causal MoE | 15.36 Go |
| `s52/qwen2.5-vl-7b-abliterated` | vlm | transformeur causal multimodal (VLM) | 16.58 Go |
| `s52/qwen4-35b-a3b-abliterated` | langage | transformeur causal MoE | 35.18 Go |

## 4. Reserves (20)

Declaration seulement. Aucun poids reserve n'est appele pendant S54.

| Reserve | Domaine | Famille | Poids |
|---|---|---|---|
| `s50/ace-step` | audio | diffusion audio | 8.26 Go |
| `s50/clap-large` | audio | encodeur audio-texte (contraste) | 0.78 Go |
| `s50/dolphin3-llama-8b` | langage | transformeur causal dense | 4.92 Go |
| `s50/dots-ocr` | vlm | VLM OCR (documents) | 6.08 Go |
| `s50/metric3d-large` | vision-3d | profondeur / reconstruction 3D | 1.65 Go |
| `s50/octo-base` | embodied | VLA (transformeur + tete de diffusion) | 0.81 Go |
| `s50/octo-small` | embodied | VLA (transformeur + tete de diffusion) | 0.55 Go |
| `s50/openvla-7b` | embodied | VLA (LLM + tete d'actions) | 15.08 Go |
| `s50/smollm3-3b` | langage | transformeur causal dense | 1.92 Go |
| `s50/whisper-large-v3-turbo` | voix | STT (audio -> texte) | 1.62 Go |
| `s51/chroma` | image | diffusion image | 5.43 Go |
| `s51/flux-text-encoders` | image | composant diffusion image (encodeurs) | 5.14 Go |
| `s51/flux-vae` | image | composant diffusion image (VAE) | 0.17 Go |
| `s51/flux1-dev` | image | diffusion image | 17.25 Go |
| `s51/juggernaut-xl-v9` | image | diffusion image | 7.11 Go |
| `s51/ltx-video` | video | diffusion video | 25.19 Go |
| `s51/pony-v6-xl` | image | diffusion image | 7.27 Go |
| `s51/sdxl-base` | image | diffusion image | 6.94 Go |
| `s51/wan2.2-ti2v-5b` | video | diffusion video | 34.18 Go |
| `s51/z-image-turbo` | image | diffusion image | 12.17 Go |

## 5. Manifestes et loi 9

Manifestes valides (structure, presence et taille des fichiers) : **96/96**.
Les SHA256 des fichiers ont ete verifies aux lots S50 (403), S51 (234) et S52 (37) : 0 faux. S54 ne les recalcule pas.
Chaque entree porte une etiquette loi 9 `organe-<slug>-<revision8>`, code 20, origine externe declaree.
