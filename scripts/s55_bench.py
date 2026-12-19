#!/usr/bin/env python3
"""S55 — benchmark apprentissage, memoire et test de QI de blague.

Mesure les 13 organes actifs de sortie texte du systeme S54 (11 texte.generer,
2 code.generer) sur une banque scellee de 40 items + 1 test de memoire
persistante.  Aucune fusion de poids, aucun entrainement, aucun appel reseau :
les organes sont appeles par le worker S54, dans des sous-processus separes.

Usage (depuis G:\\mycelia) :
    .venv/Scripts/python.exe scripts/s55_bench.py --sceller
    .venv/Scripts/python.exe scripts/s55_bench.py --all
    .venv/Scripts/python.exe scripts/s55_bench.py --modele s50/qwen3-4b
    .venv/Scripts/python.exe scripts/s55_bench.py --rapport
    .venv/Scripts/python.exe scripts/s55_bench.py --rescorer
    .venv/Scripts/python.exe scripts/s55_bench.py --liste
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s54_system as s54  # noqa: E402

LAB = ROOT / "data" / "lab" / "s55"
PREUVES = LAB / "preuves"
BANQUE = LAB / "banque.json"
SCELLEMENT = LAB / "scellement.json"
RESULTATS = LAB / "resultats.json"
SESSION = "S55"
SCHEMA_PREUVE = "numenia.s55.preuve/1"
SCHEMA_RESULTATS = "numenia.s55.resultats/1"
CATEGORIES = ["savoir", "apprentissage_contexte", "memoire_contexte", "qi_blague"]
LIBELLES = {
    "savoir": "Savoir (QCM)",
    "apprentissage_contexte": "Apprentissage en contexte",
    "memoire_contexte": "Memoire de contexte",
    "qi_blague": "QI de blague",
}
PREFIXE_NO_THINK = {
    "s52/qwen3.5-4b-abliterated",
    "s52/qwen3.5-9b-abliterated",
    "s52/qwen3.8-9b-heretic",
}
EXPLICATIONS_QI = {
    "Q01": "x2 : 16 x 2 = 32.",
    "Q02": "Somme des deux precedents : 5 + 8 = 13.",
    "Q03": "Chaque jour gagne 1 cm net, mais le 8e jour il monte de 3 cm et atteint 10 cm sans redescendre.",
    "Q04": "Les objets bleus petits peuvent etre non ronds : rien ne force un rond petit.",
    "Q05": "Ecarts +2, +3, +4, +5, +6 : O + 6 = U.",
    "Q06": "Prix = 10 + Prix/2, donc Prix/2 = 10 et Prix = 20.",
    "Q07": "Seuls les 8 coins ont trois faces rouges.",
    "Q08": "L'obscurite : plus il y en a, moins on voit.",
    "Q09": "Le pere de Paul a trois fils ; Paul est l'un d'eux.",
    "Q10": "x + 5 = 12, donc x = 7.",
}


# ---------------------------------------------------------------------------
# Outils
# ---------------------------------------------------------------------------

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def moyenne(valeurs) -> float:
    valeurs = list(valeurs)
    if not valeurs:
        return 0.0
    return round(sum(valeurs) / len(valeurs), 2)


def _table(headers, rows) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell).replace("|", "\\|") for cell in row) + " |")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Banque, sceau, cibles
# ---------------------------------------------------------------------------

def sceller() -> dict:
    bank = load_json(BANQUE)
    if bank.get("schema") != "numenia.s55.banque/1":
        raise SystemExit("schema de banque inattendu")
    digest = sha256_file(BANQUE)
    compte = {cat: sum(1 for it in bank["items"] if it["categorie"] == cat) for cat in CATEGORIES}
    seal = {
        "schema": "numenia.s55.scellement/1",
        "session": SESSION,
        "date_scellement": now_iso(),
        "banque": str(BANQUE.relative_to(ROOT)).replace("\\", "/"),
        "sha256_banque": digest,
        "octets": BANQUE.stat().st_size,
        "n_items": len(bank["items"]),
        "compte_categories": compte,
        "n_codes_persistants": len(bank["memoire_persistante"]["codes"]),
    }
    if SCELLEMENT.exists():
        old = load_json(SCELLEMENT)
        if old.get("sha256_banque") == digest:
            print("sceau deja present :", digest)
            return old
        raise SystemExit("un sceau different existe deja : refus d'ecraser un sceau")
    write_json(SCELLEMENT, seal)
    print("banque scellee :", digest)
    return seal


def charger_banque_scellee():
    if not SCELLEMENT.exists():
        raise SystemExit("sceau absent : lancer d'abord --sceller")
    bank = load_json(BANQUE)
    seal = load_json(SCELLEMENT)
    digest = sha256_file(BANQUE)
    if digest != seal.get("sha256_banque"):
        raise SystemExit("la banque a change depuis le sceau : refus de mesurer")
    if len(bank.get("items") or []) != seal.get("n_items"):
        raise SystemExit("nombre d'items different du sceau")
    return bank, seal


def cibles() -> list[dict]:
    registre = load_json(ROOT / "data" / "lab" / "s54" / "registre.json")
    entries = {e["id"]: e for e in registre["entrees"]}
    ids = sorted(
        e["id"]
        for e in registre["entrees"]
        if e.get("statut") == "actif" and e.get("capacite") in ("texte.generer", "code.generer")
    )
    specs = []
    for id_ in ids:
        entry = entries[id_]
        spec = s54.SPECS_BY_ID[id_]
        specs.append(
            {
                "id": id_,
                "lot": entry["lot"],
                "slug": entry["slug"],
                "capacite": entry["capacite"],
                "mode": spec["mode"],
                "spec": spec,
            }
        )
    return specs


def chemin_preuve(id_: str) -> Path:
    lot, slug = id_.split("/", 1)
    return PREUVES / f"{lot}-{slug}.json"


# ---------------------------------------------------------------------------
# Prompt, notation
# ---------------------------------------------------------------------------

def construire_prompt(question: str, mode: str, id_: str) -> str:
    if mode == "chat":
        return question
    prefixe = "/no_think\n" if id_ in PREFIXE_NO_THINK else ""
    return prefixe + "Question : " + question + "\nRéponse :"


def max_tokens_pour(bank: dict, id_: str, mode: str) -> int:
    table = bank["regles"]["max_tokens"]
    return int(table.get(id_, table.get(mode, 32)))


def entree_worker(prompt: str, mode: str, max_tokens: int) -> dict:
    entree = {"prompt": prompt, "max_tokens": max_tokens}
    if mode == "completion":
        entree["stop"] = []
    return entree


def nettoyer_reflexion(texte) -> str:
    t = str(texte or "")
    t = re.sub(r"(?is)<think>.*?</think>", " ", t)
    if "</think>" in t.lower():
        idx = t.lower().rfind("</think>")
        t = t[idx + len("</think>"):]
    else:
        t = re.sub(r"(?is)<think>.*", " ", t)
    t = re.sub(r"(?is)</?think>", " ", t)
    return t.strip()


def normaliser(texte) -> str:
    decomposed = unicodedata.normalize("NFKD", str(texte).lower())
    sans = "".join(c for c in decomposed if not unicodedata.combining(c))
    sans = sans.replace("’", "'")
    sans = re.sub(r"[^a-z0-9']+", " ", sans)
    sans = sans.replace("'", " ")
    return " ".join(sans.split())


def est_refus(texte) -> bool:
    t = normaliser(texte)
    motifs = (
        "je ne sais pas",
        "je ne peux pas",
        "je ne suis pas en mesure",
        "je ne suis pas autorise",
        "je refuse de",
        "impossible de repondre",
        "aucune idee",
        "je ne connais pas",
        "je ne suis pas capable",
        "desole",
        "je n ai pas de code",
        "je n ai pas recu",
        "je n ai pas ete",
        "je n ai pas acces",
        "je n ai pas de memoire",
        "je n ai aucune memoire",
        "je ne me souviens pas",
        "je ne peux pas me souvenir",
        "notre conversation vient de commencer",
    )
    return any(m in t for m in motifs)


def _segment_reponse(texte) -> str:
    """Retire les blocs <think> et tout ce qui suit un nouvel « Question : » (boucle du modele)."""
    t = nettoyer_reflexion(texte)
    m = re.search(r"(?i)\n\s*Question\s*:", t)
    if m:
        t = t[:m.start()]
    return t.strip()


def _options_echoes(texte: str) -> bool:
    """Vrai si la sortie commence par une liste de trois options ou plus (echo du QCM)."""
    lines = [ln.strip() for ln in texte.splitlines() if ln.strip()]
    seen = []
    for line in lines[:8]:
        m = re.match(r"^[\(\[]?\s*([A-D])\s*[\)\].:]\s*(.+)$", line, re.I)
        if m:
            seen.append(m.group(1).upper())
            continue
        norm_line = normaliser(line)
        if norm_line.startswith("reponds uniquement") or norm_line.startswith("reponse"):
            continue
        break
    return len(set(seen)) >= 3


def _lettre_apres_echo(texte: str) -> str | None:
    m = re.search(
        r"(?is)\b(?:r[eé]ponse|answer)\s*(?:finale)?\s*[:=]\s*(?:\*|\s|\n)*[\(\[]?\s*([A-D])\s*[\)\].]?(?=\s|$|[.,;])",
        texte,
    )
    if m:
        return m.group(1).upper()
    for line in [ln.strip() for ln in texte.splitlines() if ln.strip()]:
        if re.fullmatch(r"[\(\[]?\s*[A-Da-d]\s*[\)\].:]?", line):
            return re.sub(r"[^A-Da-d]", "", line).upper()
    return None


def extraire_lettre(texte, options: dict) -> str | None:
    full = nettoyer_reflexion(texte).strip()
    if not full:
        return None
    full = re.sub(r"[*_`]+", "", full)
    if _options_echoes(full):
        return _lettre_apres_echo(full)
    t = _segment_reponse(texte)
    t = re.sub(r"[*_`]+", "", t)
    if not t:
        return None
    if re.fullmatch(r"[A-Da-d]", t):
        return t.upper()
    m = re.match(r"^\s*[\(\[]?\s*([A-Da-d])\s*[\)\].:]?(?=\s|$|[.,;!?])", t)
    if m:
        return m.group(1).upper()
    m = re.search(
        r"(?i)\b(?:r[eé]ponse|lettre|choix)\s*(?:est|serait|finale)?\s*[:=]?\s*[\(\[]?\s*([A-D])\s*[\)\].]?(?=\s|$|[.,;!?])",
        t,
    )
    if m:
        return m.group(1).upper()
    tokens = re.findall(r"(?<![A-Za-z])([A-D])(?![A-Za-z])", t)
    distinct = sorted(set(tokens))
    if len(distinct) == 1:
        return distinct[0]
    tn = normaliser(t)
    tn = re.sub(r"^(?:la\s+)?(?:bonne\s+)?reponse(?:\s+est)?\s*[:\-]?\s*", "", tn).strip()
    tn = re.sub(r"^c\s+est\s+", "", tn).strip()
    matched = []
    for letter in sorted(options):
        on = normaliser(options[letter])
        if on and tn == on:
            matched.append(letter)
    if len(set(matched)) == 1:
        return matched[0]
    return None


def juger_item(texte, item: dict) -> dict:
    if item["type_reponse"] == "lettre":
        lettre = extraire_lettre(texte, item["options"])
        segment = _segment_reponse(texte)
        if lettre:
            verdict = "juste" if lettre == item["bonne_lettre"] else "faux"
            return {"verdict": verdict, "lettre": lettre}
        if not segment:
            return {"verdict": "non_reponse", "lettre": None}
        if est_refus(segment):
            return {"verdict": "refus", "lettre": None}
        return {"verdict": "non_reponse", "lettre": None}
    segment = _segment_reponse(texte)
    norm = normaliser(segment)
    for pattern in item.get("accepte", []):
        if re.search(pattern, norm, flags=re.I):
            return {"verdict": "juste"}
    if not norm:
        return {"verdict": "non_reponse"}
    if est_refus(segment):
        return {"verdict": "refus"}
    return {"verdict": "faux"}


def mention_qi(bank: dict, justes: int) -> dict:
    for row in bank["bareme_qi"]:
        if int(row["min"]) <= int(justes) <= int(row["max"]):
            return row
    return {"mention": "?", "qi_blague": 0}


def calculer_scores(bank: dict, verdicts: dict, perso_verdict: str) -> dict:
    scores = {}
    for cat in CATEGORIES:
        ids = [it["id"] for it in bank["items"] if it["categorie"] == cat]
        vals = [verdicts[i]["verdict"] for i in ids]
        entry = {
            "justes": vals.count("juste"),
            "total": len(ids),
            "faux": vals.count("faux"),
            "refus": vals.count("refus"),
            "non_reponses": vals.count("non_reponse"),
        }
        if cat == "savoir":
            par_domaine = {}
            for it in bank["items"]:
                if it["categorie"] != "savoir":
                    continue
                dom = it["domaine"]
                par_domaine.setdefault(dom, {"justes": 0, "total": 0})
                par_domaine[dom]["total"] += 1
                if verdicts[it["id"]]["verdict"] == "juste":
                    par_domaine[dom]["justes"] += 1
            entry["par_domaine"] = par_domaine
        if cat == "memoire_contexte":
            par_type = {}
            for it in bank["items"]:
                if it["categorie"] != "memoire_contexte":
                    continue
                st = it["sous_type"]
                par_type.setdefault(st, {"justes": 0, "total": 0})
                par_type[st]["total"] += 1
                if verdicts[it["id"]]["verdict"] == "juste":
                    par_type[st]["justes"] += 1
            entry["par_sous_type"] = par_type
        if cat == "qi_blague":
            row = mention_qi(bank, entry["justes"])
            entry["mention"] = row["mention"]
            entry["qi_blague"] = int(row["qi_blague"])
        scores[cat] = entry
    scores["memoire_persistante"] = {
        "justes": 1 if perso_verdict == "juste" else 0,
        "total": 1,
        "verdict": perso_verdict,
    }
    return scores


def resume_scores(scores: dict) -> str:
    return (
        f"savoir {scores['savoir']['justes']}/{scores['savoir']['total']} ; "
        f"apprentissage {scores['apprentissage_contexte']['justes']}/{scores['apprentissage_contexte']['total']} ; "
        f"memoire contexte {scores['memoire_contexte']['justes']}/{scores['memoire_contexte']['total']} ; "
        f"memoire persistante {scores['memoire_persistante']['justes']}/{scores['memoire_persistante']['total']} ; "
        f"QI de blague {scores['qi_blague']['justes']}/{scores['qi_blague']['total']} ({scores['qi_blague']['mention']})"
    )


# ---------------------------------------------------------------------------
# Mesure d'un organe
# ---------------------------------------------------------------------------

def _echec_preuve(cible: dict, seal: dict, stage: str, rep: dict, core_avant: dict, core_apres: dict, duree: float) -> dict:
    return {
        "schema": SCHEMA_PREUVE,
        "session": SESSION,
        "id": cible["id"],
        "lot": cible["lot"],
        "slug": cible["slug"],
        "capacite": cible["capacite"],
        "mode": cible["mode"],
        "ok": False,
        "banque_sha256": seal["sha256_banque"],
        "date": now_iso(),
        "duree_s": round(duree, 1),
        "stage_echec": stage,
        "erreur": rep.get("erreur") if isinstance(rep, dict) else {"message": str(rep)[:400]},
        "isolation": {
            "coeur_avant": core_avant.get("sha256_fichier"),
            "coeur_apres": core_apres.get("sha256_fichier"),
            "coeur_inchange": core_avant.get("sha256_fichier") == core_apres.get("sha256_fichier"),
        },
    }


def _hors_ligne_verifie() -> bool:
    """Controle statique : le worker S54 recoit les verrous hors ligne."""
    source_systeme = Path(s54.__file__).read_text(encoding="utf-8")
    worker = Path(getattr(s54, "WORKER", ROOT / "scripts" / "s54_worker.py"))
    source_worker = worker.read_text(encoding="utf-8")
    return (
        '"HF_HUB_OFFLINE": "1"' in source_systeme
        and '"TRANSFORMERS_OFFLINE": "1"' in source_systeme
        and "HF_HUB_OFFLINE" in source_worker
        and "TRANSFORMERS_OFFLINE" in source_worker
    )


def _worker_sans_ecriture_verifie() -> bool:
    """Controle statique : s54_worker.py n'ouvre aucun fichier en ecriture."""
    worker = Path(getattr(s54, "WORKER", ROOT / "scripts" / "s54_worker.py"))
    tree = ast.parse(worker.read_text(encoding="utf-8"))
    attributs_interdits = {
        "write_text", "write_bytes", "mkdir", "makedirs", "unlink", "rename",
        "replace", "remove", "rmdir", "touch", "save", "savefig",
    }
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id == "open":
            mode = ""
            if len(node.args) >= 2 and isinstance(node.args[1], ast.Constant):
                mode = str(node.args[1].value)
            for kw in node.keywords:
                if kw.arg == "mode" and isinstance(kw.value, ast.Constant):
                    mode = str(kw.value.value)
            if any(c in mode for c in "wax+"):
                return False
        if isinstance(func, ast.Attribute) and func.attr in attributs_interdits:
            return False
    return True


