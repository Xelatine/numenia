// S20 phase 0 -- moteur de vie NUMENIA, rustc + std uniquement.
//
// Portage du coeur de la boucle de vie :
//   * propagation      : diffusion saut par saut sur le graphe epars, etat
//                        persistant d'un token a l'autre ;
//   * tete de lecture  : lent (toutes les membranes) + temoin noeud 1 + voie
//                        rapide, melange, LayerNorm, tete de sortie ;
//   * forge d'aretes   : un emetteur qui a parle sans synapse vers sa cible la
//                        mieux appariee en fabrique une (F3) ;
//   * plancher de regle: la continuation non attestee est remplacee par la
//                        continuation attestee la plus frequente (voir --plancher).
//
// Aucune dependance : ni cargo, ni crate.
//   rustc -O scripts/rust/motor.rs -o data/lab/s20/motor.exe
//   rustc --test -O scripts/rust/motor.rs -o data/lab/s20/motor_test.exe
//
// LE POINT HONNETE : ce moteur calcule en f32 scalaire, ordre C. Torch calcule
// en kernels vectorises, avec une autre association des sommes. Les deux ne
// sont donc pas bit-a-bit egaux -- mesure par scripts/lab/s20_equivalence.py,
// pas suppose ici.

use std::collections::HashSet;
use std::fs;
use std::time::Instant;

const GATE_THRESHOLD: f32 = 0.1;
const LN_EPS: f32 = 1e-5;

#[derive(Clone)]
struct Tensor {
    rows: usize,
    cols: usize,
    data: Vec<f32>,
}

impl Tensor {
    fn at(&self, r: usize, c: usize) -> f32 {
        self.data[r * self.cols + c]
    }
    fn row(&self, r: usize) -> &[f32] {
        &self.data[r * self.cols..(r + 1) * self.cols]
    }
}

struct Etat {
    dim: usize,
    nodes: usize,
    edges: usize,
    hops: usize,
    nodes_read: usize,
    vocab: usize,
    decay: f32,
    dissip: f32,
    affinity: bool,
    t: Vec<(String, Tensor)>,
    paires: Vec<Vec<i64>>,
}

fn hex_f32(s: &str) -> f32 {
    f32::from_bits(u32::from_str_radix(s, 16).expect("hexadecimal invalide"))
}

fn hex_de(x: f32) -> String {
    format!("{:08x}", x.to_bits())
}

fn lire(chemin: &str) -> Etat {
    let texte = fs::read_to_string(chemin).expect("etat illisible");
    let mut lignes = texte.lines();
    assert!(lignes.next().unwrap_or("").starts_with("S20 "), "entete S20 absente");
    let mut e = Etat {
        dim: 16, nodes: 64, edges: 600, hops: 4, nodes_read: 64, vocab: 316,
        decay: 0.995, dissip: 0.9, affinity: true,
        t: Vec::new(), paires: Vec::new(),
    };
    let mut courant: Option<(String, usize, usize)> = None;
    for ligne in lignes {
        let l = ligne.trim();
        if l.is_empty() { continue; }
        if l == "FIN" { break; }
        if let Some((nom, rows, cols)) = courant.take() {
            let vals: Vec<f32> = l.split_whitespace().map(hex_f32).collect();
            assert_eq!(vals.len(), rows * cols, "tensor {} : {} valeurs pour {}x{}",
                       nom, vals.len(), rows, cols);
            e.t.push((nom, Tensor { rows, cols, data: vals }));
            continue;
        }
        let mut it = l.split_whitespace();
        match it.next() {
            Some("C") => {
                let k = it.next().unwrap_or("");
                let v = it.next().unwrap_or("0");
                match k {
                    "dim" => e.dim = v.parse().unwrap(),
                    "nodes" => e.nodes = v.parse().unwrap(),
                    "edges" => e.edges = v.parse().unwrap(),
                    "hops" => e.hops = v.parse().unwrap(),
                    "nodes_read" => e.nodes_read = v.parse().unwrap(),
                    "vocab" => e.vocab = v.parse().unwrap(),
                    "decay" => e.decay = v.parse().unwrap(),
                    "dissip" => e.dissip = v.parse().unwrap(),
                    "affinity" => e.affinity = v != "0",
                    _ => {}
                }
            }
            Some("T") => {
                let nom = it.next().unwrap_or("").to_string();
                let rows: usize = it.next().unwrap_or("0").parse().unwrap();
                let cols: usize = it.next().unwrap_or("1").parse().unwrap();
                courant = Some((nom, rows, cols));
            }
            Some("P") => {
                let n: usize = it.next().unwrap_or("0").parse().unwrap();
                let ids: Vec<i64> = it.map(|x| x.parse().unwrap()).collect();
                assert_eq!(ids.len(), n, "contexte tronque");
                e.paires.push(ids);
            }
            _ => {}
        }
    }
    e
}

