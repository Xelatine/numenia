#!/usr/bin/env python3
"""mycelia_cli.py — l'outil en ligne de commande de Numenia (S16).

Le savoir d'une IA lourde vit dans un fichier .pt de quelques centaines de Ko :
ce CLI l'ouvre, lui parle, et dit pourquoi il repond ce qu'il repond.

    python scripts/mycelia_cli.py --chat
    python scripts/mycelia_cli.py --question "il y a deux pomme. une part. combien ?"
    python scripts/mycelia_cli.py --bench
    python scripts/mycelia_cli.py --microscope "bonjour"
    python scripts/mycelia_cli.py --honnete --question "quelle heure est-il ?"
    python scripts/mycelia_cli.py --traduit data/lab/s15/chat_s15_seed2.pt --chat

Aucune dependance nouvelle : le cerveau, le vocabulaire et le protocole sont
ceux deja versionnes (mycelia/ et scripts/lab/).
"""
from __future__ import annotations
import argparse, json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "lab"))

import torch
from lab_common import LAB
from repaired_mycelia import load_brain

DEFAUT = LAB / "s16" / "traduit_3b_seed3.pt"   # le meilleur du match T2 (21,9 %)
VOCAB = LAB / "s15" / "vocab_v316.json"
PAIRES = LAB / "s15" / "paires_v316.json"
SEUIL_H = 3.5          # au-dela, le cerveau ne sait pas (mode honnete)
NE_SAIS_PAS = "je ne sais pas."


def vocabulaire(path=VOCAB):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def charger(chemin: Path, mots):
    if not Path(chemin).exists():
        raise SystemExit("fichier introuvable : %s" % chemin)
    cerveau = load_brain(chemin)
    return cerveau


def encoder(texte: str, mots):
    stoi = {w: i for i, w in enumerate(mots)}
    ids = []
    for mot in texte.split():
        ids.append(stoi.get(mot, stoi.get("<unk>", 1)))
    if not ids or not str(texte).rstrip().endswith("?"):
        ids.append(stoi.get("?", 2))
    return ids


def inconnus(texte: str, mots) -> list[str]:
    """Les mots de la question que le cerveau n'a jamais vus (hors vocabulaire)."""
    connu = set(mots)
    return [w for w in str(texte).split() if w not in connu]


def decoder(ids, mots):
    return " ".join(mots[int(i)] for i in ids)


@torch.no_grad()
def predire(cerveau, ids, mots, fenetre=8, max_new=6):
    """Un tour : top-3, entropie du premier pas, tokens produits, temps."""
    ids = list(ids)[-int(fenetre):]
    t0 = time.perf_counter()
    _l, etat, _t = cerveau(torch.tensor([ids], dtype=torch.long), grow=False, return_state=True)
    logits = cerveau.predict(etat)[0].float().cpu()
    p0 = torch.softmax(logits, dim=-1)
    H = float(-(p0 * p0.clamp_min(1e-12).log()).sum())
    top = torch.topk(p0, 3)
    sortie = []
    for _ in range(int(max_new)):
        suivant = int(torch.argmax(logits))
        if not 0 <= suivant < len(mots):
            break
        sortie.append(suivant)
        if str(mots[suivant]).endswith(("?", ".")):
            break
        _l, etat, _t = cerveau(torch.tensor([[suivant]], dtype=torch.long), state=etat,
                               grow=False, return_state=True)
        logits = cerveau.predict(etat)[0].float().cpu()
        if len(ids) + len(sortie) > fenetre:
            ids = (ids + sortie)[-int(fenetre):]
            _l, etat, _t = cerveau(torch.tensor([ids], dtype=torch.long), grow=False, return_state=True)
            logits = cerveau.predict(etat)[0].float().cpu()
    ms = (time.perf_counter() - t0) * 1000.0
    return {
        "reponse": decoder(sortie, mots),
        "ids": sortie,
        "H": round(H, 3),
        "top3": [(str(mots[int(i)]), round(float(v), 3)) for v, i in zip(top.values, top.indices)],
        "ms": round(ms, 2),
    }


def seuil(args):
    return float(args.seuil)


def question(cerveau, mots, texte, args):
    r = predire(cerveau, encoder(texte, mots), mots)
    honnete = bool(args.honnete)
    inconnu = inconnus(texte, mots) if honnete else []
    dit = r["H"] > seuil(args) if honnete else False
    if inconnu:
        # Premier etage : le cerveau ne connait pas ces mots, il le dit avant
        # de calculer quoi que ce soit. Mesure S16 : 18/18 hors corpus, 0/41
        # faux positif ; l'entropie seule, elle, ne separe rien.
        print("  question : %s" % texte)
        print("  reponse  : %s   [mots inconnus : %s]" % (NE_SAIS_PAS, " ".join(inconnu[:4])))
        return r, True
    if dit:
        print("  question : %s" % texte)
        print("  reponse  : %s   [H %.2f > %.2f, mode honnete]" % (NE_SAIS_PAS, r["H"], seuil(args)))
    else:
        print("  question : %s" % texte)
        print("  reponse  : %s   [H %.2f, %s ms]" % (r["reponse"], r["H"], r["ms"]))
        print("  top-3    : %s" % ", ".join("%s %.2f" % t for t in r["top3"]))
    return r, dit