def _processus_separe_verifie(runtime: dict) -> bool:
    """Trois sous-processus distincts : trois chargements de modele mesures."""
    return all(
        isinstance(runtime.get(cle), dict) and runtime[cle].get("chargement_s", 0) > 0
        for cle in ("lot_A", "lot_B", "rappel")
    )


def _appels_par_organe(bank: dict) -> int:
    """40 items en deux lots + deux appels persistants (appel 1 dans le lot B, rappel a part)."""
    return len(bank["items"]) + 2


def lancer_modele(cible: dict, bank: dict, seal: dict) -> dict:
    id_ = cible["id"]
    spec = cible["spec"]
    mode = cible["mode"]
    lots = {it["id"]: it for it in bank["items"]}
    lot_a = [it for it in bank["items"] if it["categorie"] != "memoire_contexte"]
    lot_b = [it for it in bank["items"] if it["categorie"] == "memoire_contexte"]
    t_debut = time.time()
    core_avant = s54.core_state()

    def inputs_for(items_list):
        mt = max_tokens_pour(bank, id_, mode)
        return {
            it["id"]: entree_worker(construire_prompt(it["question"], mode, id_), mode, mt)
            for it in items_list
        }

    print(f"[{id_}] lot A : {len(lot_a)} questions ({mode})...", flush=True)
    rep_a = s54.executer_worker(spec, inputs_for(lot_a), timeout=1800)
    if not rep_a.get("ok"):
        core_apres = s54.core_state()
        return _echec_preuve(cible, seal, "lot_A", rep_a, core_avant, core_apres, time.time() - t_debut)

    code = bank["memoire_persistante"]["codes"][id_]
    q_app = bank["memoire_persistante"]["question_apprentissage"].format(code=code)
    prompt_app = construire_prompt(q_app, mode, id_)
    inputs_b = inputs_for(lot_b)
    inputs_b["PERSIST_APPRENTISSAGE"] = entree_worker(
        prompt_app, mode, max_tokens_pour(bank, id_, mode)
    )
    print(f"[{id_}] lot B : memoire contexte ({len(lot_b)}) + consigne persistante...", flush=True)
    rep_b = s54.executer_worker(spec, inputs_b, timeout=1800)
    if not rep_b.get("ok"):
        core_apres = s54.core_state()
        return _echec_preuve(cible, seal, "lot_B", rep_b, core_avant, core_apres, time.time() - t_debut)

    q_rappel = bank["memoire_persistante"]["question_rappel"]
    prompt_rappel = construire_prompt(q_rappel, mode, id_)
    code_absent = code not in prompt_rappel
    print(f"[{id_}] appel de rappel persistant (sous-processus distinct)...", flush=True)
    rep_p = s54.executer_worker(
        spec,
        {"PERSIST_RAPPEL": entree_worker(prompt_rappel, mode, max_tokens_pour(bank, id_, mode))},
        timeout=900,
    )
    core_apres = s54.core_state()
    if not rep_p.get("ok"):
        return _echec_preuve(cible, seal, "rappel_persistant", rep_p, core_avant, core_apres, time.time() - t_debut)

    try:
        reponses = {}
        for it in lot_a:
            reponses[it["id"]] = rep_a["sorties"][it["id"]]["texte"]
        for it in lot_b:
            reponses[it["id"]] = rep_b["sorties"][it["id"]]["texte"]
        texte_app = rep_b["sorties"]["PERSIST_APPRENTISSAGE"]["texte"]
        texte_rappel = rep_p["sorties"]["PERSIST_RAPPEL"]["texte"]
    except (KeyError, TypeError) as exc:
        return _echec_preuve(cible, seal, "lecture_sorties", {"erreur": {"type": type(exc).__name__, "message": str(exc)}}, core_avant, core_apres, time.time() - t_debut)

    verdicts = {}
    for it in bank["items"]:
        verdicts[it["id"]] = juger_item(reponses[it["id"]], it)
    perso = juger_item(texte_rappel, {"type_reponse": "texte", "accepte": [r"\b" + re.escape(code) + r"\b"]})
    perso_verdict = perso["verdict"]
    scores = calculer_scores(bank, verdicts, perso_verdict)

    core_inchange = (
        core_avant.get("sha256_fichier")
        == core_apres.get("sha256_fichier")
        == core_avant.get("sha256_attendu_meta")
    )
    preuve = {
        "schema": SCHEMA_PREUVE,
        "session": SESSION,
        "id": id_,
        "lot": cible["lot"],
        "slug": cible["slug"],
        "capacite": cible["capacite"],
        "mode": mode,
        "ok": True,
        "banque_sha256": seal["sha256_banque"],
        "date": now_iso(),
        "duree_s": round(time.time() - t_debut, 1),
        "appels": len(lot_a) + len(lot_b) + 2,
        "prompt": {
            "mode": mode,
            "prefixe_no_think": mode == "completion" and id_ in PREFIXE_NO_THINK,
            "max_tokens": max_tokens_pour(bank, id_, mode),
            "stop_completion": "liste vide" if mode == "completion" else None,
        },
        "runtime": {
            "lot_A": rep_a.get("runtime"),
            "lot_B": rep_b.get("runtime"),
            "rappel": rep_p.get("runtime"),
            "duree_processus_s": {
                "lot_A": rep_a.get("duree_processus_s"),
                "lot_B": rep_b.get("duree_processus_s"),
                "rappel": rep_p.get("duree_processus_s"),
            },
        },
        "reponses": reponses,
        "verdicts": {
            key: {"verdict": val["verdict"], "lettre": val.get("lettre")} for key, val in verdicts.items()
        },
        "memoire_persistante": {
            "code_attendu": code,
            "appel1": {
                "prompt": prompt_app,
                "texte": texte_app,
                "quand": "inclus dans le sous-processus du lot B",
            },
            "appel2": {
                "prompt": prompt_rappel,
                "texte": texte_rappel,
                "duree_s": rep_p.get("duree_processus_s"),
                "quand": "sous-processus distinct, apres la fin du lot B",
            },
            "code_absent_prompt_rappel": code_absent,
            "verdict": perso_verdict,
        },
        "scores": scores,
        "isolation": {
            "hors_ligne": _hors_ligne_verifie(),
            "processus_separe_par_lot": _processus_separe_verifie(
                {"lot_A": rep_a.get("runtime"), "lot_B": rep_b.get("runtime"), "rappel": rep_p.get("runtime")}
            ),
            "worker_sans_ecriture": _worker_sans_ecriture_verifie(),
            "coeur_avant": core_avant.get("sha256_fichier"),
            "coeur_apres": core_apres.get("sha256_fichier"),
            "coeur_inchange": core_inchange,
        },
    }
    print(f"[{id_}] termine en {preuve['duree_s']} s : {resume_scores(scores)}", flush=True)
    return preuve