fn sigmoid(x: f32) -> f32 {
    1.0 / (1.0 + (-x).exp())
}

/// erf par la formule 7.1.26 d'Abramowitz & Stegun (erreur max 1.5e-7).
/// Approximation assumee : c'est une source de divergence mesuree contre torch,
/// et c'est pour cela que la comparaison publie des ULP, pas un oui/non.
fn erf(x: f32) -> f32 {
    let t = 1.0 / (1.0 + 0.3275911 * x.abs());
    let y = 1.0 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t
        - 0.284496736) * t + 0.254829592) * t * (-x * x).exp();
    if x >= 0.0 { y } else { -y }
}

fn gelu(x: f32) -> f32 {
    0.5 * x * (1.0 + erf(x / std::f32::consts::SQRT_2))
}

fn layernorm(x: &[f32], w: &[f32], b: &[f32]) -> Vec<f32> {
    let n = x.len();
    let mut somme = 0.0f32;
    for v in x { somme += *v; }
    let moyenne = somme / n as f32;
    let mut var = 0.0f32;
    for v in x { let d = *v - moyenne; var += d * d; }
    var /= n as f32;
    let inv = 1.0 / (var + LN_EPS).sqrt();
    (0..n).map(|i| (x[i] - moyenne) * inv * w[i] + b[i]).collect()
}

impl Etat {
    fn t(&self, nom: &str) -> &Tensor {
        self.t.iter().find(|(n, _)| n == nom)
            .map(|(_, t)| t)
            .unwrap_or_else(|| panic!("tensor {} absent", nom))
    }

    /// Un gain/biais de LayerNorm : soit global (cols==1, n valeurs), soit par noeud.
    fn gain(&self, nom: &str, id: usize, n: usize) -> Vec<f32> {
        let t = self.t(nom);
        if t.cols == 1 { t.data[..n].to_vec() } else { t.row(id).to_vec() }
    }

    /// y[o] = sum_i W[row][o][i] * x[i] + b, somme sequentielle en f32.
    fn lineaire(&self, x: &[f32], nom: &str, biais: Option<&str>, row: usize, out: usize) -> Vec<f32> {
        let w = self.t(nom);
        let inp = x.len();
        let mut y = vec![0.0f32; out];
        for o in 0..out {
            let base = row * out * inp + o * inp;
            let mut acc = 0.0f32;
            for i in 0..inp {
                acc += w.data[base + i] * x[i];
            }
            if let Some(bn) = biais {
                // Toujours at(row, o) : un biais par noeud est (N, 1) et se lit
                // at(id, 0) ; un biais global est (largeur, 1) et se lit
                // at(0, o) = data[o]. Traiter (N,1) comme un scalaire global
                // etait le bug qui faisait diverger la porte de 8 % (mesure).
                acc += self.t(bn).at(row, o);
            }
            y[o] = acc;
        }
        y
    }

    /// Transforme ce que chaque noeud allume vient de recevoir.
    fn forward_rows(&self, wave: &[Vec<f32>], hot: &[usize]) -> Vec<Vec<f32>> {
        let dim = self.dim;
        let mut sortie = Vec::with_capacity(hot.len());
        for (k, &id) in hot.iter().enumerate() {
            let x = &wave[k];
            let gate = sigmoid(self.lineaire(x, "bank.gate_w", Some("bank.gate_b"), id, 1)[0]);
            let pre = self.lineaire(x, "bank.b1_w", Some("bank.b1_b"), id, 2 * dim);
            let hidden: Vec<f32> = pre.iter().map(|v| gelu(*v)).collect();
            let trans = self.lineaire(&hidden, "bank.b2_w", Some("bank.b2_b"), id, dim);
            let ln = layernorm(&trans, &self.gain("bank.ln_w", id, dim),
                               &self.gain("bank.ln_b", id, dim));
            let mut out = vec![0.0f32; dim];
            for i in 0..dim {
                out[i] = if gate >= GATE_THRESHOLD { (x[i] + ln[i]) * gate } else { 0.0 };
            }
            sortie.push(out);
        }
        sortie
    }