def bench(cerveau, mots, args):
    paires = json.loads(PAIRES.read_text(encoding="utf-8"))
    if isinstance(paires, dict):
        paires = paires["paires"]
    ok = n = 0
    par_type = {}
    hs = []
    lignes = []
    for p in paires:
        attendu = int(p["ids_reponse"][0])
        r = predire(cerveau, [int(i) for i in p["ids_contexte"]], mots, max_new=1)
        bon = bool(r["ids"] and r["ids"][0] == attendu)
        ok += int(bon); n += 1
        hs.append(r["H"])
        t = p.get("type", "?")
        par_type.setdefault(t, [0, 0])
        par_type[t][0] += int(bon); par_type[t][1] += 1
        lignes.append((p["question_texte"], p["reponse_texte"], r["reponse"], bon, r["H"]))
    print("  %d paires | top-1 %.1f %% | H moyen %.2f" % (n, 100 * ok / max(1, n), sum(hs) / max(1, len(hs))))
    for t, (b, tot) in sorted(par_type.items()):
        print("    %-12s %5.1f %% (%d/%d)" % (t, 100 * b / max(1, tot), b, tot))
    if args.verbeux:
        for q, att, rep, bon, h in lignes:
            print("    %-40s attendu %-24s obtenu %-24s %s (H %.2f)"
                  % (q, att, rep, "OK" if bon else "--", h))
    return {"top1": ok / max(1, n), "H": sum(hs) / max(1, len(hs)), "par_type": par_type}


def microscope(cerveau, mots, texte, args):
    from microscope import classer
    ids = encoder(texte, mots)
    r = predire(cerveau, ids, mots)
    paires = json.loads(PAIRES.read_text(encoding="utf-8"))
    if isinstance(paires, dict):
        paires = paires["paires"]
    connu = next((p for p in paires if [int(i) for i in p["ids_contexte"]] == ids), None)
    print("  question   : %s" % texte)
    print("  reponse    : %s   [H %.2f]" % (r["reponse"], r["H"]))
    print("  top-3      : %s" % ", ".join("%s %.2f" % t for t in r["top3"]))
    if connu:
        attendu = int(connu["ids_reponse"][0])
        predit = int(r["ids"][0]) if r["ids"] else attendu
        print("  attendu    : %s" % connu["reponse_texte"])
        if predit == attendu:
            print("  diagnostic : tete juste (premier mot bon), la suite diverge")
        else:
            c = classer(cerveau, ids, attendu, predit)
            print("  diagnostic : %s (gap %.3f, appui du bon %.4f, appui du faux %.4f)"
                  % (c["etiquette"], c["gap"], c["appui_du_bon"], c["appui_du_faux"]))
    else:
        print("  diagnostic : question hors corpus (aucune regle attendue)")


def chat(cerveau, mots, args):
    print("Numenia — %s | tapez 'quit' pour sortir | H affichee = certitude du premier pas"
          % Path(args.traduit).name)
    histoire = []
    while True:
        try:
            texte = input("vous> ").strip()
        except EOFError:
            break
        if not texte or texte.lower() in ("quit", "exit", "q"):
            break
        r = predire(cerveau, encoder(texte, mots), mots, max_new=int(args.max_new))
        inconnu = inconnus(texte, mots) if args.honnete else []
        dit = bool(args.honnete) and (bool(inconnu) or r["H"] > seuil(args))
        reponse = NE_SAIS_PAS if dit else r["reponse"]
        print("lui > %s   [H %.2f, %s ms]" % (reponse, r["H"], r["ms"]))
        histoire.append((texte, reponse))


def main():
    ap = argparse.ArgumentParser(description="Numenia en ligne de commande")
    ap.add_argument("--traduit", default=str(DEFAUT), help="n'importe quel .pt du dossier")
    ap.add_argument("--chat", action="store_true", help="conversation dans le terminal")
    ap.add_argument("--question", default="", help="une question, une reponse, un temps")
    ap.add_argument("--bench", action="store_true", help="les 41 paires du corpus")
    ap.add_argument("--microscope", default="", help="le POURQUOI d'une reponse (S14)")
    ap.add_argument("--honnete", action="store_true", help="dire 'je ne sais pas' quand H depasse le seuil")
    ap.add_argument("--seuil", type=float, default=SEUIL_H, help="seuil d'entropie du mode honnete")
    ap.add_argument("--max-new", type=int, default=6)
    ap.add_argument("--verbeux", action="store_true")
    args = ap.parse_args()

    mots = vocabulaire()
    t0 = time.perf_counter()
    cerveau = charger(Path(args.traduit), mots)
    charge_ms = (time.perf_counter() - t0) * 1000.0
    taille_mo = Path(args.traduit).stat().st_size / 1e6
    print("traduit : %s (%.1f Mo, charge en %.0f ms)" % (
Path(args.traduit).name, taille_mo, charge_ms))

    fait = False
    if args.question:
        question(cerveau, mots, args.question, args); fait = True
    if args.microscope:
        microscope(cerveau, mots, args.microscope, args); fait = True
    if args.bench:
        bench(cerveau, mots, args); fait = True
    if args.chat:
        chat(cerveau, mots, args); fait = True
    if not fait:
        ap.print_help()


if __name__ == "__main__":
    main()
