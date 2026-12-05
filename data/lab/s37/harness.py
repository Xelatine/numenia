"""S37 — outillage du laboratoire de test.

Aucune mesure n'est ecrite ici : corpus, tokeniseurs, briques et boucles.
Chaque test vit dans son propre fichier sous tests/ et ecrit son JSON.
"""
from __future__ import annotations

import collections
import hashlib
import json
import math
import random
import re
import time
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F

LAB = Path(__file__).resolve().parent
ROOT = LAB.parents[2]
CACHE = LAB / "cache"
DEV = "cuda" if torch.cuda.is_available() else "cpu"
LN2 = math.log(2.0)
CHUNK_RE = re.compile(r"\S+|\s+")


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def sha_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def save_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def record_budget(test_id: str, result: dict) -> None:
    """Inscrit le cout mesure du test immediatement dans budget.json."""
    path = LAB / "budget.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for t in data["tests"]:
        if t["id"] == test_id:
            t["mesure"] = result
            t["statut"] = "execute" if result.get("ok", True) else "ecarte"
            break
    data["etat"] = "execution_en_cours"
    save_json(path, data)


# ---------------------------------------------------------------------------
# Monde Numenia
# ---------------------------------------------------------------------------

def load_world():
    d = json.loads((ROOT / "data/lab/s27/oracle_v2.json").read_text(encoding="utf-8"))
    tr = d["triplets"]
    docs = [f"Question : {t['question']}\nFiche : {t['fiche']}\nRéponse : {t['reponse']}" for t in tr]
    ids = [t["id"] for t in tr]
    order = sorted(range(len(ids)), key=lambda i: hashlib.sha256(ids[i].encode()).hexdigest())
    nval = 284
    val = set(order[:nval])
    train = [i for i in range(len(ids)) if i not in val]
    val_list = [i for i in order[:nval]]
    return {
        "triplets": tr,
        "docs": docs,
        "train_docs": [docs[i] for i in train],
        "val_docs": [docs[i] for i in val_list],
        "train_items": [tr[i] for i in train],
        "val_items": [tr[i] for i in val_list],
        "answers": [t["reponse"] for t in tr],
        "train_text": "\n\n".join(docs[i] for i in train),
        "val_text": "\n\n".join(docs[i] for i in val_list),
        "sha": hashlib.sha256((ROOT / "data/lab/s27/oracle_v2.json").read_bytes()).hexdigest(),
    }