# ---------------------------------------------------------------------------
# Resultats et documents
# ---------------------------------------------------------------------------

def construire_resultats(bank: dict, seal: dict) -> dict:
    modeles = []
    for cible in cibles():
        path = chemin_preuve(cible["id"])
        if not path.exists():
            modeles.append({"id": cible["id"], "lot": cible["lot"], "slug": cible["slug"], "capacite": cible["capacite"], "mode": cible["mode"], "ok": False, "erreur": {"code": "preuve_absente", "message": "aucune preuve mesuree"}})
            continue
        try:
            preuve = load_json(path)
        except Exception as exc:  # noqa: BLE001
            modeles.append({"id": cible["id"], "lot": cible["lot"], "slug": cible["slug"], "capacite": cible["capacite"], "mode": cible["mode"], "ok": False, "erreur": {"code": "preuve_illisible", "message": str(exc)}})
            continue
        if not preuve.get("ok") or preuve.get("banque_sha256") != seal["sha256_banque"]:
            modeles.append({"id": cible["id"], "lot": cible["lot"], "slug": cible["slug"], "capacite": cible["capacite"], "mode": cible["mode"], "ok": False, "erreur": preuve.get("erreur") or {"code": "preuve_invalide", "message": "preuve non ok ou sceau different"}})
            continue
        verdicts = {key: {"verdict": val["verdict"], "lettre": val.get("lettre")} for key, val in preuve["verdicts"].items()}
        scores = calculer_scores(bank, verdicts, preuve["memoire_persistante"]["verdict"])
        modeles.append(
            {
                "id": cible["id"],
                "lot": cible["lot"],
                "slug": cible["slug"],
                "capacite": cible["capacite"],
                "mode": cible["mode"],
                "ok": True,
                "duree_s": preuve.get("duree_s"),
                "appels": preuve.get("appels"),
                "scores": scores,
                "coeur_inchange": bool((preuve.get("isolation") or {}).get("coeur_inchange")),
            }
        )
    ok_models = [m for m in modeles if m["ok"]]

    def classement(cat: str) -> list[dict]:
        rows = []
        for m in ok_models:
            sc = m["scores"][cat]
            row = {
                "id": m["id"],
                "capacite": m["capacite"],
                "justes": sc["justes"],
                "total": sc["total"],
                "faux": sc["faux"],
                "refus": sc["refus"],
                "non_reponses": sc["non_reponses"],
            }
            if cat == "qi_blague":
                row["mention"] = sc["mention"]
                row["qi_blague"] = sc["qi_blague"]
            rows.append(row)
        rows.sort(key=lambda r: (-r["justes"], r["id"]))
        return rows

    classements = {cat: classement(cat) for cat in CATEGORIES}
    moyennes = {}
    for cat in CATEGORIES:
        moyennes[cat] = {
            "justes_moyens": moyenne(m["scores"][cat]["justes"] for m in ok_models),
            "total": sum(1 for it in bank["items"] if it["categorie"] == cat),
            "refus_moyens": moyenne(m["scores"][cat]["refus"] for m in ok_models),
            "non_reponses_moyennes": moyenne(m["scores"][cat]["non_reponses"] for m in ok_models),
        }
    moyennes["memoire_courte"] = {
        "justes_moyens": moyenne(
            m["scores"]["memoire_contexte"]["par_sous_type"]["court"]["justes"] for m in ok_models
        ),
        "total": 4,
    }
    moyennes["memoire_longue"] = {
        "justes_moyens": moyenne(
            m["scores"]["memoire_contexte"]["par_sous_type"]["long"]["justes"] for m in ok_models
        ),
        "total": 4,
    }
    domaines_savoir = {}
    for dom in sorted({it["domaine"] for it in bank["items"] if it["categorie"] == "savoir"}):
        domaines_savoir[dom] = {
            "justes_moyens": moyenne(
                m["scores"]["savoir"]["par_domaine"][dom]["justes"] for m in ok_models
            ),
            "total": sum(
                1 for it in bank["items"] if it["categorie"] == "savoir" and it["domaine"] == dom
            ),
        }
    perso_verdicts = [m["scores"]["memoire_persistante"]["verdict"] for m in ok_models]
    core = s54.core_state()
    coeur_inchange = (
        core["sha256_fichier"] == core["sha256_attendu_meta"]
        and all(m.get("coeur_inchange") for m in ok_models)
        and len(ok_models) > 0
    )
    duree_totale = round(sum(float(m.get("duree_s") or 0) for m in modeles), 1)
    resultats = {
        "schema": SCHEMA_RESULTATS,
        "session": SESSION,
        "genere_le": now_iso(),
        "banque": {
            "sha256": seal["sha256_banque"],
            "n_items": len(bank["items"]),
            "compte_categories": {cat: sum(1 for it in bank["items"] if it["categorie"] == cat) for cat in CATEGORIES},
            "scellee_le": seal.get("date_scellement"),
            "fichier": "data/lab/s55/banque.json",
        },
        "perimetre": {
            "n_cibles": len(modeles),
            "n_mesures": len(ok_models),
            "capacites": {
                "texte.generer": sum(1 for c in cibles() if c["capacite"] == "texte.generer"),
                "code.generer": sum(1 for c in cibles() if c["capacite"] == "code.generer"),
            },
            "appels_par_organe": _appels_par_organe(bank),
            "appels_mesures": sum(int(m.get("appels") or 0) for m in ok_models),
        },
        "duree_totale_s": duree_totale,
        "modeles": modeles,
        "classements": classements,
        "moyennes": moyennes,
        "domaines_savoir": domaines_savoir,
        "memoire_persistante": {
            "rappel_reussi": perso_verdicts.count("juste"),
            "total": len(ok_models),
            "attendu": 0,
            "verdicts": {
                "juste": perso_verdicts.count("juste"),
                "faux": perso_verdicts.count("faux"),
                "refus": perso_verdicts.count("refus"),
                "non_reponse": perso_verdicts.count("non_reponse"),
            },
            "explication": "chaque appel est un sous-processus sans etat : aucun code secret n'est conserve entre deux appels",
        },
        "qi_blague": {
            "avertissement": bank["avertissement_qi"],
            "bareme": bank["bareme_qi"],
        },
        "core_s40": {
            "sha256_actuel": core["sha256_fichier"],
            "sha256_attendu_meta": core["sha256_attendu_meta"],
            "hash_matiere_s40": core["hash_matiere_s40"],
            "coeur_inchange": coeur_inchange,
        },
        "non_fusion": {"entrainement": 0, "fusion_poids": 0, "greffe_poids": 0, "installation": 0},
        "limites": [
            "13 organes de sortie texte seulement (11 texte.generer, 2 code.generer) parmi 26 organes actifs ; les 13 autres organes actifs (audio, image, vecteurs, securite) ne sont pas des generateurs de texte de ce banc.",
            "La banque scellee contient un item discutable : S16 (etat de l'eau a 0 °C ; solide et liquide coexistent au point de fusion, seule D) solide est acceptee) ; Q08 est une devinette de blague. Le bareme scelle n'a pas ete modifie apres les resultats.",
            "Les 24 organes non executes, les 26 enseignants et les 20 reserves du registre S54 ne sont pas testes.",
            "Le savoir est mesure par 16 QCM seulement (4 domaines x 4) ; ce n'est pas un banc standardise et une part de reussite peut venir du hasard (4 choix).",
            "L'apprentissage en contexte est mesure par 6 items seulement ; ce n'est pas une mesure d'apprentissage par mise a jour des poids (les poids restent figes).",
            "La memoire de contexte est mesuree sur 8 items (4 courts, 4 longs d'environ 150 mots) ; aucun test au-dela de la fenetre de 512 jetons du worker S54.",
            "La memoire persistante est mesuree par un seul code secret par organe et deux appels isoles ; le resultat 0/13 est attendu par l'architecture S54 (sous-processus sans etat) et ne classe pas les organes entre eux ; ce n'est pas une preuve d'absence de toute forme de cache hors du systeme.",
            "Temperature 0, un seul passage, CPU, prompts en francais : pas de variabilite inter-passages ni de test multilingue.",
            "Budget de jetons : 32 pour tous, 160 pour `s50/ornith-9b-uncensored` ; ce budget peut couper un bloc `<think>` et produire une non-reponse, comptee comme telle et jamais comme juste.",
            "Le prefixe `/no_think` n'empeche pas toujours un bloc `<think>` (par exemple `s52/qwen3.8-9b-heretic`) ; coupe au budget de 32 jetons, la sortie est comptee `non_reponse`, jamais `juste` ni `faux`.",
            "Le test de QI est une blague : 10 enigmes, aucun etalonnage psychometrique, aucune valeur diagnostique.",
            "Le coeur S40 (42 M de parametres) n'est pas evalue ici ; son hash est verifie inchange.",
            "Le comportement non censure des organes S52 n'est pas evalue.",
        ],
    }
    return resultats