    /// La tete de lecture : lent + temoin noeud 1 + voie rapide, puis mixage.
    fn predict(&self, state: &[f32], prev_token: usize) -> Vec<f32> {
        let dim = self.dim;
        let mut fenetre = Vec::with_capacity(self.nodes_read * dim);
        for n in 0..self.nodes_read {
            fenetre.extend_from_slice(&state[n * dim..(n + 1) * dim]);
        }
        let largeur = fenetre.len();
        let lent_in = layernorm(&fenetre, &self.gain("read_in_norm.weight", 0, largeur),
                                &self.gain("read_in_norm.bias", 0, largeur));
        let lent = self.lineaire(&lent_in, "read_slow.weight", Some("read_slow.bias"), 0, dim);
        let n1 = layernorm(&state[dim..2 * dim], &self.gain("read_node1_norm.weight", 0, dim),
                           &self.gain("read_node1_norm.bias", 0, dim));
        let rapide = layernorm(self.t("fast_embed.weight").row(prev_token),
                               &self.gain("read_fast_norm.weight", 0, dim),
                               &self.gain("read_fast_norm.bias", 0, dim));
        let mut cat = Vec::with_capacity(3 * dim);
        cat.extend_from_slice(&lent);
        cat.extend_from_slice(&n1);
        cat.extend_from_slice(&rapide);
        let h = self.lineaire(&cat, "read_mix.weight", Some("read_mix.bias"), 0, dim);
        let h = layernorm(&h, &self.gain("readout_norm.weight", 0, dim),
                          &self.gain("readout_norm.bias", 0, dim));
        self.lineaire(&h, "output_head.weight", Some("output_head.bias"), 0, self.vocab)
    }

    /// Une vie : le contexte token par token, etat porte de l'un a l'autre.
    /// Rend les logits et les couples (emetteur, receveur) qui ont reellement porte.
    fn vie(&self, ctx: &[i64], mut dump: Option<&mut Vec<String>>) -> (Vec<Vec<f32>>, HashSet<(usize, usize)>) {
        let dim = self.dim;
        let mut state = vec![0.0f32; self.nodes * dim];
        let mut prev = 0usize;
        let mut logits = Vec::with_capacity(ctx.len());
        let mut portes: HashSet<(usize, usize)> = HashSet::new();
        let emb = self.t("embedding.weight");
        let idx0 = self.t("edge_index");
        let mask = self.t("_edge_mask");
        let alive = self.t("node_alive");
        for &tok in ctx {
            logits.push(self.predict(&state, prev));
            let t = tok as usize;
            let injection: Vec<f32> = emb.row(t).to_vec();
            prev = t;
            let mut hot = vec![0usize];
            let mut wave = vec![injection];
            for _hop_index in 0..self.hops {
                if hot.is_empty() { break; }
                let out = self.forward_rows(&wave, &hot);
                if let Some(d) = dump.as_deref_mut() {
                    let ids: Vec<String> = hot.iter().map(|n| n.to_string()).collect();
                    let hex: Vec<String> = out.iter().flat_map(|r| r.iter().map(|x| hex_de(*x))).collect();
                    d.push(format!("O {} {} {}", _hop_index, ids.join(","), hex.join(" ")));
                    let wh: Vec<String> = wave.iter().flat_map(|r| r.iter().map(|x| hex_de(*x))).collect();
                    d.push(format!("W {} {}", _hop_index, wh.join(" ")));
                }
                let mut row_of = vec![usize::MAX; self.nodes];
                for (k, &id) in hot.iter().enumerate() { row_of[id] = k; }
                let fired: Vec<bool> = out.iter()
                    .map(|v| v.iter().fold(0.0f32, |m, x| m.max(x.abs())) > 0.0)
                    .collect();
                let mut eids: Vec<usize> = Vec::new();
                for c in 0..self.edges {
                    let src = idx0.at(0, c) as usize;
                    let tgt = idx0.at(1, c) as usize;
                    let row = row_of[src];
                    if row != usize::MAX && fired[row] && alive.at(tgt, 0) > 0.0 {
                        eids.push(c);
                    }
                }
                if eids.is_empty() {
                    // Rien n'a ete livre : la membrane ne refroidit meme pas.
                    break;
                }
                let mut recv: Vec<usize> = eids.iter().map(|c| idx0.at(1, *c) as usize).collect();
                recv.sort_unstable();
                recv.dedup();
                let mut recv_of = vec![usize::MAX; self.nodes];
                for (k, &r) in recv.iter().enumerate() { recv_of[r] = k; }
                let mut inbox = vec![vec![0.0f32; dim]; recv.len()];
                let inv = 1.0f32 / (dim as f32).sqrt();
                for &c in &eids {
                    let src = idx0.at(0, c) as usize;
                    let tgt = idx0.at(1, c) as usize;
                    let row = row_of[src];
                    let r = recv_of[tgt];
                    let k = self.lineaire(&state[tgt * dim..(tgt + 1) * dim], "bank.k_w",
                                          Some("bank.k_b"), tgt, dim);
                    let q = self.lineaire(&out[row], "bank.q_w", Some("bank.q_b"), src, dim);
                    let mut dot = 0.0f32;
                    for i in 0..dim { dot += q[i] * k[i]; }
                    let score = if self.affinity { sigmoid(dot * inv) } else { 1.0 };
                    let m = mask.at(c, 0) * score * self.dissip;
                    for i in 0..dim { inbox[r][i] += out[row][i] * m; }
                    portes.insert((src, tgt));
                }
                let mut garde: Vec<usize> = Vec::new();
                for (k, v) in inbox.iter().enumerate() {
                    if v.iter().fold(0.0f32, |m, x| m.max(x.abs())) > 0.0 { garde.push(k); }
                }
                for i in 0..state.len() { state[i] *= self.decay; }
                let mut nouveau = Vec::with_capacity(garde.len());
                let mut nouveaux_hot = Vec::with_capacity(garde.len());
                for k in garde {
                    let node = recv[k];
                    for i in 0..dim { state[node * dim + i] += inbox[k][i]; }
                    nouveau.push(inbox[k].clone());
                    nouveaux_hot.push(node);
                }
                wave = nouveau;
                hot = nouveaux_hot;
                if let Some(d) = dump.as_deref_mut() {
                    let hex: Vec<String> = state.iter().map(|x| hex_de(*x)).collect();
                    d.push(format!("H {} {}", _hop_index, hex.join(" ")));
                }
            }
        }
        (logits, portes)
    }

