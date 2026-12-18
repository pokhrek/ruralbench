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
  q.addEventListener('input',function(){n.textContent=q.value.length+' / 300'});
  [].slice.call(ex.querySelectorAll('button')).forEach(function(b){b.onclick=function(){q.value=b.textContent;q.dispatchEvent(new Event('input'));f.requestSubmit()}});
  f.addEventListener('submit',function(e){e.preventDefault(); var text=q.value.trim(); if(text.length<4) return;
    go.disabled=true; out.innerHTML='<div class="answer pending">'+T.wait+'</div>';
    fetch('/ask/api/',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({q:text,lang:es?'es':'en'})})
      .then(function(r){return r.json().then(function(d){return {ok:r.ok,d:d}})})
      .then(function(x){out.innerHTML='<div class="answer"><p class="aq">'+esc(text)+'</p>'+(x.ok?render(x.d.answer):'<p class="na">'+esc(x.d.detail||T.err)+'</p>')+'</div>'})
      .catch(function(){out.innerHTML='<div class="answer"><p class="na">'+T.err+'</p></div>'})
      .finally(function(){go.disabled=false});
  });
})();
