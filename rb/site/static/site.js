// Search, filters and column sorting. Pages are complete without this script (WEB-2).
(function(){
  function sortTable(t, col, num, dir){
    var tb=t.tBodies[0], rows=[].slice.call(tb.rows);
    rows.sort(function(a,b){
      var x=a.cells[col], y=b.cells[col];
      var vx=num?parseFloat(x.dataset.v):(x.dataset.v||x.textContent.trim().toLowerCase());
      var vy=num?parseFloat(y.dataset.v):(y.dataset.v||y.textContent.trim().toLowerCase());
      if(num){ if(vx<0&&vy>=0) return 1; if(vy<0&&vx>=0) return -1; }
      return (vx<vy?-1:vx>vy?1:0)*dir;
    });
    rows.forEach(function(r){tb.appendChild(r)});
  }
  document.querySelectorAll('table.sortable').forEach(function(t){
    t.querySelectorAll('th button[data-sort]').forEach(function(b){
      b.addEventListener('click',function(){
        var dir=b.getAttribute('aria-sort')==='ascending'?-1:1;
        if(b.dataset.num&&!b.getAttribute('aria-sort')) dir=-1;
        t.querySelectorAll('th button').forEach(function(o){o.removeAttribute('aria-sort')});
        b.setAttribute('aria-sort',dir===1?'ascending':'descending');
        sortTable(t,+b.dataset.sort,!!b.dataset.num,dir);
      });
    });
  });
  var pb=document.getElementById('print-btn'); if(pb) pb.addEventListener('click',function(){window.print()});
  var tf=document.getElementById('tfilter');
  if(tf){ tf.hidden=false; var tq=document.getElementById('tf-q'), tc=document.getElementById('tf-count'),
      trs=[].slice.call(document.querySelectorAll('#'+tq.dataset.filterTable+' tbody tr')), es=document.documentElement.lang==='es';
    var tp=new URLSearchParams(location.search); if(tp.get('q')) tq.value=tp.get('q');
    var tapply=function(){var words=tq.value.trim().toLowerCase().split(/\s+/).filter(Boolean), n=0;
      trs.forEach(function(tr){var t=tr.dataset.search||tr.textContent.toLowerCase();
        var ok=words.every(function(w){return t.indexOf(w)>=0}); tr.hidden=!ok; if(ok) n++});
      tc.textContent=n+(es?' resultados':' shown')};
    tq.addEventListener('input',tapply); tapply();
    var go=document.getElementById('cmp-go');
    if(go){ var picks=[].slice.call(document.querySelectorAll('input.pick'));
      picks.forEach(function(p){p.addEventListener('change',function(){
        var ids=picks.filter(function(x){return x.checked}).map(function(x){return x.value});
        if(ids.length>6){p.checked=false; ids.pop()}
        go.hidden=ids.length<2; go.href=(es?'/es':'')+'/compare/?ids='+ids.join(',');})}); }
  }
  var f=document.getElementById('filters'); if(!f) return;
  f.hidden=false;
  var q=document.getElementById('f-q'), c=document.getElementById('f-county'), ty=document.getElementById('f-type'),
      r=document.getElementById('f-rating'), cah=document.getElementById('f-cah'), out=document.getElementById('f-count');
  var p=new URLSearchParams(location.search); if(p.get('q')) q.value=p.get('q');
  var rows=[].slice.call(document.querySelectorAll('#hosp tbody tr'));
  function apply(){
    var s=q.value.trim().toLowerCase(), n=0;
    rows.forEach(function(tr){
      var ok=(!s||tr.textContent.toLowerCase().indexOf(s)>=0)&&(!c.value||tr.dataset.county===c.value)&&
        (!ty.value||tr.dataset.type===ty.value)&&(!r.value||tr.dataset.rating===r.value)&&(!cah.checked||tr.dataset.cah==='1');
      tr.hidden=!ok; if(ok) n++;
    });
    out.textContent=n+(document.documentElement.lang==='es'?' hospitales mostrados':' hospitals shown');
  }
  [q,c,ty,r,cah].forEach(function(e){e.addEventListener('input',apply);e.addEventListener('change',apply)});
  apply();
})();
