"""Membangun demo/exam_timetabling_branch_and_bound.html dari eksekusi NYATA B&B versi Python.

    python experiments/build_demo.py

Branch and bound pencarian biaya terkecil di ``timetabling/branch_and_bound.py`` dijalankan pada data
mainan (data/sample/toy.csv) dengan callback trace; daftar kejadiannya disisipkan sebagai JSON, dan
JavaScript di halaman hanya *memutar ulang* kejadian itu (tidak ada logika algoritma yang ditulis ulang
di JS). Keluarannya satu file offline dengan gaya tampilan yang sama dengan dua demo lainnya.
"""

from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from timetabling.branch_and_bound import branch_and_bound  # noqa: E402
from timetabling.io import read_enrollment_csv  # noqa: E402


def toy_trace():
    g = read_enrollment_csv(os.path.join(ROOT, "data", "sample", "toy.csv"))
    events = []
    res = branch_and_bound(g, trace=events.append)
    assert res.slots == 3 and res.optimal_proven
    return {
        "labels": g.labels,
        "events": events,
        "result": {"slots": res.slots, "coloring": res.schedule(g.labels),
                   "expanded": res.nodes_expanded, "pruned": res.pruned},
    }


TEMPLATE = r"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Penjadwalan ujian: langkah branch and bound (pencarian biaya terkecil)</title>
<style>
:root{
  --bg:#ffffff;--surface-1:#f5f4ef;--text-primary:#1f1e1d;--text-secondary:#5f5e5a;
  --border:rgba(0,0,0,.12);--border-strong:rgba(0,0,0,.35);--radius:8px;--dead:#dddbd2;
  --enode:#185FA5;
}
@media (prefers-color-scheme: dark){
  :root{--bg:#1f1e1d;--surface-1:#2c2b29;--text-primary:#f1efe8;--text-secondary:#b4b2a9;
  --border:rgba(255,255,255,.14);--border-strong:rgba(255,255,255,.4);--dead:#45433f;--enode:#85B7EB}
}
*{box-sizing:border-box}
body{margin:0;padding:24px 16px;background:var(--bg);color:var(--text-primary);
  font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;line-height:1.6}
.wrap{max-width:760px;margin:0 auto}
h1{font-size:22px;font-weight:500;margin:0 0 4px}
.sub{font-size:14px;color:var(--text-secondary);margin:0 0 16px}
.row{display:grid;grid-template-columns:minmax(0,200px) minmax(0,1fr);gap:20px;align-items:start}
@media(max-width:560px){.row{grid-template-columns:minmax(0,1fr)}}
table.d{width:100%;border-collapse:collapse;font-size:14px}
table.d th{font-weight:500;text-align:left;color:var(--text-secondary);font-size:13px;padding:4px 0;border-bottom:1px solid var(--border)}
table.d td{padding:5px 0;border-bottom:1px solid var(--border)}
table.q{width:100%;border-collapse:collapse;font-size:13px;margin:4px 0 0}
table.q th{font-weight:500;text-align:left;color:var(--text-secondary);font-size:12px;padding:3px 6px;border-bottom:1px solid var(--border)}
table.q td{padding:3px 6px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums}
table.q tr.now td{background:var(--surface-1)}
.chip{display:inline-block;font-size:13px;padding:2px 10px;border-radius:var(--radius);margin:2px 4px 2px 0;font-weight:500}
.slotrow{display:flex;align-items:center;gap:8px;font-size:14px;min-height:30px}
.slotrow span.lbl{min-width:52px;color:var(--text-secondary);font-size:13px}
.stats{display:flex;gap:12px;margin:0 0 12px;flex-wrap:wrap}
.stat{background:var(--surface-1);border-radius:var(--radius);padding:8px 14px;min-width:104px}
.stat .k{font-size:12px;color:var(--text-secondary)}
.stat .v{font-size:20px;font-weight:500}
.legend{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--text-secondary);margin:6px 0 4px}
.legend i{display:inline-block;width:12px;height:12px;border-radius:50%;border:2px solid;vertical-align:-2px;margin-right:6px}
h2{font-size:15px;font-weight:500;margin:16px 0 2px}
.note{font-size:12px;color:var(--text-secondary);margin:2px 0 0}
button{font:inherit;font-size:14px;padding:6px 16px;border-radius:var(--radius);border:1px solid var(--border-strong);
  background:transparent;color:var(--text-primary);cursor:pointer}