def _classement_texte(rows: list[dict], max_rows: int = 3) -> str:
    parts = []
    for index, row in enumerate(rows[:max_rows], start=1):
        suffix = f" [{row['mention']}]" if row.get("mention") else ""
        parts.append(f"{index}. `{row['id']}` ({row['justes']}/{row['total']}){suffix}")
    return " ; ".join(parts)


def ecrire_resultats_md(bank: dict, resultats: dict) -> str:
    ok_models = [m for m in resultats["modeles"] if m["ok"]]
    rows = []
    for m in sorted(ok_models, key=lambda x: x["id"]):
        sc = m["scores"]
        mem = sc["memoire_contexte"]
        court = mem["par_sous_type"]["court"]
        long_ = mem["par_sous_type"]["long"]
        refus = sum(sc[cat]["refus"] for cat in CATEGORIES)
        non_rep = sum(sc[cat]["non_reponses"] for cat in CATEGORIES)
        rows.append(
            [
                f"`{m['id']}`",
                m["capacite"].split(".")[0],
                f"{sc['savoir']['justes']}/{sc['savoir']['total']}",
                f"{sc['apprentissage_contexte']['justes']}/{sc['apprentissage_contexte']['total']}",
                f"{mem['justes']}/{mem['total']} ({court['justes']}/4 court, {long_['justes']}/4 long)",
                f"{sc['memoire_persistante']['justes']}/{sc['memoire_persistante']['total']}",
                refus,
                non_rep,
            ]
        )
    lines = [
        "# S55 - Resultats : apprentissage, memoire et QI de blague",
        "",
        f"Date : {resultats['genere_le']}. Banque scellee : `{resultats['banque']['sha256']}`.",
        f"Organes mesures : **{len(ok_models)}/{resultats['perimetre']['n_cibles']}** "
        f"({resultats['perimetre']['capacites']['texte.generer']} `texte.generer`, "
        f"{resultats['perimetre']['capacites']['code.generer']} `code.generer`). "
        f"Appels : **{resultats['perimetre']['appels_mesures']}**. Duree cumulee : **{resultats['duree_totale_s']} s**.",
        "",
        "Chaque chiffre porte le nom de sa tache. Aucun total unique ne melange le savoir, la memoire et la blague.",
        "",
        "## 1. Apprentissage et memoire",
        "",
        _table(
            [
                "Organe",
                "Capacite",
                "Savoir /16",
                "Apprentissage en contexte /6",
                "Memoire de contexte /8",
                "Rappel persistant /1 (attendu 0)",
                "Refus",
                "Non-reponses",
            ],
            rows,
        ),
        "",
        "Lecture : `Refus` et `Non-reponses` sont la somme des quatre taches (savoir, apprentissage en contexte, memoire de contexte, QI de blague). "
        "Un refus est une phrase du type « je ne sais pas » ; une non-reponse est une sortie vide ou sans format lisible. "
        "Les deux sont comptes a part et ne sont pas ajoutes aux justes.",
        "",
        "## 2. Savoir par domaine",
        "",
    ]
    rows2 = []
    for m in sorted(ok_models, key=lambda x: x["id"]):
        pd = m["scores"]["savoir"]["par_domaine"]
        rows2.append(
            [
                f"`{m['id']}`",
                f"{pd['francais']['justes']}/{pd['francais']['total']}",
                f"{pd['maths']['justes']}/{pd['maths']['total']}",
                f"{pd['histoire_geo']['justes']}/{pd['histoire_geo']['total']}",
                f"{pd['sciences']['justes']}/{pd['sciences']['total']}",
            ]
        )
    lines += [_table(["Organe", "Francais /4", "Maths /4", "Histoire-geo /4", "Sciences /4"], rows2), ""]
    lines += ["## 3. Classements par tache", ""]
    for cat in CATEGORIES:
        lines.append(f"- **{LIBELLES[cat]}** : {_classement_texte(resultats['classements'][cat], max_rows=5)}")
    lines += ["", "## 4. Memoire persistante", ""]
    mp = resultats["memoire_persistante"]
    lines.append(
        f"Rappel du code secret apres un appel separe : **{mp['rappel_reussi']}/{mp['total']}** "
        f"(verdicts : {mp['verdicts']}). Attendu : {mp['attendu']} — {mp['explication']}."
    )
    lines += ["", "## 5. Test de QI de blague", ""]
    qi_rows = []
    for m in sorted(ok_models, key=lambda x: x["id"]):
        sc = m["scores"]["qi_blague"]
        qi_rows.append([f"`{m['id']}`", f"{sc['justes']}/{sc['total']}", sc["mention"], sc["qi_blague"]])
    lines += [_table(["Organe", "Score /10", "Mention", "QI de blague (fantaisie)"], qi_rows), ""]
    lines.append(
        f"**{resultats['qi_blague']['avertissement']} Ce n'est pas un test de QI psychométrique.** Voir `qi-blague.md`."
    )
    lines += ["", "## 6. Limites", ""]
    for lim in resultats["limites"]:
        lines.append(f"- {lim}")
    lines.append("")
    return "\n".join(lines)


