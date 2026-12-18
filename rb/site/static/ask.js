// Ask page: sends the question to /ask/api/ and shows the answer with links to site pages.
(function(){
  var f=document.getElementById('ask-form'); if(!f) return;
  var es=document.documentElement.lang==='es', q=document.getElementById('ask-q'), out=document.getElementById('ask-out'),
      go=document.getElementById('ask-go'), n=document.getElementById('ask-n'), ex=document.getElementById('ask-ex');
  f.hidden=false; ex.hidden=false;
  var T=es?{wait:'Buscando en los datos…',err:'No se pudo responder. Intente más tarde.'}:{wait:'Looking through the data…',err:'Something went wrong. Please try again later.'};
  function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
  function render(t){
    var h=esc(t.replace(/\[([^\]]*)\]\((\/[^)\s]+)\)/g,'$2')).replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>')
      .replace(/(^|[\s(])(\/(?:hospital|drg|measure|county|city)\/[\w\-\/]+)/g,function(m,a,p){return a+'<a href="'+(es?'/es':'')+p+'">'+p+'</a>'});
    var lines=h.split(/\n/), html='', inList=false;
    lines.forEach(function(l){var m=l.match(/^\s*(?:[-*•]|\d+\.)\s+(.*)/);
      if(m){if(!inList){html+='<ul>';inList=true} html+='<li>'+m[1]+'</li>'}
      else{if(inList){html+='</ul>';inList=false} if(l.trim()) html+='<p>'+l+'</p>'}});
    return html+(inList?'</ul>':'');
  }
  function fmt(v,u){if(v==null) return '';
    if(u==='money') return '$'+Math.round(v).toLocaleString('en-US');
    if(u==='percent') return (Math.round(v*10)/10)+'%';
    if(u==='stars') return v+(es?' estrellas':(v==1?' star':' stars'));
    return Math.abs(v)>=10?Math.round(v).toLocaleString('en-US'):(Math.round(v*10)/10).toString();}
  function table(t){
    if(!t||!t.rows||!t.rows.length) return '';
    var pre=es?'/es':'', max=0; t.rows.forEach(function(r){if(r.value>max) max=r.value}); if(t.ref&&t.ref>max) max=t.ref; max=max||1;
    var W=640, L=230, bh=22, H=t.rows.length*bh+28, sx=function(v){return L+(W-L-70)*v/max};
    var svg='<svg class="ask-bars" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+esc(t.title)+'">';
    t.rows.forEach(function(r,i){var y=8+i*bh;
      svg+='<g><text x="'+(L-8)+'" y="'+(y+14)+'" text-anchor="end">'+esc(r.name.length>32?r.name.slice(0,31)+'…':r.name)+'</text>'+
        '<rect x="'+L+'" y="'+(y+3)+'" width="'+Math.max(2,sx(r.value)-L).toFixed(1)+'" height="'+(bh-8)+'" rx="3"></rect>'+
        '<text class="v" x="'+(sx(r.value)+6).toFixed(1)+'" y="'+(y+14)+'">'+esc(fmt(r.value,t.unit))+'</text>'+
        '<title>'+esc(r.name+', '+r.city+': '+fmt(r.value,t.unit))+'</title></g>';});
    if(t.ref){svg+='<line class="ref" x1="'+sx(t.ref).toFixed(1)+'" x2="'+sx(t.ref).toFixed(1)+'" y1="4" y2="'+(H-18)+'"></line>'+
      '<text class="ax" x="'+sx(t.ref).toFixed(1)+'" y="'+(H-4)+'" text-anchor="middle">'+esc(t.ref_label+' '+fmt(t.ref,t.unit))+'</text>';}
    svg+='</svg>';
    var th='<th scope="col">'+(es?'Hospital':'Hospital')+'</th><th scope="col">'+(es?'Ciudad':'City')+'</th><th scope="col">'+esc(t.label)+'</th>';
    (t.extra||[]).forEach(function(e){th+='<th scope="col">'+esc(e[1])+'</th>'});
    var rows=t.rows.map(function(r){var tr='<tr><th scope="row"><a href="'+pre+esc(r.path)+'">'+esc(r.name)+'</a></th><td>'+esc(r.city)+'</td><td>'+esc(fmt(r.value,t.unit))+'</td>';
      (t.extra||[]).forEach(function(e){tr+='<td>'+esc(e[0]==='stars'?fmt(r.stars,'stars'):fmt(r[e[0]],''))+'</td>'}); return tr+'</tr>'}).join('');
    return '<figure class="ask-fig"><figcaption><strong>'+esc(t.title)+'</strong></figcaption>'+svg+'</figure>'+
      '<div class="tscroll"><table class="measures"><thead><tr>'+th+'</tr></thead><tbody>'+rows+'</tbody></table></div>'+
      '<p class="note">'+(es?'Cifras tomadas directamente de los datos del sitio.':'Figures taken directly from the site\'s data.')+
      (t.link?' <a href="'+pre+esc(t.link)+'">'+(es?'Ver todos los hospitales':'See every hospital')+'</a>':'')+'</p>';
  }
  q.addEventListener('input',function(){n.textContent=q.value.length+' / 300'});
  [].slice.call(ex.querySelectorAll('button')).forEach(function(b){b.onclick=function(){q.value=b.textContent;q.dispatchEvent(new Event('input'));f.requestSubmit()}});
  f.addEventListener('submit',function(e){e.preventDefault(); var text=q.value.trim(); if(text.length<4) return;
    go.disabled=true; out.innerHTML='<div class="answer pending">'+T.wait+'</div>';
    fetch('/ask/api/',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({q:text,lang:es?'es':'en'})})
      .then(function(r){return r.json().then(function(d){return {ok:r.ok,d:d}})})
      .then(function(x){out.innerHTML='<div class="answer"><p class="aq">'+esc(text)+'</p>'+(x.ok?render(x.d.answer)+table(x.d.table):'<p class="na">'+esc(x.d.detail||T.err)+'</p>')+'</div>'})
      .catch(function(){out.innerHTML='<div class="answer"><p class="na">'+T.err+'</p></div>'})
      .finally(function(){go.disabled=false});
  });
})();
