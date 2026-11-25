#!/usr/bin/env python3
"""S11 -- la page du chat : un vrai site, une seule page, zero dependance.

Le panneau existant sert a *mesurer* (top-3, entropie, banc). Ce fichier sert a
*parler* : une page de conversation, avec des bulles, un champ, un bouton, et
sous chaque reponse les trois temps mesures et la fenetre de contexte reellement
portee. Rien d'exterieur : pas de CDN, pas de police distante, pas d'image.

Servie par ``scripts/webchat.py`` (route ``GET /chat-numenia``), qui parle au
cerveau traduit a travers ``/api/lab/s8/dialogue``. Si le module de generation
n'est pas disponible, la page le dit au lieu de faire semblant.
"""

CHAT_PAGE = r"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Numenia — chat</title>
<style>
  :root{
    --fond:#080a0d; --carte:#101419; --carte2:#151b22; --bord:#232c36;
    --texte:#e8edf3; --doux:#8b96a3; --accent:#6ee7a8; --accent2:#58a6ff;
    --moi:#1b2a3a; --lui:#141b22; --alerte:#ff8b7a;
  }
  *{box-sizing:border-box}
  html,body{height:100%}
  body{
    margin:0; background:radial-gradient(1200px 700px at 20% -10%, #12202b 0%, var(--fond) 55%);
    color:var(--texte); font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
    display:flex; flex-direction:column;
  }
  header{
    border-bottom:1px solid var(--bord); background:rgba(8,10,13,.85);
    backdrop-filter:blur(8px); position:sticky; top:0; z-index:5;
  }
  .bar{max-width:920px; margin:0 auto; padding:14px 18px; display:flex; gap:14px; align-items:center; flex-wrap:wrap}
  .mark{
    width:34px; height:34px; border-radius:50%; flex:0 0 auto;
    background:conic-gradient(from 210deg, #6ee7a8, #58a6ff, #a78bfa, #6ee7a8);
    box-shadow:0 0 18px rgba(110,231,168,.35);
  }
  h1{font-size:17px; margin:0; letter-spacing:.2px}
  .sub{font-size:12px; color:var(--doux); margin-top:2px}
  .pousse{margin-left:auto}
  select,button,input,textarea{font:inherit; color:var(--texte)}
  select{
    background:var(--carte2); border:1px solid var(--bord); border-radius:9px;
    padding:7px 10px;
  }
  .ghost{
    background:transparent; border:1px solid var(--bord); border-radius:9px;
    padding:7px 12px; color:var(--doux); cursor:pointer;
  }
  .ghost:hover{color:var(--texte); border-color:#39485a}
  main{flex:1; overflow-y:auto; scroll-behavior:smooth}
  .fil{max-width:920px; margin:0 auto; padding:22px 18px 10px}
  .tour{display:flex; gap:10px; margin:0 0 16px; align-items:flex-end}
  .tour.moi{justify-content:flex-end}
  .bulle{
    max-width:min(78%, 660px); padding:11px 14px; border-radius:15px;
    border:1px solid var(--bord); background:var(--lui); white-space:pre-wrap;
    overflow-wrap:anywhere;
  }
  .tour.moi .bulle{background:var(--moi); border-color:#27405a; border-bottom-right-radius:5px}
  .tour.lui .bulle{border-bottom-left-radius:5px}
  .meta{
    font-size:11px; color:var(--doux); margin-top:7px; display:flex; gap:10px;
    flex-wrap:wrap; align-items:center; font-variant-numeric:tabular-nums;
  }
  .meta b{color:#a9b6c4; font-weight:600}
  .pastille{
    border:1px solid var(--bord); border-radius:999px; padding:1px 7px; font-size:10.5px;
  }
  .ok{color:var(--accent); border-color:#245c40}
  .moyen{color:#f0c674; border-color:#5a4a22}
  .lent{color:var(--alerte); border-color:#5c2f2a}
  .vide{
    max-width:920px; margin:8vh auto 0; padding:0 18px; text-align:center; color:var(--doux);
  }
  .vide h2{color:var(--texte); font-size:19px; margin:0 0 8px}
  .chips{display:flex; gap:8px; justify-content:center; flex-wrap:wrap; margin-top:18px}
  .chip{
    background:var(--carte); border:1px solid var(--bord); border-radius:999px;
    padding:7px 13px; font-size:13px; cursor:pointer; color:#c6d2de;
  }
  .chip:hover{border-color:#3b4a5c; color:#fff}
  footer{border-top:1px solid var(--bord); background:rgba(8,10,13,.9); position:sticky; bottom:0}
  .saisie{max-width:920px; margin:0 auto; padding:12px 18px 8px; display:flex; gap:10px; align-items:flex-end}
  textarea{
    flex:1; resize:none; min-height:46px; max-height:140px; padding:12px 13px;
    background:var(--carte); border:1px solid var(--bord); border-radius:13px; outline:none;
  }
  textarea:focus{border-color:#3b4a5c}
  .envoi{
    border:0; border-radius:13px; padding:12px 18px; cursor:pointer; font-weight:600;
    background:linear-gradient(180deg,#7ff0b6,#4fd08c); color:#062015;
  }
  .envoi[disabled]{opacity:.45; cursor:default}
  .note{max-width:920px; margin:0 auto; padding:0 18px 10px; font-size:11px; color:#6f7b88}
  .erreur{color:var(--alerte); font-size:12px; margin-top:6px}
  @media (max-width:600px){
    .bulle{max-width:88%}
    .sub{display:none}
  }
</style>
</head>
<body>
<header>
  <div class="bar">
    <div class="mark" aria-hidden="true"></div>
    <div>
      <h1>Numenia</h1>
      <div class="sub">cerveau vivant local — aucun modèle externe, aucun réseau</div>
    </div>
    <div class="pousse"></div>
    <select id="tag" aria-label="Interlocuteur">
      <option value="trad_D" selected>traduit D — cerveau (KL 0,26)</option>
      <option value="trad_A">traduit A — dense A (KL 0,45)</option>
      <option value="trad_B">traduit B — dense B (KL 0,44)</option>
      <option value="trad_Q">traduit Q — savoir Qwen (KL 0,80)</option>
      <option value="trad_Q64">traduit Q64 — Qwen, 64 nœuds (top-3 40 %)</option>
      <option value="trad_S15">traduit S15 — conversation, 316 mots (Q→R)</option>
    </select>
    <button class="ghost" id="reset" type="button">Nouveau</button>
  </div>
</header>

<main id="fil">
  <section class="vide" id="vide">
    <h2>Parle-lui.</h2>
    <p>Il connaît 312 mots, il répond dix tokens à la fois, et il n'a jamais appris à dialoguer —
    seulement à continuer un texte. Ce site rend visible les deux : ce qu'il sait dire, et le temps que ça coûte.</p>
    <div class="chips">
      <div class="chip">le chat dort</div>
      <div class="chip">il y a neuf</div>
      <div class="chip">la fille regarde la lune</div>
      <div class="chip">pourquoi le renard court ?</div>
    </div>
  </section>
</main>

<footer>
  <form class="saisie" id="form">
    <textarea id="msg" rows="1" placeholder="Écris un début de phrase… (Entrée pour envoyer)" autocomplete="off"></textarea>
    <button class="envoi" id="envoyer" type="submit">Envoyer</button>
  </form>
  <div class="note" id="note">Temps affichés : chargement du traduit, lecture + génération, total. Contexte : tokens de la conversation réellement portés (fenêtre 8).</div>
</footer>

<script>
(function(){
  var fil = document.getElementById('fil');
  var vide = document.getElementById('vide');
  var form = document.getElementById('form');
  var champ = document.getElementById('msg');
  var bouton = document.getElementById('envoyer');
  var selecteur = document.getElementById('tag');
  var note = document.getElementById('note');
  var histoire = [];   // [{role:'moi'|'lui', texte}]
  var occupe = false;

  var ETIQUETTES = {
    trad_D: 'traduit D', trad_A: 'traduit A', trad_B: 'traduit B', trad_Q: 'traduit Q',
    trad_Q64: 'traduit Q64', trad_S15: 'traduit S15'
  };

  function esc(t){
    return String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  }

  function bulle(role, texte, extra){
    if (vide && vide.parentNode) vide.parentNode.removeChild(vide);
    var tour = document.createElement('div');
    tour.className = 'tour ' + (role === 'moi' ? 'moi' : 'lui');
    var b = document.createElement('div');
    b.className = 'bulle';
    b.innerHTML = esc(texte || '…');
    if (extra) b.insertAdjacentHTML('beforeend', extra);
    tour.appendChild(b);
    fil.appendChild(tour);
    fil.scrollTop = fil.scrollHeight;
    return b;
  }

  function classeTemps(ms){
    if (ms < 200) return 'ok';
    if (ms < 1000) return 'moyen';
    return 'lent';
  }

  function metaHTML(t, tag){
    var temps = t.temps || {};
    var ctx = t.contexte || {};
    var total = temps.t_total_ms || 0;
    var charge = temps.t_charge_ms || 0;
    var cerveau = temps.t_cerveau_ms || 0;
    // S15 publie l'entropie du PREMIER pas (la certitude de choisir sa reponse),
    // les autres l'entropie moyenne des pas : on affiche celle qui existe.
    var hh = (t.entropie_premier != null ? t.entropie_premier : t.entropie_moyenne);
    return '<div class="meta">'
      + '<span>' + esc(ETIQUETTES[tag] || tag) + '</span>'
      + '<span class="pastille ' + classeTemps(total) + '">total <b>' + total.toFixed(0) + ' ms</b></span>'
      + '<span>charge <b>' + charge.toFixed(0) + ' ms</b>' + (((t.charge||{}).depuis_cache) ? ' (cache)' : '') + '</span>'
      + '<span>cerveau <b>' + cerveau.toFixed(0) + ' ms</b></span>'
      + '<span>contexte <b>' + (ctx.tokens_retenus || 0) + '/' + (ctx.fenetre || 8) + '</b> tokens</span>'
      + '<span>H <b>' + (hh != null ? hh.toFixed(2) : '?') + '</b></span>'
      + '</div>';
  }

  function envoyer(texte){
    texte = (texte || '').trim();
    if (!texte || occupe) return;
    occupe = true;
    bouton.disabled = true;
    bulle('moi', texte);
    histoire.push({role:'moi', texte: texte});
    var attente = bulle('lui', '…');
    var tag = selecteur.value;

    fetch('/api/lab/s8/dialogue', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        tag: tag,
        message: texte,
        histoire: histoire.slice(0, -1),
        fenetre: 8,
        // S15 repond par une phrase finie : moins de tokens, et en deterministe.
        max_new: (tag === 'trad_S15' ? 6 : 10),
        temperature: (tag === 'trad_S15' ? 0 : 0.8)
      })
    }).then(function(r){ return r.json().then(function(j){ return {ok:r.ok, j:j}; }); })
      .then(function(res){
        var j = res.j || {};
        if (!res.ok || j.ok === false){
          attente.innerHTML = '<span class="erreur">' + esc(j.error || j.erreur || 'erreur') + '</span>';
          return;
        }
        attente.innerHTML = esc(j.reponse || '(silence)') + metaHTML(j, tag);
        histoire.push({role:'lui', texte: j.reponse || ''});
        var ctx = j.contexte || {};
        var fenetre = ctx.fenetre || 8;
        var total = ctx.tokens_conversation || 0;
        var dehors = Math.max(0, total - fenetre);
        note.textContent = 'Conversation : ' + total + ' tokens · fenêtre ' + fenetre
          + ' → ' + dehors + ' token' + (dehors > 1 ? 's' : '')
          + ' sorti' + (dehors > 1 ? 's' : '') + " de la mémoire du cerveau.";
      })
      .catch(function(e){
        // Un "Failed to fetch" brut ne dit rien : la cause reelle est presque
        // toujours le service local arrete (ou la page ouverte sur une autre
        // machine). On le dit, et on garde l'erreur technique en console.
        console.error(e);
        attente.innerHTML = '<span class="erreur">Serveur injoignable — le service local ne repond plus. '
          + 'Relance <code>.venv/Scripts/python.exe scripts/webchat.py</code> puis recharge la page.</span>';
      })
      .finally(function(){
        occupe = false;
        bouton.disabled = false;
        champ.focus();
      });
  }

  form.addEventListener('submit', function(e){
    e.preventDefault();
    var texte = champ.value;
    champ.value = '';
    champ.style.height = 'auto';
    envoyer(texte);
  });

  champ.addEventListener('keydown', function(e){
    if (e.key === 'Enter' && !e.shiftKey){
      e.preventDefault();
      form.dispatchEvent(new Event('submit', {cancelable:true}));
    }
  });

  champ.addEventListener('input', function(){
    champ.style.height = 'auto';
    champ.style.height = Math.min(140, champ.scrollHeight) + 'px';
  });

  Array.prototype.forEach.call(document.querySelectorAll('.chip'), function(c){
    c.addEventListener('click', function(){ envoyer(c.textContent); });
  });

  document.getElementById('reset').addEventListener('click', function(){
    histoire = [];
    fil.innerHTML = '';
    fil.appendChild(vide);
    note.textContent = "Temps affichés : chargement du traduit, lecture + génération, total. Contexte : tokens de la conversation réellement portés (fenêtre 8).";
    champ.focus();
  });

  selecteur.addEventListener('change', function(){
    note.textContent = 'Interlocuteur : ' + selecteur.options[selecteur.selectedIndex].text
      + ' — la conversation continue, la fenêtre est de 8 tokens.';
  });

  champ.focus();
})();
</script>
</body>
</html>
"""