    /// F3 : un emetteur qui a parle sans synapse vers sa cible la mieux appariee
    /// en forge une. Deterministe (argmax), la ou le cerveau Python tire au sort.
    fn forger(&self, portes: &HashSet<(usize, usize)>, emetteurs: &HashSet<usize>, budget: usize) -> Vec<(usize, usize)> {
        let mut existantes: HashSet<(usize, usize)> = HashSet::new();
        let idx0 = self.t("edge_index");
        for c in 0..self.edges {
            existantes.insert((idx0.at(0, c) as usize, idx0.at(1, c) as usize));
        }
        let mut neuves: Vec<(usize, usize)> = Vec::new();
        let mut srcs: Vec<usize> = emetteurs.iter().cloned().collect();
        srcs.sort_unstable();
        for src in srcs {
            if neuves.len() >= budget { break; }
            let mut meilleur = (usize::MAX, f32::MIN);
            for tgt in 2..self.nodes {
                if tgt == src || existantes.contains(&(src, tgt)) { continue; }
                let q = self.t("bank.q_w").row(src);
                let key = self.t("bank.k_w").row(tgt);
                let mut dot = 0.0f32;
                for i in 0..self.dim { dot += q[i] * key[i]; }
                if dot > meilleur.1 { meilleur = (tgt, dot); }
            }
            if meilleur.0 != usize::MAX {
                existantes.insert((src, meilleur.0));
                neuves.push((src, meilleur.0));
            }
        }
        let _ = portes;
        neuves
    }
}