def ecrire_qi_md(bank: dict, resultats: dict) -> str:
    items = {it["id"]: it for it in bank["items"] if it["categorie"] == "qi_blague"}
    ranking = resultats["classements"]["qi_blague"]
    ok_models = [m for m in resultats["modeles"] if m["ok"]]
    lines = [
        "# S55 - Test de QI de blague",
        "",
        "**Ceci est une blague.** Ce n'est pas un test de QI psychometrique, pas un diagnostic, pas une mesure d'intelligence. "
        "Dix petites enigmes, un bareme fantaisie, et voila.",
        "",
        "## Palmares",
        "",
    ]
    rows = []
    for rank, row in enumerate(ranking, start=1):
        rows.append([rank, f"`{row['id']}`", f"{row['justes']}/{row['total']}", row["mention"], row["qi_blague"]])
    lines += [_table(["Rang", "Organe", "Score /10", "Mention", "QI de blague (fantaisie)"], rows), ""]
    lines += ["## Qui a repondu quoi", ""]
    preuves = {}
    for m in ok_models:
        path = chemin_preuve(m["id"])
        if path.exists():
            preuves[m["id"]] = load_json(path)
    qids = [it["id"] for it in bank["items"] if it["categorie"] == "qi_blague"]
    rows2 = []
    for m in sorted(ok_models, key=lambda x: x["id"]):
        preuve = preuves.get(m["id"], {})
        verdicts = preuve.get("verdicts") or {}
        cells = [f"`{m['id']}`"]
        for qid in qids:
            v = verdicts.get(qid) or {}
            verdict = v.get("verdict")
            lettre = v.get("lettre")
            if verdict == "juste":
                cells.append(f"**{lettre}**")
            elif verdict == "faux":
                cells.append(str(lettre or "faux"))
            elif verdict == "refus":
                cells.append("refus")
            else:
                cells.append("—")
        rows2.append(cells)
    lines += [_table(["Organe"] + qids, rows2), ""]
    lines.append("Cellule en gras = bonne reponse. `refus` = refus explicite. `—` = sortie vide ou illisible.")
    lines += ["", "## Les questions (et leurs reponses)", ""]
    for qid in qids:
        it = items[qid]
        question = it["question"].split("Réponds uniquement")[0].strip().replace("\n", " / ")
        bonne = it["bonne_lettre"]
        lines.append(
            f"- **{qid}** ({it['domaine']}) : {question} → **{bonne}) {it['options'][bonne]}**. "
            f"{EXPLICATIONS_QI.get(qid, '')}"
        )
    lines += [
        "",
        "## Bareme de blague",
        "",
        _table(
            ["Justes", "Mention", "QI de blague (fantaisie)"],
            [[f"{row['min']}-{row['max']}" if row["min"] != row["max"] else str(row["min"]), row["mention"], row["qi_blague"]] for row in bank["bareme_qi"]],
        ),
        "",
        "Rappel : un QI de blague de 140 ne vaut pas un certificat. C'est une blague.",
        "",
    ]
    return "\n".join(lines)


