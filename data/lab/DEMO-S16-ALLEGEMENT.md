# DEMO S16 — ALLÉGEMENT

## Le relevé de la chaîne

```
PROFESSEUR (ne tient pas en mémoire sur ce PC)
  qwen2.5:7b q4 ................. 4,7 Go  -> REFUSÉ
      ggml_backend_cpu_buffer_type_alloc_buffer: failed to allocate
      CPU_REPACK buffer of size 3121348608 (2,9 Go contigus)
  qwen2.5:3b q4 ................. 1,9 Go  -> charge en 8,1 s
      « le plus gros professeur chargeable ici »

CUEILLETTE (177 fenêtres x 7 pas = 1 239 requêtes, 231 s)
  -> data/lab/s16/reponses.json .... 509 Ko
     masse couverte 62,91 %  (0,5B de S11 : 28,76 %)
     entropie       0,5022   (0,5B : 3,0975)
     règles dures   0 / 1 239 pas

TRANSMISSION (injection + vie, 64 nœuds, 600 pas, 3 semences)
  -> data/lab/s16/traduit_3b_seed1.pt ... 598 001 octets
  -> data/lab/s16/traduit_3b_seed2.pt ... 598 001 octets
  -> data/lab/s16/traduit_3b_seed3.pt ... 598 001 octets

USAGE
  chargement ....... 13 ms      (professeur : 8 100 ms, soit 623x plus lent)
  réponse .......... 47 à 72 ms
  top-1 ............ 17,9 % ± 3,0   (professeur oracle S15 : 51,2 % ± 2,5)
  compression ...... 1,9 Go -> 0,598 Mo, soit 3 177x
```

## La ligne

> **1 Go de professeur → 0,31 Mo de cerveau vivant qui garde 17,9 % du
> comportement.** (51,2 % quand le professeur est le corpus lui-même.)

## Un échange réel, dans le terminal

```
$ python scripts/mycelia_cli.py --chat --honnete
traduit : traduit_3b_seed3.pt (0.6 Mo, charge en 14 ms)
Numenia — traduit_3b_seed3.pt | tapez 'quit' pour sortir | H affichee = certitude du premier pas
vous> bonjour ?
lui > bonjour ça bonjour bonjour bonjour bonjour   [H 3.13, 61.13 ms]
vous> qui est là. ?
lui > je je je je je suis   [H 0.61, 182.99 ms]
vous> où est le chat ?
lui > je suis bien.   [H 3.20, 40.74 ms]
vous> quelle heure est-il ?
lui > je ne sais pas.   [H 5.24, 110.82 ms]
vous> quit
```

## L'honnêteté, chiffrée

```
ETAGE MOTS : dedans reconnu 41/41 | dehors détecté 17/18   (0 faux positif)
ETAGE H>3,5 : 18/18 sur la semence 1 ... et 2/18 sur la semence 2
              sur le cerveau confiant de S15 : 0/18  (H dedans 1,74 = H dehors 1,76)
```

La porte qui tient est la **couverture lexicale**. L'entropie mesure la
confiance, pas le savoir.

## Le bench, en une commande

```
$ python scripts/mycelia_cli.py --bench
traduit : traduit_3b_seed3.pt (0.6 Mo, charge en 13 ms)
  41 paires | top-1 22.0 % | H moyen 2.79
    enchaine      10.0 % (2/20)
    logique       26.7 % (4/15)
    salutation    50.0 % (3/6)
```

## Le microscope, sur un cerveau qui sait (S15)

```
$ python scripts/mycelia_cli.py --traduit data/lab/s15/arret_aucun_seed2.pt --bench
  41 paires | top-1 51.2 % | H moyen 1.66
```
