// Report page: financial opportunity calculator. The table shows default results without this script.
(function(){
  var t=document.getElementById('opp-table'); if(!t) return;
  var tg=document.getElementById('opp-target'), vr=document.getElementById('opp-var'), cm=document.getElementById('opp-cm'), tot=document.getElementById('opp-total');
  function money(v){var a=Math.abs(v); var s=a>=1e9?'$'+(a/1e9).toFixed(2)+'B':a>=1e6?'$'+(a/1e6).toFixed(1)+'M':a>=1e4?'$'+Math.round(a/1e3)+'K':'$'+Math.round(a).toLocaleString('en-US'); return s;}
  function pc(el){var v=parseFloat(el.value); return isNaN(v)?0:Math.max(0,Math.min(100,v))/100;}
  function draw(){
    var top=tg.value==='t', sum=0;
    [].forEach.call(t.querySelectorAll('tr[data-key]'),function(tr){
      var k=tr.dataset.key, g=parseFloat(top?tr.dataset.gt:tr.dataset.gm)||0;
      var f=k==='los'?pc(vr):k==='share'?pc(cm):1; var v=g*f; sum+=v;
      tr.querySelector('.gain').innerHTML='<strong>'+money(v)+'</strong>';
      if(k==='los'||k==='share') tr.querySelector('.tgt').textContent=top?tr.dataset.tt:tr.dataset.tm;
    });
    tot.innerHTML='<strong>'+money(sum)+'</strong>';
  }
  [tg,vr,cm].forEach(function(e){e.addEventListener('input',draw);e.addEventListener('change',draw);});
})();