button:hover{background:var(--surface-1)}
button:active{transform:scale(.98)}
</style>
</head>
<body>
<div class="wrap">
<h1>Penjadwalan ujian dengan branch and bound</h1>
<p class="sub">Data yang sama lagi. Branch and bound di sini adalah <b>pencarian biaya terkecil</b> (B&amp;B = BFS + <i>least cost search</i>):
setiap simpul hidup menunggu di antrian Q dengan nilai taksiran &#265;, dan simpul dengan <b>&#265; terkecil</b> selalu
diekspansi berikutnya sebagai simpul-E. Langkah-langkah di bawah ini adalah putar ulang dari eksekusi nyata
implementasi Python.</p>
<div class="stats">
  <div class="stat"><div class="k">Batas atas UB (greedy)</div><div class="v" id="sub">-</div></div>
  <div class="stat"><div class="k">Batas bawah LB (klik)</div><div class="v" id="slb">-</div></div>
  <div class="stat"><div class="k">Simpul-E diekspansi</div><div class="v" id="sexp">0</div></div>
  <div class="stat"><div class="k">Dibunuh (&#265; &ge; UB)</div><div class="v" id="scut">0</div></div>
  <div class="stat"><div class="k">Simpul hidup di Q</div><div class="v" id="sq">0</div></div>
</div>
<div class="row">
  <div>
    <table class="d">
      <tr><th>Mahasiswa</th><th>Mengambil</th></tr>
      <tr><td>Ani</td><td>ALG, BD</td></tr>
      <tr><td>Budi</td><td>BD, KAL</td></tr>
      <tr><td>Cici</td><td>KAL, FIS</td></tr>
      <tr><td>Dedi</td><td>ALG, WEB</td></tr>
      <tr><td>Eka</td><td>WEB, FIS</td></tr>
    </table>
    <p style="font-size:12px;color:var(--text-secondary);margin:8px 0 0;line-height:1.5">ALG Algoritma, BD Basis Data, KAL Kalkulus, FIS Fisika, WEB Pemrograman Web</p>
  </div>
  <div>
    <svg id="g" width="100%" viewBox="0 0 340 250" role="img"><title>Graf konflik lima mata kuliah</title><desc>Lima simpul mata kuliah membentuk cincin; sisi menghubungkan mata kuliah yang diambil mahasiswa yang sama. Warna menunjukkan jadwal parsial simpul saat ini.</desc></svg>
  </div>
</div>
<div id="slots" style="margin:8px 0 4px;min-height:30px"></div>
<p id="cap" style="font-size:15px;line-height:1.6;margin:8px 0 12px;min-height:96px"></p>
<div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
  <button id="back">Mundur</button>
  <button id="next">Maju</button>
  <button id="play">Putar</button>
  <button id="jump">Lompat ke akhir</button>
  <span id="ind" style="font-size:13px;color:var(--text-secondary)"></span>
</div>
<h2>Pohon ruang status</h2>
<div class="legend">
  <span><i style="border-color:var(--enode);border-width:3px"></i>simpul-E</span>
  <span><i style="border-color:var(--border-strong)"></i>simpul hidup di Q</span>
  <span><i style="border-color:var(--border-strong);background:var(--dead)"></i>sudah diekspansi</span>
  <span><i style="border-color:#BA7517;border-style:dashed"></i>B: dibunuh, &#265; &ge; UB</span>
  <span><i style="border-color:#E24B4A;border-style:dashed"></i>&times;: bentrok, tidak dibangkitkan</span>
</div>
<svg id="tree" width="100%" viewBox="0 0 700 345" role="img"><title>Pohon ruang status</title><desc>Simpul dinomori sesuai urutan pembangkitan; setiap sisi memberi slot kepada satu mata kuliah; angka di bawah simpul adalah nilai taksiran c-topi.</desc></svg>
<p class="note">Aras ke-i memberi slot kepada mata kuliah ke-i dalam urutan derajat terbesar dulu (seri diputus dengan urutan input).
Sebuah simpul boleh memakai ulang slot yang sudah terpakai atau membuka tepat satu slot baru, sehingga jadwal setara yang hanya berbeda
nama slot tidak pernah dibangkitkan. &#265;(simpul) = maks(slot terpakai sejauh ini, LB): tidak pernah melebihi jumlah slot yang dibutuhkan
penyelesaian mana pun, sehingga jadwal lengkap pertama yang diambil dari Q pasti optimal.</p>
<h2>Antrian Q per langkah (seperti tabel di slide)</h2>
<table class="q" id="qt"><thead><tr><th style="width:90px">Simpul-E</th><th>Simpul hidup di Q (simpul: &#265;), &#265; terkecil dulu</th></tr></thead><tbody></tbody></table>
</div>
<script>
var DATA=__DATA__;
var N={ALG:[170,40],BD:[256,102],KAL:[223,203],FIS:[117,203],WEB:[84,102]};
var E=[['ALG','BD','Ani',228,62,'start'],['BD','KAL','Budi',254,160,'start'],['KAL','FIS','Cici',170,242,'middle'],['FIS','WEB','Eka',90,160,'end'],['WEB','ALG','Dedi',112,62,'end']];
var F={1:['#9FE1CB','#0F6E56','#04342C'],2:['#CECBF6','#534AB7','#26215C'],3:['#F5C4B3','#993C1D','#4A1B0C']};
var EV=DATA.events, ORDER=EV[0].order, LB=EV[0].lb, UB0=EV[0].ub;
var GREEDY={};DATA.labels.forEach(function(l,i){GREEDY[l]=EV[0].greedy[i]});
/* ---- bangun simpul pohon dari jejak (penomoran = urutan pembangkitan, seperti di slide) ---- */
var T={},seq=0,kids={};
function addNode(o){o.no=++seq;T[o.key]=o;if(o.parent!==null&&o.parent!==undefined){(kids[o.parent]=kids[o.parent]||[]).push(o.key)}return o}
function assign(key){var a={},k=key;while(k!==undefined&&k!==null&&T[k]&&T[k].depth>0){a[ORDER[T[k].depth-1]]=T[k].color;k=T[k].parent}return a}
EV.forEach(function(e,i){
  if(e.kind==='push')addNode({key:'n'+e.id,id:e.id,parent:e.parent===null?null:'n'+e.parent,depth:e.depth,color:e.color,cost:e.cost,type:'node'});
  if(e.kind==='prune')addNode({key:'p'+i,parent:'n'+e.parent,depth:e.depth,color:e.color,cost:e.cost,type:'prune'});
  if(e.kind==='clash'){var o={key:'c'+i,parent:'n'+e.parent,depth:e.depth,color:e.color,type:'clash'};T[o.key]=o;(kids[o.parent]=kids[o.parent]||[]).push(o.key)}
});
/* tata letak rapi: daun dari kiri ke kanan, induk di tengah atas anak-anaknya */
var X={},leaf=0;
function lay(k){var c=kids[k]||[];if(!c.length){X[k]=leaf++;return X[k]}var s=0;c.forEach(function(ch){s+=lay(ch)});X[k]=s/c.length;return X[k]}
lay('n0');
var W=700,maxLeaf=Math.max(1,leaf-1),PADL=30,PADR=70;
function px(k){return PADL+X[k]*(W-PADL-PADR)/maxLeaf}
function py(k){return 26+T[k].depth*58}
/* ---- bingkai langkah ---- */
var S=[],state={live:{},dead:{},shown:{},enode:null,exp:0,cut:0,ub:UB0,qrows:[]};
function snap(cap,extra){var s=JSON.parse(JSON.stringify(state));s.cap=cap;for(var k in extra)s[k]=extra[k];S.push(s)}
function qList(){return Object.keys(state.live).map(function(k){return T[k]}).sort(function(a,b){return a.cost-b.cost||b.depth-a.depth||a.no-b.no})}
function qText(){var l=qList();return l.length?l.map(function(n){return n.no+': '+n.cost}).join(', '):'(kosong)'}
state.shown['n0']=1;state.live['n0']=1;
snap('Greedy (Welsh–Powell) sudah menemukan jadwal 3 slot, jadi batas atas UB = '+UB0+'. Dua mata kuliah yang terhubung pasti bentrok, jadi minimal dibutuhkan LB = '+LB+' slot. Simpul akar 1 (belum ada yang dijadwalkan) masuk ke Q dengan ĉ = maks(0, LB) = '+LB+'. Pertanyaannya: adakah jadwal dengan kurang dari '+UB0+' slot?',{a:{},qnote:'1'});
state.qrows.push(['–','1: '+LB]);
var i=0;
while(i<EV.length){
  var e=EV[i];
  if(e.kind==='enode'){
    var k='n'+e.id,n=T[k];
    state.enode=k;delete state.live[k];state.exp++;
    var course=n.depth<ORDER.length?ORDER[n.depth]:null;
    snap('Q tidak kosong. Ambil simpul hidup dengan ĉ terkecil: simpul '+n.no+' (ĉ = '+n.cost+') menjadi simpul-E. '+(n.depth===0?'Belum ada mata kuliah yang dijadwalkan.':'Jadwal parsialnya ditampilkan pada graf.')+' Mata kuliah berikutnya yang ditempatkan: '+course+'.',{a:assign(k)});
    var j=i+1,parts=[],cut=0,clash=0,pushed=[];
    while(j<EV.length&&['clash','prune','push','incumbent'].indexOf(EV[j].kind)>=0){
      var c=EV[j];
      if(c.kind==='clash'){state.shown['c'+j]=1;clash++;parts.push('Slot '+c.color+' bentrok dengan mata kuliah yang terhubung (tidak dibangkitkan)')}
      if(c.kind==='prune'){state.shown['p'+j]=1;state.cut++;cut++;parts.push('simpul '+T['p'+j].no+' ('+course+'=Slot '+c.color+') membuka slot '+c.color+', jadi ĉ = '+c.cost+' ≥ UB = '+state.ub+': dibunuh (B)')}
      if(c.kind==='push'){state.shown['n'+c.id]=1;state.live['n'+c.id]=1;pushed.push(T['n'+c.id]);parts.push('simpul '+T['n'+c.id].no+' ('+course+'=Slot '+c.color+') ĉ = '+c.cost+', dimasukkan ke Q')}
      if(c.kind==='incumbent'){state.ub=c.ub;parts.push('ini jadwal lengkap, UB yang baru adalah '+c.ub)}
      j++;
    }
    state.dead[k]=1;
    state.qrows.push([String(n.no),qText()]);
    snap('Bangkitkan anak-anak simpul '+n.no+' (menempatkan '+course+'): '+parts.join('; ')+'.'+(pushed.length?'':' Tidak ada anak yang bertahan, jadi cabang ini berhenti di sini.'),{a:assign(k)});
    state.enode=null;i=j;continue;
  }
  if(e.kind==='kill'){var kk='n'+e.id;delete state.live[kk];state.dead[kk]=1;state.cut++;state.qrows.push([String(T[kk].no),'dibunuh: ĉ = '+e.cost+' ≥ UB']);snap('Simpul '+T[kk].no+' punya ĉ = '+e.cost+' ≥ UB = '+e.ub+', jadi dibunuh tanpa diekspansi.',{a:assign(kk)})}
  if(e.kind==='goal'){state.enode='n'+e.id;snap('Simpul yang diambil dari Q sudah mewarnai semua mata kuliah: ini simpul solusi dengan ĉ terkecil, jadi optimal. Berhenti.',{a:assign('n'+e.id),final:true})}
  if(e.kind==='empty'){state.qrows.push(['–','(kosong) → berhenti']);snap('Q kosong. Setiap cabang yang masih mungkin memakai kurang dari '+e.ub+' slot sudah diekspansi atau dibunuh, jadi tidak ada jadwal 2 slot. Jadwal greedy terbukti optimal: '+e.ub+' slot.',{a:GREEDY,final:true})}
  i++;
}
/* ---- menggambar ---- */
var cur=0,timer=null;
function drawGraph(a){
  var h='';
  E.forEach(function(e){var p=N[e[0]],q=N[e[1]];
    h+='<line x1="'+p[0]+'" y1="'+p[1]+'" x2="'+q[0]+'" y2="'+q[1]+'" style="stroke:var(--border-strong)" stroke-width="1.5"/>';
    h+='<text x="'+e[3]+'" y="'+e[4]+'" text-anchor="'+e[5]+'" font-size="12" style="fill:var(--text-secondary)">'+e[2]+'</text>'});
  Object.keys(N).forEach(function(n){var p=N[n],sl=a[n],f=sl?F[sl]:null;
    h+='<circle cx="'+p[0]+'" cy="'+p[1]+'" r="24" style="fill:'+(f?f[0]:'var(--surface-1)')+';stroke:'+(f?f[1]:'var(--border-strong)')+'" stroke-width="1"/>';
    h+='<text x="'+p[0]+'" y="'+(p[1]+(sl?-2:0))+'" text-anchor="middle" dominant-baseline="central" font-size="14" font-weight="500" style="fill:'+(f?f[2]:'var(--text-primary)')+'">'+n+'</text>';
    if(sl)h+='<text x="'+p[0]+'" y="'+(p[1]+12)+'" text-anchor="middle" dominant-baseline="central" font-size="11" style="fill:'+f[2]+'">slot '+sl+'</text>'});
  document.getElementById('g').innerHTML=h;
  var sh='';[1,2,3].forEach(function(k){var m=Object.keys(a).filter(function(n){return a[n]===k});if(!m.length)return;
    sh+='<div class="slotrow"><span class="lbl">Slot '+k+'</span>'+m.map(function(n){return '<span class="chip" style="background:'+F[k][0]+';color:'+F[k][2]+'">'+n+'</span>'}).join('')+'</div>'});
  document.getElementById('slots').innerHTML=sh;
}
function drawTree(s){
  var h='';
  Object.keys(s.shown).forEach(function(k){var n=T[k];if(n.parent===null||n.parent===undefined)return;
    var x1=px(n.parent),y1=py(n.parent),x2=px(k),y2=py(k);
    h+='<line x1="'+x1+'" y1="'+(y1+13)+'" x2="'+x2+'" y2="'+(y2-13)+'" style="stroke:var(--border-strong)" stroke-width="1"'+(n.type==='node'?'':' stroke-dasharray="3 3"')+'/>';
    var t=0.62,lx=x1+(x2-x1)*t+(x2>x1?6:(x2<x1?-6:6)),ly=y1+(y2-y1)*t+1;
    h+='<text x="'+lx+'" y="'+ly+'" text-anchor="'+(x2>=x1?'start':'end')+'" font-size="10" style="fill:var(--text-secondary)">'+ORDER[n.depth-1]+'='+n.color+'</text>'});
  Object.keys(s.shown).forEach(function(k){var n=T[k],x=px(k),y=py(k);
    var stroke='var(--border-strong)',fill='var(--surface-1)',sw=1,dash='',txt=String(n.no),tc='var(--text-primary)';
    if(n.type==='prune'){stroke='#BA7517';dash=' stroke-dasharray="4 2"';txt='B';tc='#BA7517'}
    else if(n.type==='clash'){stroke='#E24B4A';dash=' stroke-dasharray="4 2"';txt='×';tc='#E24B4A'}
    else{if(s.dead[k])fill='var(--dead)';if(s.enode===k){stroke='var(--enode)';sw=3}}
    var r=n.type==='clash'?9:13;
    h+='<circle cx="'+x+'" cy="'+y+'" r="'+r+'" style="fill:'+fill+';stroke:'+stroke+'" stroke-width="'+sw+'"'+dash+'/>';
    h+='<text x="'+x+'" y="'+y+'" text-anchor="middle" dominant-baseline="central" font-size="'+(n.type==='clash'?11:12)+'" font-weight="500" style="fill:'+tc+'">'+txt+'</text>';
    if(n.type==='node'||n.type==='prune')h+='<text x="'+(x+16)+'" y="'+(y+12)+'" font-size="10" style="fill:var(--text-secondary)">ĉ='+n.cost+(n.type==='prune'?' ('+n.no+')':'')+'</text>'});
  document.getElementById('tree').innerHTML=h;
}
function draw(){
  var s=S[cur];
  drawGraph(s.a||{});drawTree(s);
  document.getElementById('cap').textContent=s.cap;
  document.getElementById('sub').textContent=s.ub;
  document.getElementById('slb').textContent=LB;
  document.getElementById('sexp').textContent=s.exp;
  document.getElementById('scut').textContent=s.cut;
  document.getElementById('sq').textContent=Object.keys(s.live).length;
  var qb='';s.qrows.forEach(function(r,i){qb+='<tr'+(i===s.qrows.length-1?' class="now"':'')+'><td>'+r[0]+'</td><td>'+r[1]+'</td></tr>'});
  document.querySelector('#qt tbody').innerHTML=qb;
  document.getElementById('ind').textContent='Langkah '+(cur+1)+' dari '+S.length;
  document.getElementById('back').style.visibility=cur===0?'hidden':'visible';
  document.getElementById('next').textContent=cur===S.length-1?'Ulangi':'Maju';
  document.getElementById('jump').style.visibility=cur<S.length-1?'visible':'hidden';
}
function stop(){if(timer){clearInterval(timer);timer=null;document.getElementById('play').textContent='Putar'}}
document.getElementById('back').onclick=function(){stop();if(cur>0){cur--;draw()}};
document.getElementById('next').onclick=function(){stop();cur=(cur===S.length-1)?0:cur+1;draw()};
document.getElementById('jump').onclick=function(){stop();cur=S.length-1;draw()};
document.getElementById('play').onclick=function(){
  if(timer){stop();return}
  if(cur===S.length-1)cur=0;
  document.getElementById('play').textContent='Jeda';
  timer=setInterval(function(){if(cur<S.length-1){cur++;draw()}else stop()},1800);
  draw();
};
var hm=location.hash.match(/step=(\d+)/);if(hm)cur=Math.max(0,Math.min(S.length-1,+hm[1]-1));
draw();
</script>
</body>
</html>
"""


def main():
    data = toy_trace()
    html = TEMPLATE.replace("__DATA__", json.dumps(data, separators=(",", ":")))
    out = os.path.join(ROOT, "demo", "exam_timetabling_branch_and_bound.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(html)
    print("ditulis", out, f"({len(data['events'])} kejadian jejak)")


if __name__ == "__main__":
    main()