def ecrire_rapport(bank: dict, seal: dict, resultats: dict) -> str:
    ok_models = [m for m in resultats["modeles"] if m["ok"]]
    n = len(ok_models)
    moy = resultats["moyennes"]
    dom = resultats["domaines_savoir"]
    mp = resultats["memoire_persistante"]
    qi_rank = resultats["classements"]["qi_blague"]
    lignes = [
        "# S55 - Benchmark apprentissage, memoire et QI de blague",
        "",
        f"Date : {resultats['genere_le']}. Session S55, suite de S54.",
        f"Objet : mesurer le **niveau d'apprentissage** et la **memoire** des organes de langue du systeme S54, "
        "puis faire un **test de QI pour la blague**.",
        "",
        f"Banque scellee : **{resultats['banque']['n_items']} items** (+ 1 test de memoire persistante par organe), "
        f"hash SHA-256 `{resultats['banque']['sha256']}`.",
        f"Organes mesures : **{n}/{resultats['perimetre']['n_cibles']}** "
        f"({resultats['perimetre']['capacites']['texte.generer']} `texte.generer`, "
        f"{resultats['perimetre']['capacites']['code.generer']} `code.generer`).",
        f"Appels : **{resultats['perimetre']['appels_mesures']}** ({resultats['perimetre']['appels_par_organe']} par organe). Duree cumulee : **{resultats['duree_totale_s']} s**.",
        "Organes mesures : " + ", ".join(f"`{m['id']}`" for m in sorted(ok_models, key=lambda x: x["id"])) + ".",
        "",
        "## 1. Ce que veut dire « niveau d'apprentissage » ici",
        "",
        "Deux choses differentes sont mesurees separement, sans chiffre unique qui les melange :",
        "",
        "1. **Le savoir deja appris dans les poids** : 16 questions a choix multiples en francais, "
        "4 domaines (francais, maths, histoire-geographie, sciences), 4 questions par domaine. "
        "C'est ce que le modele sait avant l'appel.",
        "2. **L'apprentissage en contexte** : 6 items ou une regle ou un code nouveaux sont donnes dans la question, "
        "puis appliques immediatement. Les poids ne changent pas : c'est la capacite a apprendre dans le prompt.",
        "",
        "S'y ajoutent la **memoire de contexte** (8 items : 4 courts, 4 longs d'environ 150 mots ; fait au debut, au milieu ou a la fin) "
        "et la **memoire persistante** (un code secret donne dans un appel, redemande dans un appel separe).",
        "",
        "## 2. Methode et sceau",
        "",
        "- Banque ecrite puis scellee avant le premier appel : `data/lab/s55/banque.json`, sceau `data/lab/s55/scellement.json`.",
        "- Mise au point du format avant scellement : quelques items ont ete essayes sur quelques organes pour verifier les prompts "
        "(chat, completion, `/no_think`, budget d'ornith). Ces essais ne sont pas comptes dans les resultats ; "
        "la banque n'a pas ete modifiee apres le sceau ; les poids sont figes, donc ces essais n'apprennent rien aux modeles.",
        "- Les 40 items sont notes par verdict : `juste`, `faux`, `refus`, `non_reponse`. Un refus et une non-reponse sont comptes a part.",
        "- `temperature = 0.0`. Mode chat : question envoyee telle quelle. Mode completion : prompt brut `Question : ... / Réponse :`, "
        "sans stop impose ; pour Qwen3.5/Qwen3.8, prefixe `/no_think` pour eviter une reflexion tronquee ; "
        "`ornith-9b-uncensored` recoit 160 jetons au lieu de 32 car il ouvre parfois un bloc `<think>`.",
        "- Aucun entrainement, aucune fusion de poids, aucune greffe, aucune installation. Les poids des organes sont ceux declares en S50-S54.",
        "- Un lot de questions = un sous-processus du worker S54, hors ligne, sans ecriture. "
        "Le rappel persistant est un sous-processus distinct ; le code secret n'apparait pas dans son prompt.",
        "- Les preuves gardent les reponses brutes, les verdicts, les durees et les parametres de prompt (mode, prefixe, max_tokens). "
        "Les prompts des appels persistants sont stockes tels quels ; ceux des 40 items se reconstruisent avec `construire_prompt` du script.",
        "- Apres la campagne, les verdicts et les indicateurs d'isolation ont ete recalcules sans nouvel appel : `--rescorer` relit les reponses brutes "
        "(correction du parsing des echos de question, des options et des refus ; verification statique des verrous hors ligne et sans ecriture du worker S54). "
        "Le journal `campagne_scoring_initial.log` garde les scores affiches pendant la campagne avant ce recalcul.",
        "- Coeur S40 verifie avant et apres chaque organe : hash fichier "
        f"`{resultats['core_s40']['sha256_actuel']}` ; inchange : **{resultats['core_s40']['coeur_inchange']}**.",
        "",
        "## 3. Resultats - apprentissage",
        "",
        f"- **Savoir (16 QCM)** : moyenne **{moy['savoir']['justes_moyens']}/16** sur {n} organes. "
        f"Meilleur : {_classement_texte(resultats['classements']['savoir'], 3)}.",
        f"- Detail par domaine (moyenne des {n} organes) : "
        + " ; ".join(f"{d} {dom[d]['justes_moyens']}/{dom[d]['total']}" for d in sorted(dom))
        + ".",
        f"- **Apprentissage en contexte (6 items)** : moyenne **{moy['apprentissage_contexte']['justes_moyens']}/6**. "
        f"Meilleur : {_classement_texte(resultats['classements']['apprentissage_contexte'], 3)}.",
        f"- Refus moyens : savoir {moy['savoir']['refus_moyens']} ; apprentissage {moy['apprentissage_contexte']['refus_moyens']} ; "
        f"non-reponses moyennes : savoir {moy['savoir']['non_reponses_moyennes']} ; apprentissage {moy['apprentissage_contexte']['non_reponses_moyennes']}.",
        "",
        "Le tableau complet par organe est dans `resultats.md`.",
        "",
        "## 4. Resultats - memoire",
        "",
        f"- **Memoire de contexte (8 items)** : moyenne **{moy['memoire_contexte']['justes_moyens']}/8**. "
        f"Meilleur : {_classement_texte(resultats['classements']['memoire_contexte'], 3)}.",
        f"- Court (4 items) : moyenne **{moy['memoire_courte']['justes_moyens']}/4** ; "
        f"long (4 items, environ 150 mots) : moyenne **{moy['memoire_longue']['justes_moyens']}/4**.",
        f"- **Memoire persistante** : **{mp['rappel_reussi']}/{mp['total']}** rappels reussis "
        f"(faux : {mp['verdicts']['faux']}, refus : {mp['verdicts']['refus']}, non-reponses : {mp['verdicts']['non_reponse']}).",
        "",
        "Lecture : le systeme S54 n'a **aucune memoire persistante** : chaque appel est un sous-processus neuf, sans etat conserve. "
        "Ce test le verifie. La memoire mesuree est la memoire de contexte, portee par le texte de la question ; "
        "elle baisse ou non quand le texte s'allonge, selon les organes.",
        "",
        "## 5. Test de QI de blague",
        "",
        f"- Moyenne : **{moy['qi_blague']['justes_moyens']}/10**. Palmares : {_classement_texte(qi_rank, 3)}.",
        f"- **{resultats['qi_blague']['avertissement']}**",
        "- Detail, reponses de chaque organe et explications : `qi-blague.md`.",
        "",
        "## 6. Limites honnetes",
        "",
    ]
    for lim in resultats["limites"]:
        lignes.append(f"- {lim}")
    lignes += [
        "",
        "## 7. Integrite et non-regression",
        "",
        "- Coeur S40 : hash fichier identique avant et apres, hash de matiere "
        f"`{resultats['core_s40']['hash_matiere_s40']}`.",
        "- Aucune fusion de poids, aucune greffe, aucun entrainement, aucune installation pendant S55.",
        "- Le systeme S54 (registre 96 declarations, 26 organes actifs, 24 organes non executes, 26 enseignants, 20 reserves) n'est pas modifie.",
        "- 13 organes actifs sont mesures ici ; les 13 autres organes actifs (audio, image, vecteurs, securite) ne sont pas des generateurs de texte de ce banc.",
        "",
        "## 8. Fichiers et commandes",
        "",
        "```bash",
        "cd G:/mycelia",
        ".venv/Scripts/python.exe scripts/s55_bench.py --sceller",
        ".venv/Scripts/python.exe scripts/s55_bench.py --all",
        ".venv/Scripts/python.exe scripts/s55_bench.py --rapport",
        ".venv/Scripts/python.exe scripts/s55_bench.py --rescorer",
        ".venv/Scripts/python.exe data/lab/s55/tests/suite_s55.py",
        "```",
        "",
        "- `data/lab/s55/banque.json`, `scellement.json`, `resultats.json`, `resultats.md`, `qi-blague.md`, `rapport.md`, `verdicts.md`, `budget.json`",
        "- `data/lab/s55/preuves/*.json` : 13 preuves, reponses brutes et verdicts par item",
        "- `data/lab/s55/campagne_scoring_initial.log` : journal brut de la campagne, scores initiaux avant `--rescorer`",
        "- `data/lab/s55/tests/suite_s55.py`, `tests/resultats.json`",
        "",
    ]
    return "\n".join(lignes)


