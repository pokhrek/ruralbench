// Compare page: builds a side-by-side table from per-hospital JSON files.
(function(){
  var app=document.getElementById('compare-app'); if(!app) return;
  var form=document.getElementById('cmp-form'), q=document.getElementById('cmp-q'), list=document.getElementById('cmp-list'),
      chips=document.getElementById('cmp-chips'), table=document.getElementById('cmp-table');
  form.hidden=false;
  var index=[], ids=(new URLSearchParams(location.search).get('ids')||'').split(',').filter(Boolean).slice(0,4), cache={};
  function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
  function fmt(v,u){if(v==null) return '<span class="na">Not available</span>'; if(u==='percent') return (Math.round(v*10)/10)+'%'; if(u==='stars') return v+' stars'; if(u==='minutes') return Math.round(v)+' min'; if(u==='ratio') return v.toFixed(2); return String(v)}
  function sync(){history.replaceState(null,'','?ids='+ids.join(','));render()}
  function render(){
    chips.innerHTML=ids.map(function(id){var h=index.find(function(x){return x.id===id});return '<span class="chip">'+esc(h?h.name:id)+' <button type="button" data-rm="'+esc(id)+'" aria-label="Remove">×</button></span>'}).join('');
    chips.querySelectorAll('[data-rm]').forEach(function(b){b.onclick=function(){ids=ids.filter(function(x){return x!==b.dataset.rm});sync()}});
    Promise.all(ids.map(function(id){return cache[id]||(cache[id]=fetch('/data/hospital/'+id+'.json').then(function(r){return r.json()}))})).then(function(hs){
      if(!hs.length){table.innerHTML='';return}
      var ms={}, order=[];
      hs.forEach(function(h){h.measures.forEach(function(m){if(!ms[m.id]){ms[m.id]=m;order.push(m.id)}})});
      order.sort(function(a,b){return ms[a].order-ms[b].order});
      var html='<table class="measures"><thead><tr><th scope="col">Measure</th>'+hs.map(function(h){return '<th scope="col"><a href="'+esc(h.url)+'">'+esc(h.name)+'</a></th>'}).join('')+'<th scope="col">Texas</th><th scope="col">National</th></tr></thead><tbody>';
      html+='<tr><th scope="row">Overall star rating</th>'+hs.map(function(h){return '<td>'+fmt(h.overall_rating,'stars')+'</td>'}).join('')+'<td></td><td></td></tr>';
      order.forEach(function(id){var m=ms[id];
        html+='<tr><th scope="row">'+esc(m.name)+'</th>'+hs.map(function(h){var x=h.measures.find(function(y){return y.id===id});return '<td>'+fmt(x?x.v:null,m.unit)+'</td>'}).join('')+'<td>'+fmt(m.tx,m.unit)+'</td><td>'+fmt(m.nat,m.unit)+'</td></tr>'});
      table.innerHTML=html+'</tbody></table>';
    });
  }
  fetch(app.dataset.index).then(function(r){return r.json()}).then(function(d){
    index=d; list.innerHTML=d.map(function(h){return '<option value="'+esc(h.name+' ('+h.city+') #'+h.id)+'">'}).join(''); render();
  });
  form.addEventListener('submit',function(e){e.preventDefault();var m=q.value.match(/#(\w+)$/);
    if(m&&ids.indexOf(m[1])<0&&ids.length<4){ids.push(m[1]);q.value='';sync()}});
})();