def load_texte():
    rows = [json.loads(l) for l in (ROOT / "data/lab/s28/triplets_texte.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    order = sorted(range(len(rows)), key=lambda i: hashlib.sha256(rows[i]["id"].encode()).hexdigest())
    nval = 160
    val = set(order[:nval])
    train = [rows[i] for i in range(len(rows)) if i not in val]
    val_rows = [rows[i] for i in order[:nval]]
    return {"rows": rows, "train": train, "val": val_rows, "sha": hashlib.sha256((ROOT / "data/lab/s28/triplets_texte.jsonl").read_bytes()).hexdigest()}


# ---------------------------------------------------------------------------
# Tokeniseurs
# ---------------------------------------------------------------------------

class ByteTok:
    name = "octet"
    vocab_size = 256

    def encode(self, text: str):
        return list(text.encode("utf-8"))

    def decode(self, ids):
        return bytes(int(i) for i in ids).decode("utf-8")


class BpeTok:
    """BPE sur octets, par chunks (espaces compris) ; decodage exact."""

    name = "bpe"

    def __init__(self, merges=None):
        self.merges = list(merges or [])
        self.ranks = {p: i for i, p in enumerate(self.merges)}
        self.vocab_size = 256 + len(self.merges)
        self._enc = {}
        self._exp = {}

    def _merge_chunk(self, ids):
        ids = list(ids)
        while len(ids) > 1:
            best = None
            for i in range(len(ids) - 1):
                r = self.ranks.get((ids[i], ids[i + 1]))
                if r is not None and (best is None or r < best[0]):
                    best = (r, i)
            if best is None:
                break
            r, i = best
            ids[i:i + 2] = [256 + r]
        return ids

    def encode(self, text: str):
        out = []
        for ch in CHUNK_RE.findall(text):
            ids = self._enc.get(ch)
            if ids is None:
                ids = self._merge_chunk(ch.encode("utf-8"))
                self._enc[ch] = ids
            out.extend(ids)
        return out

    def expand(self, i: int) -> bytes:
        b = self._exp.get(i)
        if b is None:
            if i < 256:
                b = bytes([i])
            else:
                a, c = self.merges[i - 256]
                b = self.expand(a) + self.expand(c)
            self._exp[i] = b
        return b

    def decode(self, ids):
        return b"".join(self.expand(int(i)) for i in ids).decode("utf-8")

    def bytes_of_ids(self, ids) -> int:
        return sum(len(self.expand(int(i))) for i in ids)

    @classmethod
    def train(cls, text: str, merges: int = 256, sample_chunks: int = 12000, seed: int = 42):
        chunks = CHUNK_RE.findall(text)
        rng = random.Random(seed)
        rng.shuffle(chunks)
        seqs = [list(c.encode("utf-8")) for c in chunks[:sample_chunks]]
        out = []
        for _ in range(merges):
            counts = collections.Counter()
            for s in seqs:
                for a, b in zip(s, s[1:]):
                    counts[(a, b)] += 1
            if not counts:
                break
            pair, _ = max(counts.items(), key=lambda kv: (kv[1], -kv[0][0], -kv[0][1]))
            out.append(pair)
            new_id = 256 + len(out) - 1
            newseqs = []
            for s in seqs:
                i = 0
                ns = []
                while i < len(s):
                    if i + 1 < len(s) and (s[i], s[i + 1]) == pair:
                        ns.append(new_id)
                        i += 2
                    else:
                        ns.append(s[i])
                        i += 1
                newseqs.append(ns)
            seqs = newseqs
        return cls(out)


def get_world_tok(kind: str = "bpe"):
    """Tokeniseur du monde, mis en cache (donnees, pas modele)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"tok_world_{kind}.json"
    w = load_world()
    if path.exists():
        obj = json.loads(path.read_text(encoding="utf-8"))
        if obj.get("sha_source") == w["sha"]:
            if kind == "bpe":
                return BpeTok([tuple(p) for p in obj["merges"]])
            return ByteTok()
    if kind == "bpe":
        tok = BpeTok.train(w["train_text"], 256, seed=42)
        save_json(path, {"sha_source": w["sha"], "kind": kind, "merges": [list(p) for p in tok.merges]})
    else:
        tok = ByteTok()
        save_json(path, {"sha_source": w["sha"], "kind": kind, "merges": []})
    return tok


def world_encoded(kind: str, seq: int):
    """IDs train/val du monde + plancher 1418, en cache."""
    CACHE.mkdir(parents=True, exist_ok=True)
    w = load_world()
    tok = get_world_tok(kind)
    path = CACHE / f"world_{kind}_{seq}.pt"
    if path.exists():
        obj = torch.load(path, weights_only=False)
        if obj.get("sha") == w["sha"] and obj.get("merges") == len(getattr(tok, "merges", [])):
            obj["tok"] = tok
            return obj
    train_ids = tok.encode(w["train_text"])
    val_ids = tok.encode(w["val_text"])
    floor = floor_1418(tok, w["answers"])
    obj = {
        "sha": w["sha"], "kind": kind, "seq": seq,
        "train": torch.tensor(train_ids, dtype=torch.long),
        "val": torch.tensor(val_ids, dtype=torch.long),
        "val_text_bytes": len(w["val_text"].encode("utf-8")),
        "train_text_bytes": len(w["train_text"].encode("utf-8")),
        "merges": len(getattr(tok, "merges", [])),
        "floor": floor,
        "train_docs": len(w["train_docs"]), "val_docs": len(w["val_docs"]),
    }
    torch.save(obj, path)
    obj["tok"] = tok
    return obj


def floor_1418(tok, answers):
    ok = 0
    bad = []
    for a in answers:
        try:
            if tok.decode(tok.encode(a)) == a:
                ok += 1
            else:
                bad.append(a)
        except Exception:
            bad.append(a)
    return {"n": len(answers), "justes": ok, "tenu": ok == len(answers), "pertes": bad[:5]}


# ---------------------------------------------------------------------------
# Briques
# ---------------------------------------------------------------------------

class Attn(nn.Module):
    def __init__(self, d, h):
        super().__init__()
        self.h = h
        self.q = nn.Linear(d, d)
        self.k = nn.Linear(d, d)
        self.v = nn.Linear(d, d)
        self.o = nn.Linear(d, d)

    def forward(self, x, causal=True, need_w=False, mem=None):
        B, T, D = x.shape
        H = self.h
        hd = D // H
        q = self.q(x).view(B, T, H, hd).transpose(1, 2)
        if mem is None:
            k = self.k(x).view(B, T, H, hd).transpose(1, 2)
            v = self.v(x).view(B, T, H, hd).transpose(1, 2)
            att = q @ k.transpose(-1, -2) / math.sqrt(hd)
            if causal:
                mask = torch.triu(torch.ones(T, T, device=x.device, dtype=torch.bool), 1)
                att = att.masked_fill(mask, float("-inf"))
            w = att.softmax(-1)
            y = (w @ v).transpose(1, 2).reshape(B, T, D)
        else:
            Bm, Tm, Dm = mem.shape
            k = self.k(mem).view(Bm, Tm, H, hd).transpose(1, 2)
            v = self.v(mem).view(Bm, Tm, H, hd).transpose(1, 2)
            att = q @ k.transpose(-1, -2) / math.sqrt(hd)
            w = att.softmax(-1)
            y = (w @ v).transpose(1, 2).reshape(B, T, D)
        return self.o(y), (w if need_w else None)


class Block(nn.Module):
    def __init__(self, d, h, residual=True):
        super().__init__()
        self.ln1 = nn.LayerNorm(d)
        self.attn = Attn(d, h)
        self.ln2 = nn.LayerNorm(d)
        self.mlp = nn.Sequential(nn.Linear(d, 4 * d), nn.GELU(), nn.Linear(4 * d, d))
        self.res = residual

    def forward(self, x, causal=True, need_w=False):
        a, w = self.attn(self.ln1(x), causal=causal, need_w=need_w)
        x = x + a if self.res else a
        m = self.mlp(self.ln2(x))
        x = x + m if self.res else m
        return x, w


class TinyLM(nn.Module):
    def __init__(self, vocab, d=64, h=4, layers=4, seq=128, residual=True):
        super().__init__()
        self.seq = seq
        self.emb = nn.Embedding(vocab, d)
        self.pos = nn.Embedding(seq, d)
        self.blocks = nn.ModuleList([Block(d, h, residual) for _ in range(layers)])
        self.ln = nn.LayerNorm(d)
        self.head = nn.Linear(d, vocab)
        self.d = d

    def forward(self, idx, need_w=False, need_hidden=False):
        B, T = idx.shape
        x = self.emb(idx) + self.pos(torch.arange(T, device=idx.device))[None]
        ws = []
        for b in self.blocks:
            x, w = b(x, causal=True, need_w=need_w)
            ws.append(w)
        h = self.ln(x)
        logits = self.head(h)
        if need_hidden and need_w:
            return logits, ws, h
        if need_hidden:
            return logits, h
        if need_w:
            return logits, ws
        return logits


class RecurrentBlock(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.ln1 = nn.LayerNorm(d)
        self.gru = nn.GRU(d, d, batch_first=True)
        self.ln2 = nn.LayerNorm(d)
        self.mlp = nn.Sequential(nn.Linear(d, 4 * d), nn.GELU(), nn.Linear(4 * d, d))

    def forward(self, x):
        h, _ = self.gru(self.ln1(x))
        x = x + h
        x = x + self.mlp(self.ln2(x))
        return x


class RecurrentLM(nn.Module):
    def __init__(self, vocab, d=64, layers=2, seq=160):
        super().__init__()
        self.seq = seq
        self.emb = nn.Embedding(vocab, d)
        self.pos = nn.Embedding(seq, d)
        self.blocks = nn.ModuleList([RecurrentBlock(d) for _ in range(layers)])
        self.ln = nn.LayerNorm(d)
        self.head = nn.Linear(d, vocab)
        self.d = d

    def forward(self, idx, need_hidden=False):
        B, T = idx.shape
        x = self.emb(idx) + self.pos(torch.arange(T, device=idx.device))[None]
        for b in self.blocks:
            x = b(x)
        h = self.ln(x)
        logits = self.head(h)
        return (logits, h) if need_hidden else logits


class SSMBlock(nn.Module):
    def __init__(self, d, state=16):
        super().__init__()
        self.d = d
        self.state = state
        self.dt = nn.Linear(d, d)
        self.b = nn.Linear(d, state)
        self.c = nn.Linear(d, state)
        self.dskip = nn.Parameter(torch.ones(d))
        self.out = nn.Linear(d, d)
        self.ln = nn.LayerNorm(d)

    def forward(self, x):
        x = self.ln(x)
        B, T, D = x.shape
        dt = F.softplus(self.dt(x))                # B,T,D
        a = torch.exp(-dt)                         # B,T,D
        bt = self.b(x)                             # B,T,S
        ct = self.c(x)                             # B,T,S
        h = torch.zeros(B, D, self.state, device=x.device)
        ys = []
        for t in range(T):
            h = a[:, t, :, None] * h + (1.0 - a[:, t, :, None]) * bt[:, t, None, :]
            ys.append((h * ct[:, t, None, :]).sum(-1))
        y = torch.stack(ys, 1)
        return self.out(y + self.dskip * x)


class SSMLM(nn.Module):
    def __init__(self, vocab, d=64, layers=2, seq=96, state=16):
        super().__init__()
        self.seq = seq
        self.emb = nn.Embedding(vocab, d)
        self.pos = nn.Embedding(seq, d)
        self.blocks = nn.ModuleList([SSMBlock(d, state) for _ in range(layers)])
        self.ln = nn.LayerNorm(d)
        self.head = nn.Linear(d, vocab)

    def forward(self, idx, need_hidden=False):
        B, T = idx.shape
        x = self.emb(idx) + self.pos(torch.arange(T, device=idx.device))[None]
        for b in self.blocks:
            x = b(x)
        h = self.ln(x)
        logits = self.head(h)
        return (logits, h) if need_hidden else logits


class WKVBlock(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.d = d
        self.k = nn.Linear(d, d)
        self.v = nn.Linear(d, d)
        self.r = nn.Linear(d, d)
        self.w = nn.Parameter(torch.zeros(d))
        self.u = nn.Parameter(torch.ones(d))
        self.out = nn.Linear(d, d)
        self.ln = nn.LayerNorm(d)

    def forward(self, x):
        x = self.ln(x)
        B, T, D = x.shape
        k = self.k(x)
        v = self.v(x)
        r = torch.sigmoid(self.r(x))
        decay = torch.exp(-torch.exp(self.w))
        s = torch.zeros(B, D, device=x.device)
        ys = []
        for t in range(T):
            kv = k[:, t] * v[:, t]
            s = decay * s + kv
            ys.append(r[:, t] * (s + self.u * kv))
        return self.out(torch.stack(ys, 1))


class WKVLM(nn.Module):
    def __init__(self, vocab, d=64, layers=2, seq=96):
        super().__init__()
        self.seq = seq
        self.emb = nn.Embedding(vocab, d)
        self.pos = nn.Embedding(seq, d)
        self.blocks = nn.ModuleList([WKVBlock(d) for _ in range(layers)])
        self.ln = nn.LayerNorm(d)
        self.head = nn.Linear(d, vocab)

    def forward(self, idx, need_hidden=False):
        B, T = idx.shape
        x = self.emb(idx) + self.pos(torch.arange(T, device=idx.device))[None]
        for b in self.blocks:
            x = b(x)
        h = self.ln(x)
        logits = self.head(h)
        return (logits, h) if need_hidden else logits


# ---------------------------------------------------------------------------
# Boucles
# ---------------------------------------------------------------------------

def train_lm(model, ids, steps=400, batch=32, seq=128, lr=3e-4, seed=42, clip=1.0, teacher=None, kd_alpha=0.5, kd_T=2.0):
    g = torch.Generator(device="cpu").manual_seed(seed)
    model.to(DEV).train()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    data = ids.to(DEV)
    losses = []
    t0 = time.perf_counter()
    for step in range(steps):
        ix = torch.randint(0, len(data) - seq - 1, (batch,), generator=g)
        x = torch.stack([data[i:i + seq] for i in ix])
        y = torch.stack([data[i + 1:i + seq + 1] for i in ix])
        logits = model(x)
        loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), y.reshape(-1))
        if teacher is not None:
            with torch.no_grad():
                tl = teacher(x)
            kd = F.kl_div(
                F.log_softmax(logits / kd_T, dim=-1).reshape(-1, logits.size(-1)),
                F.softmax(tl / kd_T, dim=-1).reshape(-1, tl.size(-1)),
                reduction="batchmean",
            ) * (kd_T ** 2)
            loss = (1.0 - kd_alpha) * loss + kd_alpha * kd
        opt.zero_grad(set_to_none=True)
        loss.backward()
        if clip:
            torch.nn.utils.clip_grad_norm_(model.parameters(), clip)
        opt.step()
        losses.append(float(loss.detach()))
    if DEV == "cuda":
        torch.cuda.synchronize()
    return {
        "pas": steps, "secondes": time.perf_counter() - t0,
        "perte_finale": sum(losses[-20:]) / min(20, len(losses)),
        "courbe": losses[:: max(1, steps // 10)],
        "parametres": sum(p.numel() for p in model.parameters()),
    }


@torch.no_grad()
def eval_lm(model, ids, tok, seq=128, batch=32):
    model.to(DEV).eval()
    data = ids.to(DEV)
    n = len(data) - 1
    total = 0.0
    nbytes = 0
    for s in range(0, n - seq + 1, seq):
        x = data[s:s + seq][None]
        y = data[s + 1:s + seq + 1]
        logits = model(x)
        loss = F.cross_entropy(logits[0].reshape(-1, logits.size(-1)), y, reduction="sum")
        total += float(loss)
        yt = y.tolist()
        if isinstance(tok, ByteTok):
            nbytes += len(yt)
        else:
            nbytes += tok.bytes_of_ids(yt)
    perte = total / max(1, sum(1 for _ in range(0, n - seq + 1, seq)) * seq)
    return {"nats": total, "octets": nbytes, "perte": perte, "bpc": (total / LN2) / max(1, nbytes)}


# ---------------------------------------------------------------------------
# QA monde (plancher LA5/LA6)
# ---------------------------------------------------------------------------

@torch.no_grad()
def qa_accuracy(model, tok, items, seq=128):
    model.to(DEV).eval()
    ok = 0
    ranks = []
    for it in items:
        prompt = f"Question : {it['question']}\nFiche : {it['fiche']}\nRéponse : "
        ids = tok.encode(prompt)
        if len(ids) > seq:
            ids = ids[-seq:]
        x = torch.tensor(ids, device=DEV)[None]
        target_ids = tok.encode(it["reponse"])
        if not target_ids:
            continue
        target = target_ids[0]
        logits = model(x)
        z = logits[0, -1]
        rank = int((z > z[target]).sum())
        ok += int(rank == 0)
        ranks.append(rank)
    return {"n": len(items), "justes": ok, "taux": ok / max(1, len(items)), "rang_moyen": sum(ranks) / max(1, len(ranks))}


# ---------------------------------------------------------------------------
# Faits de session (LA5/LA6)
# ---------------------------------------------------------------------------

SUJETS = ["Varen", "Mira", "Trel", "Ossa", "Brin", "Kelm", "Sira", "Tavo"]
CAPITALES = ["Neris", "Ostal", "Brume", "Calde", "Veyra", "Sorel", "Tirn", "Aunis"]
ATTRIBUTS = ["capitale", "fleuve", "langue", "monnaie", "roi"]


def session_facts(seed=42):
    """8 sujets x 5 reponses pour LA5 ; 8 sujets x 5 attributs pour LA6."""
    rng = random.Random(seed)
    faits = []
    for si, s in enumerate(SUJETS):
        ans = CAPITALES[:]
        rng.shuffle(ans)
        for k, a in enumerate(ans[:5]):
            faits.append({
                "sujet": s, "attribut": "capitale", "reponse": a,
                "texte": f"Le royaume de {s} a pour capitale {a}.",
                "question": f"Quelle est la capitale de {s} ?",
                "rang": k,
            })
    return faits


def holdout_facts(seed=42):
    """Les 3 capitales par sujet NON utilisees dans session_facts : plancher dans la porte."""
    rng = random.Random(seed)
    faits = []
    for s in SUJETS:
        ans = CAPITALES[:]
        rng.shuffle(ans)
        for k, a in enumerate(ans[5:], start=5):
            faits.append({
                "sujet": s, "attribut": "capitale", "reponse": a,
                "texte": f"Le royaume de {s} a pour capitale {a}.",
                "question": f"Quelle est la capitale de {s} ?",
                "rang": k,
            })
    return faits


def fait_session_multi(seed=42):
    """8 sujets x 5 attributs distincts, pour LA6."""
    rng = random.Random(seed)
    faits = []
    for s in SUJETS:
        ans = CAPITALES[:]
        rng.shuffle(ans)
        for k, attr in enumerate(ATTRIBUTS):
            faits.append({
                "sujet": s, "attribut": attr, "reponse": ans[k],
                "texte": f"Le royaume de {s} a pour {attr} {ans[k]}.",
                "question": f"Quel est le {attr} de {s} ?",
            })
    return faits


# ---------------------------------------------------------------------------
# Sessions de reference (LA3, T15)
# ---------------------------------------------------------------------------

NOMS_M = ["Tom", "Nils", "Kel", "Tavo", "Varen", "Sorel"]
NOMS_F = ["Léa", "Mira", "Sila", "Veyra", "Aunis", "Brume"]
ACTIONS = [
    "regarde la lune", "tient une lampe", "ouvre la porte", "écrit une lettre",
    "cherche le livre", "écoute la pluie", "porte un chapeau", "trouve la clé",
    "lit le carnet", "suit le chemin", "garde le secret", "ferme la fenêtre",
]


def coref_sessions(seed=42, n=2600):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        m = rng.random() < 0.5
        n1 = rng.choice(NOMS_M if m else NOMS_F)
        same = rng.random() < 0.5
        n2 = rng.choice(NOMS_M if (m and same) else (NOMS_F if (not m and same) else (NOMS_F if m else NOMS_M)))
        if n2 == n1:
            n2 = rng.choice([x for x in (NOMS_M if m else NOMS_F) if x != n1])
        verb = "parle à" if rng.random() < 0.5 else "est avec"
        act = rng.choice(ACTIONS)
        pron = "Il" if m else "Elle"
        texte = f"{n1} {verb} {n2}. {pron} {act}."
        question = f"Qui {act} ?"
        out.append({
            "texte": texte, "question": question, "reponse": n1,
            "facile": (not same), "n1": n1, "n2": n2, "action": act,
            "genre": "m" if m else "f",
        })
    # 2000 train / 600 test, prologue et test disjoints par tete de liste
    return out[:2000], out[2000:2600]


# ---------------------------------------------------------------------------
# Tache de rappel cle->valeur (SSM / WKV / segment)
# ---------------------------------------------------------------------------

NKEY = 16
NVALUE = 16
BOS, EOS, QMARK, AMARK, FILL = 0, 1, 2, 3, 4
KID = 5
VID = KID + NKEY
VOCAB_RECALL = VID + NVALUE


def recall_sequence(key, val, dist, rng):
    seq = [BOS, KID + key, VID + val]
    seq += [FILL] * dist
    seq += [QMARK, KID + key, AMARK]
    target = VID + val
    return seq, target


def recall_batch(batch, dist, seed=42, keys=range(NKEY), vals=range(NVALUE)):
    rng = random.Random(seed + dist)
    seqs = []
    tgts = []
    for _ in range(batch):
        k = rng.choice(list(keys))
        v = rng.choice(list(vals))
        s, t = recall_sequence(k, v, dist, rng)
        seqs.append(s)
        tgts.append(t)
    return torch.tensor(seqs, dtype=torch.long), torch.tensor(tgts, dtype=torch.long)


# ---------------------------------------------------------------------------
# Score des noms (LA3 / T15)
# ---------------------------------------------------------------------------

@torch.no_grad()
def score_names(model, tok, sessions, names, seq=160, batch=48):
    """Exactitude du nom complet : log-vraisemblance teacher-forced de chaque nom candidat."""
    model.eval()
    name_ids = {n: tok.encode(n) for n in names}
    rows = []
    for s in sessions:
        p = f"{s['texte']} {s['question']} "
        pids = tok.encode(p)
        if len(pids) > seq - 12:
            pids = pids[-(seq - 12):]
        for n in names:
            nid = name_ids[n]
            rows.append((s, n, pids + nid[:-1], nid, len(pids)))
    scores = {}
    for i in range(0, len(rows), batch):
        chunk = rows[i:i + batch]
        maxlen = max(len(r[2]) for r in chunk)
        x = torch.zeros(len(chunk), maxlen, dtype=torch.long, device=DEV)
        for j, r in enumerate(chunk):
            x[j, :len(r[2])] = torch.tensor(r[2], device=DEV)
        logits = model(x)
        for j, (s, n, ids, nid, plen) in enumerate(chunk):
            lp = 0.0
            for t, tokn in enumerate(nid):
                lp += float(torch.log_softmax(logits[j, plen - 1 + t], -1)[tokn])
            scores[(id(s), n)] = lp
    ok = 0
    per = []
    for s in sessions:
        best = max(names, key=lambda n: scores[(id(s), n)])
        per.append({"attendu": s["reponse"], "choisi": best, "ok": best == s["reponse"]})
        ok += int(best == s["reponse"])
    return {"n": len(sessions), "justes": ok, "taux": ok / max(1, len(sessions)), "exemples": per[:5]}


# ---------------------------------------------------------------------------
# Ecriture de resultat
# ---------------------------------------------------------------------------

def result_shell(test_id: str, titre: str, juge: dict, hypothese: str, extra=None):
    return {
        "schema": "numenia.s37.test/1",
        "test": test_id,
        "titre": titre,
        "quand": now(),
        "hypothese": hypothese,
        "juge_pose_avant": juge,
        "sandbox": f"data/lab/s37/tests/{test_id.lower()}",
        "graines": [],
        "corpus": {},
        "plancher_1418": None,
        "mesures": {},
        "verdict": None,
        "raison": None,
        "origines": {},
        "limites": [],
        **(extra or {}),
    }