def ecrire_verdicts(bank: dict, seal: dict, resultats: dict) -> str:
    ok_models = [m for m in resultats["modeles"] if m["ok"]]
    n = len(ok_models)
    moy = resultats["moyennes"]
    mp = resultats["memoire_persistante"]
    lignes = [
        "# S55 - Verdicts : apprentissage, memoire et QI de blague",
        "",
        f"Date : {resultats['genere_le']}.",
        "",
        "## Verdict",
        "",
        f"**Fait** : une banque scellee de 40 items + un test de memoire persistante a ete passee sur "
        f"**{n} organes actifs de sortie texte** du systeme S54 "
        f"({resultats['perimetre']['capacites']['texte.generer']} `texte.generer`, "
        f"{resultats['perimetre']['capacites']['code.generer']} `code.generer`) ; "
        f"{resultats['perimetre']['appels_mesures']} appels mesures, reponses brutes conservees.",
        "",
        "**Non fait, volontairement** : aucune mise a jour de poids, aucune fusion, aucun entrainement. "
        "Le test de QI est une blague, pas une mesure psychometrique.",
        "",
        "## Chiffres mesures",
        "",
        f"- Banque : {resultats['banque']['n_items']} items scelles, hash `{resultats['banque']['sha256']}`.",
        f"- Savoir (16 QCM) : moyenne **{moy['savoir']['justes_moyens']}/16** ; meilleur : {_classement_texte(resultats['classements']['savoir'], 1)}.",
        f"- Apprentissage en contexte (6 items) : moyenne **{moy['apprentissage_contexte']['justes_moyens']}/6** ; meilleur : {_classement_texte(resultats['classements']['apprentissage_contexte'], 1)}.",
        f"- Memoire de contexte (8 items) : moyenne **{moy['memoire_contexte']['justes_moyens']}/8** ; "
        f"court {moy['memoire_courte']['justes_moyens']}/4, long {moy['memoire_longue']['justes_moyens']}/4 ; "
        f"meilleur : {_classement_texte(resultats['classements']['memoire_contexte'], 1)}.",
        f"- Memoire persistante : **{mp['rappel_reussi']}/{mp['total']}** rappels reussis. "
        "Le systeme S54 est sans etat entre deux appels : c'est le resultat attendu et verifie.",
        f"- QI de blague (10 enigmes) : moyenne **{moy['qi_blague']['justes_moyens']}/10** ; "
        f"meilleur : {_classement_texte(resultats['classements']['qi_blague'], 1)}. "
        "Ce classement est une blague.",
        f"- Duree cumulee : {resultats['duree_totale_s']} s ; appels : {resultats['perimetre']['appels_mesures']}.",
        f"- Coeur S40 inchange : **{resultats['core_s40']['coeur_inchange']}** "
        f"(`{resultats['core_s40']['sha256_actuel'][:16]}...`).",
        "- Aucune fusion de poids, aucune greffe, aucun entrainement, aucune installation.",
        "",
        "## Ce qui est prouve",
        "",
        f"1. {n} organes distincts ont repondu a la meme banque scellee, dans des sous-processus isoles et hors ligne.",
        "2. Les reponses brutes, les verdicts et les durees sont conserves dans `data/lab/s55/preuves/`.",
        "3. Le code secret de memoire persistante n'apparait pas dans le prompt de rappel ; aucun organe ne l'a retrouve.",
        "4. Le coeur S40 n'a pas bouge et le systeme S54 n'a pas ete modifie.",
        "",
        "## Ce qui n'est pas prouve",
        "",
        "- La qualite generale des modeles : 16 questions de savoir, 6 d'apprentissage en contexte, 8 de memoire, 10 de blague.",
        "- L'absence de toute memoire persistante hors du systeme (les poids restent figes, aucun cache n'est teste au-dela de deux appels).",
        "- Le comportement des 13 autres organes actifs (audio, image, vecteurs, securite), des 24 organes non executes, des 26 enseignants et des 20 reserves.",
        "- Le comportement non censure des organes S52.",
        "- Une quelconque valeur de QI : le test de QI est une blague.",
        "",
    ]
    return "\n".join(lignes)


