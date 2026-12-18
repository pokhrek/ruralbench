// Hospital page: compare current results with any earlier quarterly CMS release.
// The table is complete without this script except for the "earlier release" column.
(function(){
  var sel=document.getElementById('rel-pick'), tbl=document.getElementById('rel-table');
  if(!sel||!tbl) return;
  var es=document.documentElement.lang==='es';
  var T=es?{na:'No publicado',star:' estrella',stars:' estrellas',better:'Mejor',worse:'Peor',same:'Sin cambio',chg:'Cambio',to:' a ',err:'No se pudo cargar el historial.'}
          :{na:'Not published',star:' star',stars:' stars',better:'Better',worse:'Worse',same:'No change',chg:'Change',to:' to ',err:'Could not load the history.'};
  var MON=es?['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic']:['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  function d(s){if(!s) return ''; var p=s.split('-'); return MON[+p[1]-1]+' '+p[0];}
  function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]});}
  function fmt(v,u){
    if(u==='stars') return v+(v==1?T.star:T.stars);
    if(u==='percent') return (Math.round(v*10)/10)+'%';
    if(u==='minutes') return Math.round(v)+' min';
    if(u==='ratio') return v.toFixed(2);
    return Math.abs(v)>=10?(Math.round(v*10)/10).toLocaleString(es?'es-US':'en-US'):(Math.round(v*100)/100).toString();
  }
  var data=null;
  function pick(entries,idx){var best=null; (entries||[]).forEach(function(e){if(e[0]<=idx) best=e}); return best;}
  function draw(){
    var idx=+sel.value;
    [].forEach.call(tbl.tBodies[0].rows,function(tr){
      var e=pick(data.values[tr.dataset.mid],idx), old=tr.querySelector('.old'), cc=tr.querySelector('.chg-cell'), u=tr.dataset.unit;
      cc.innerHTML='';
      if(!e||(e[2]==null&&!e[1])){old.innerHTML='<span class="na">'+T.na+'</span>';return;}
      var txt=e[2]!=null&&e[1]==null?fmt(e[2],u):(e[1]||'');
      old.innerHTML=esc(txt)+(e[4]?' <span class="period">'+d(e[3])+T.to+d(e[4])+'</span>':'');
      var now=tr.dataset.now;
      if(now===''||e[2]==null) return;
      var diff=parseFloat(now)-e[2], hib=tr.dataset.hib, cls='same', word=T.same;
      if(Math.abs(diff)>1e-9){
        if(hib==='1'){cls=diff>0?'better':'worse'} else if(hib==='0'){cls=diff<0?'better':'worse'} else {cls=''}
        word=cls==='better'?T.better:cls==='worse'?T.worse:'';
      }
      var sign=diff>0?'+':(diff<0?'−':'');
      cc.innerHTML='<span class="chg '+cls+'">'+(Math.abs(diff)>1e-9?sign+(u==='percent'?(Math.round(Math.abs(diff)*10)/10)+(es?' pts':' pts'):fmt(Math.abs(diff),u==='stars'?'':u)):'')+(word?' '+word:'')+'</span>';
    });
  }
  fetch('/api/v1/history/'+sel.dataset.fid+'.json').then(function(r){return r.json()}).then(function(j){data=j;draw();})
    .catch(function(){[].forEach.call(tbl.querySelectorAll('.old'),function(c){c.textContent=T.err})});
  sel.addEventListener('change',function(){if(data) draw();});
  var top=document.getElementById('rel-pick-top'), det=document.getElementById('rel-details');
  if(top) top.addEventListener('change',function(){ if(top.value==='') return;
    sel.value=top.value; if(data) draw(); if(det) det.open=true;
    document.getElementById('compare-release').scrollIntoView({behavior:'smooth',block:'start'}); });
})();
// Email alert sign-up (only on the page when alerts are switched on).
(function(){
  var f=document.getElementById('alert-form'); if(!f) return; f.hidden=false;
  var es=document.documentElement.lang==='es', msg=document.getElementById('alert-msg');
  f.addEventListener('submit',function(e){e.preventDefault(); var b=f.querySelector('button'); b.disabled=true;
    fetch('/alerts/api/subscribe',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({email:document.getElementById('alert-email').value,facility_id:f.dataset.fid,lang:es?'es':'en'})})
      .then(function(r){return r.json()}).then(function(d){msg.textContent=d.message||d.detail||''})
      .catch(function(){msg.textContent=es?'No se pudo enviar.':'Could not send.'}).finally(function(){b.disabled=false});
  });
})();