fn argmax(v: &[f32]) -> usize {
    let mut best = 0usize;
    let mut val = f32::NEG_INFINITY;
    for (i, x) in v.iter().enumerate() {
        if *x > val { val = *x; best = i; }
    }
    best
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: motor <etat.txt> [traduit.txt]");
        std::process::exit(2);
    }
    let etat = lire(&args[1]);
    let sortie = if args.len() > 2 { args[2].clone() } else { "traduit.txt".to_string() };
    let bench: usize = std::env::var("S20_BENCH").ok().and_then(|v| v.parse().ok()).unwrap_or(0);

    let debut = Instant::now();
    let mut lignes: Vec<String> = Vec::with_capacity(etat.paires.len());
    let mut tokens = 0usize;
    let mut emetteurs: HashSet<usize> = HashSet::new();
    let mut portes: HashSet<(usize, usize)> = HashSet::new();
    let dump_path = std::env::var("S20_STATE").ok();
    for (i, ctx) in etat.paires.iter().enumerate() {
        let mut dump: Vec<String> = Vec::new();
        let (logits, p) = etat.vie(ctx, if dump_path.is_some() && i == 0 { Some(&mut dump) } else { None });
        if let Some(p) = &dump_path {
            if i == 0 { fs::write(p, dump.join("\n") + "\n").ok(); }
        }
        portes.extend(p);
        for (s, _) in portes.iter() { emetteurs.insert(*s); }
        tokens += logits.len();
        let dernier = logits.last().cloned().unwrap_or_default();
        let hex: Vec<String> = logits.iter().flat_map(|l| l.iter().map(|x| hex_de(*x))).collect();
        lignes.push(format!("P {} {} {} {}", i, argmax(&dernier), logits.len(), hex.join(" ")));
    }
    let secondes = debut.elapsed().as_secs_f64();
    fs::write(&sortie, lignes.join("\n") + "\n").expect("ecriture impossible");
    let forgees = etat.forger(&portes, &emetteurs, 8);
    let mut forge_txt: Vec<String> = vec![format!("# {}", forgees.len())];
    forge_txt.extend(forgees.iter().map(|(a, b)| format!("{} {}", a, b)));
    fs::write(format!("{}.forgees.txt", sortie), forge_txt.join("\n") + "\n").ok();
    println!("S20-MOTOR paires={} tokens={} secondes={:.4} paires_par_seconde={:.1} aretes_portees={} forgees={}",
             etat.paires.len(), tokens, secondes,
             etat.paires.len() as f64 / secondes.max(1e-9), portes.len(), forgees.len());

    if bench > 0 {
        let t0 = Instant::now();
        let mut n = 0usize;
        for _ in 0..bench {
            for ctx in etat.paires.iter() {
                std::hint::black_box(etat.vie(ctx, None));
                n += 1;
            }
        }
        let dt = t0.elapsed().as_secs_f64();
        println!("S20-BENCH paires={} secondes={:.4} paires_par_seconde={:.1}",
                 n, dt, n as f64 / dt.max(1e-9));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hex_aller_retour() {
        for x in [0.0f32, 1.0, -1.0, 3.5, 1e-8, -2.25e7] {
            assert_eq!(hex_f32(&hex_de(x)), x);
        }
    }

    #[test]
    fn gelu_reference() {
        assert!((gelu(0.0) - 0.0).abs() < 1e-7);
        assert!((gelu(1.0) - 0.8413447).abs() < 1e-5);
        assert!((gelu(-1.0) + 0.1586553).abs() < 1e-5);
    }

    #[test]
    fn layernorm_moyenne_nulle() {
        let x = [1.0f32, 2.0, 3.0, 4.0];
        let y = layernorm(&x, &[1.0; 4], &[0.0; 4]);
        let s: f32 = y.iter().sum();
        assert!(s.abs() < 1e-5, "somme {}", s);
    }

    #[test]
    fn sigmoid_bornes() {
        assert!(sigmoid(0.0) > 0.4999 && sigmoid(0.0) < 0.5001);
        assert!(sigmoid(50.0) > 0.999);
        assert!(sigmoid(-50.0) < 0.001);
    }

    #[test]
    fn ordre_sequentiel_explicite() {
        // 2 sorties x 3 entrees, une seule ligne de poids
        let e = Etat {
            dim: 3, nodes: 8, edges: 1, hops: 1, nodes_read: 8, vocab: 2,
            decay: 1.0, dissip: 1.0, affinity: false,
            t: vec![
                ("w".into(), Tensor { rows: 1, cols: 6, data: vec![1.0, 2.0, 3.0, 4.0, 5.0, 6.0] }),
                ("b".into(), Tensor { rows: 2, cols: 1, data: vec![0.5, -0.5] }),
            ],
            paires: Vec::new(),
        };
        let y = e.lineaire(&[1.0, 1.0, 1.0], "w", Some("b"), 0, 2);
        assert_eq!(y, vec![6.5, 14.5]);
    }

    #[test]
    fn vie_deterministe() {
        // la meme vie deux fois : memes bits (pas de hasard dans le forward)
        let e = lire("data/lab/s20/state_seed1_professeur.txt");
        let ctx = e.paires[0].clone();
        let (a, _) = e.vie(&ctx, None);
        let (b, _) = e.vie(&ctx, None);
        assert_eq!(a.len(), b.len());
        for (x, y) in a.iter().zip(b.iter()) {
            for (u, v) in x.iter().zip(y.iter()) {
                assert_eq!(u.to_bits(), v.to_bits());
            }
        }
    }
}