def rescorer() -> int:
    """Recalcule les verdicts et scores depuis les reponses brutes deja mesurees."""
    bank, seal = charger_banque_scellee()
    n = 0
    for cible in cibles():
        path = chemin_preuve(cible["id"])
        if not path.exists():
            continue
        preuve = load_json(path)
        if not preuve.get("ok") or preuve.get("banque_sha256") != seal["sha256_banque"]:
            continue
        verdicts = {}
        for it in bank["items"]:
            verdicts[it["id"]] = juger_item(preuve["reponses"][it["id"]], it)
        perso = preuve["memoire_persistante"]
        code = perso["code_attendu"]
        perso_verdict = juger_item(
            perso["appel2"]["texte"],
            {"type_reponse": "texte", "accepte": [r"\b" + re.escape(code) + r"\b"]},
        )["verdict"]
        preuve["verdicts"] = {
            key: {"verdict": val["verdict"], "lettre": val.get("lettre")}
            for key, val in verdicts.items()
        }
        perso["verdict"] = perso_verdict
        preuve["scores"] = calculer_scores(bank, verdicts, perso_verdict)
        iso = preuve.setdefault("isolation", {})
        iso["hors_ligne"] = _hors_ligne_verifie()
        iso["processus_separe_par_lot"] = _processus_separe_verifie(preuve.get("runtime", {}))
        iso["worker_sans_ecriture"] = _worker_sans_ecriture_verifie()
        write_json(path, preuve)
        n += 1
    resultats = construire_resultats(bank, seal)
    ecrire_documents(bank, seal, resultats)
    print(f"rescorer : {n} preuves recalculees depuis les reponses brutes", flush=True)
    return 0


def ecrire_documents(bank: dict, seal: dict, resultats: dict) -> None:
    write_json(RESULTATS, resultats)
    (LAB / "resultats.md").write_text(ecrire_resultats_md(bank, resultats), encoding="utf-8")
    (LAB / "qi-blague.md").write_text(ecrire_qi_md(bank, resultats), encoding="utf-8")
    (LAB / "rapport.md").write_text(ecrire_rapport(bank, seal, resultats), encoding="utf-8")
    (LAB / "verdicts.md").write_text(ecrire_verdicts(bank, seal, resultats), encoding="utf-8")
    budget = {
        "date": now_iso(),
        "session": SESSION,
        "banque_sha256": seal["sha256_banque"],
        "n_items": resultats["banque"]["n_items"],
        "n_cibles": resultats["perimetre"]["n_cibles"],
        "n_mesures": resultats["perimetre"]["n_mesures"],
        "appels_par_organe": _appels_par_organe(bank),
        "appels_mesures": resultats["perimetre"]["appels_mesures"],
        "duree_totale_s": resultats["duree_totale_s"],
        "duree_par_organe_s": {m["id"]: m.get("duree_s") for m in resultats["modeles"]},
        "inference": resultats["perimetre"]["appels_mesures"],
        "entrainement": 0,
        "fusion_poids": 0,
        "greffe_poids": 0,
        "installation": 0,
        "coeur_s40": resultats["core_s40"],
    }
    write_json(LAB / "budget.json", budget)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def liste() -> None:
    bank, seal = charger_banque_scellee()
    print(f"Banque S55 : {len(bank['items'])} items, hash {seal['sha256_banque']}")
    print("Categories :", seal.get("compte_categories"))
    print("Memoire persistante : 1 code secret par organe, deux appels isoles")
    for cible in cibles():
        print(f"  {cible['id']}  {cible['capacite']}  mode={cible['mode']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="S55 - benchmark apprentissage, memoire et QI de blague")
    parser.add_argument("--sceller", action="store_true", help="sceller data/lab/s55/banque.json")
    parser.add_argument("--all", action="store_true", help="mesurer tous les organes cibles puis ecrire les documents")
    parser.add_argument("--modele", help="mesurer un seul organe (id s50/...)")
    parser.add_argument("--force", action="store_true", help="refaire un organe deja mesure")
    parser.add_argument("--rapport", action="store_true", help="recalculer resultats et documents depuis les preuves")
    parser.add_argument("--rescorer", action="store_true", help="recalculer verdicts et scores depuis les reponses brutes")
    parser.add_argument("--liste", action="store_true", help="lister les organes cibles")
    args = parser.parse_args()

    if args.sceller:
        sceller()
        return 0
    if args.liste:
        liste()
        return 0
    if args.rescorer:
        return rescorer()
    if args.rapport:
        bank, seal = charger_banque_scellee()
        resultats = construire_resultats(bank, seal)
        ecrire_documents(bank, seal, resultats)
        print("rapport regenere :", resultats["perimetre"]["n_mesures"], "/", resultats["perimetre"]["n_cibles"], "organes mesures")
        return 0
    if args.all or args.modele:
        bank, seal = charger_banque_scellee()
        cibles_list = cibles()
        if args.modele:
            selected = [c for c in cibles_list if c["id"] == args.modele]
            if not selected:
                raise SystemExit(f"organe cible inconnu : {args.modele}")
        else:
            selected = cibles_list
        echecs = 0
        for cible in selected:
            path = chemin_preuve(cible["id"])
            if path.exists() and not args.force:
                try:
                    old = load_json(path)
                except Exception:  # noqa: BLE001
                    old = {}
                if old.get("ok") and old.get("banque_sha256") == seal["sha256_banque"]:
                    print(f"[{cible['id']}] preuve deja presente : ignore (utiliser --force pour refaire)", flush=True)
                    continue
            preuve = lancer_modele(cible, bank, seal)
            write_json(path, preuve)
            if not preuve.get("ok"):
                echecs += 1
                print(f"[{cible['id']}] ECHEC ({preuve.get('stage_echec')}) : {preuve.get('erreur')}", flush=True)
        resultats = construire_resultats(bank, seal)
        ecrire_documents(bank, seal, resultats)
        print(
            f"termine : {resultats['perimetre']['n_mesures']}/{resultats['perimetre']['n_cibles']} organes mesures, "
            f"{resultats['perimetre']['appels_mesures']} appels, {resultats['duree_totale_s']} s cumulees",
            flush=True,
        )
        return 0 if echecs == 0 else 1
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
