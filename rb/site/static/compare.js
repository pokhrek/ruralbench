// Compare page: two-list hospital picker and a side-by-side table built from per-hospital JSON files.
(function(){
  var app=document.getElementById('compare-app'); if(!app) return;
  var MAX=6, es=document.documentElement.lang==='es', pre=es?'/es':'';
  var T=es?{na:'No disponible',stars:' estrellas',sel:'seleccionados',of:'de',shown:'mostrados',none:'Agregue hospitales de la lista de la izquierda.',
      full:'Puede comparar hasta '+MAX+' hospitales.',m:'Medida',tx:'Texas',nat:'Nacional',facts:'Datos generales',city:'Ciudad',county:'Condado',
      type:'Tipo',er:'Emergencias',beds:'Camas',rural:'Rural o urbano',near:'Otro departamento de emergencias más cercano (millas)',ov:'Calificación general',
      rec:'Lo recomendarían',margin:'Margen operativo',pay:'Pago de Medicare por alta',best:'Mejor valor de la fila',rm:'Quitar',yes:'Sí',no:'No',
      fin:'Finanzas y precios',print:'Imprimir',copy:'Copiar enlace',copied:'Enlace copiado'}
    :{na:'Not available',stars:' stars',sel:'selected',of:'of',shown:'shown',none:'Add hospitals from the list on the left.',
      full:'You can compare up to '+MAX+' hospitals.',m:'Measure',tx:'Texas',nat:'National',facts:'At a glance',city:'City',county:'County',
      type:'Type',er:'Emergency services',beds:'Beds',rural:'Rural or urban',near:'Nearest other emergency department (miles)',ov:'Overall star rating',
      rec:'Would recommend',margin:'Operating margin',pay:'Medicare payment per discharge',best:'Best value in the row',rm:'Remove',yes:'Yes',no:'No',
      fin:'Finances and prices',print:'Print',copy:'Copy link',copied:'Link copied'};
  var relSel=document.getElementById('cmp-rel'), relNote=document.getElementById('cmp-rel-note'), releases=[], hcache={};
  var MON=es?['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic']:['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  function dmon(x){var p=x.split('-');return MON[+p[1]-1]+' '+p[0]}
  var domains=JSON.parse(app.dataset.domains||'[]'), names={}, index=[], byId={}, filter='all', cache={};
  var ids=(new URLSearchParams(location.search).get('ids')||'').split(',').filter(Boolean).slice(0,MAX);
  var q=document.getElementById('pk-q'), avail=document.getElementById('avail'), sel=document.getElementById('selected'),
      add=document.getElementById('pk-add'), rm=document.getElementById('pk-rm'), go=document.getElementById('pk-go'),
      out=document.getElementById('cmp-out'), ac=document.getElementById('avail-count'), sc=document.getElementById('sel-count');
  document.getElementById('picker').hidden=false; document.getElementById('pk-hint').hidden=false;
  if(es) fetch('/data/measure_names_es.json').then(function(r){return r.json()}).then(function(d){names=d;if(ids.length) compare()});
  function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
  function norm(s){return String(s||'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'')}
  function fmt(v,u){if(v==null||v==='') return '<span class="na">'+T.na+'</span>';
    if(u==='percent') return (Math.round(v*10)/10)+'%'; if(u==='stars') return v+T.stars; if(u==='minutes') return Math.round(v)+' min';
    if(u==='ratio') return (+v).toFixed(2); if(u==='money') return '$'+Math.round(v).toLocaleString('en-US'); return esc(v)}
  function starTxt(s){return s==null?'':' · '+s+'★'}
  function item(h,selected){return '<li role="option" aria-selected="false" data-id="'+h.id+'"'+(selected?'':' title="'+esc(h.name)+'"')+'>'+
      '<span class="nm">'+esc(h.name)+'</span><span class="meta">'+esc(h.city)+' · '+esc(h.county)+starTxt(h.stars)+(h.cah?' · CAH':'')+'</span></li>'}
  function drawAvail(){
    var words=norm(q.value).split(/\s+/).filter(Boolean), n=0, html=[];
    index.forEach(function(h){ if(ids.indexOf(h.id)>=0) return;
      if(filter==='rural'&&!h.rural||filter==='cah'&&!h.cah||filter==='er'&&!h.er) return;
      var t=h._s; if(!words.every(function(w){return t.indexOf(w)>=0})) return;
      n++; if(n<=300) html.push(item(h)) });
    avail.innerHTML=html.join(''); ac.textContent=n+' '+T.shown; buttons();
  }
  function drawSel(){
    sel.innerHTML=ids.map(function(id){return byId[id]?item(byId[id],true):''}).join('')||'<li class="empty">'+T.none+'</li>';
    sc.textContent=ids.length+' '+T.of+' '+MAX; buttons();
  }
  function picked(list){return [].slice.call(list.querySelectorAll('[aria-selected="true"]')).map(function(li){return li.dataset.id})}
  function buttons(){add.disabled=!picked(avail).length||ids.length>=MAX; rm.disabled=!picked(sel).length; go.disabled=ids.length<2}
  function sync(){history.replaceState(null,'',ids.length?'?ids='+ids.join(','):location.pathname); drawAvail(); drawSel()}
  function doAdd(list){list=list||picked(avail); list.forEach(function(id){if(ids.length<MAX&&ids.indexOf(id)<0) ids.push(id)}); sync(); if(ids.length>=MAX) ac.textContent=T.full}
  function doRm(list){list=list||picked(sel); ids=ids.filter(function(x){return list.indexOf(x)<0}); sync()}
  function wire(list,dbl){
    var last=null;
    list.addEventListener('click',function(e){var li=e.target.closest('li[data-id]'); if(!li) return;
      var items=[].slice.call(list.querySelectorAll('li[data-id]'));
      if(e.shiftKey&&last){var a=items.indexOf(last),b=items.indexOf(li); items.slice(Math.min(a,b),Math.max(a,b)+1).forEach(function(x){x.setAttribute('aria-selected','true')})}
      else li.setAttribute('aria-selected',li.getAttribute('aria-selected')==='true'?'false':'true');
      last=li; buttons()});
    list.addEventListener('dblclick',function(e){var li=e.target.closest('li[data-id]'); if(li) dbl([li.dataset.id])});
    list.addEventListener('keydown',function(e){var items=[].slice.call(list.querySelectorAll('li[data-id]')); if(!items.length) return;
      var cur=list.querySelector('li.focus'), i=items.indexOf(cur);
      if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault(); if(cur) cur.classList.remove('focus');
        i=Math.max(0,Math.min(items.length-1,i+(e.key==='ArrowDown'?1:-1))); items[i].classList.add('focus'); items[i].scrollIntoView({block:'nearest'});
        list.setAttribute('aria-activedescendant','')}
      else if(e.key===' '&&cur){e.preventDefault(); cur.click()}
      else if(e.key==='Enter'){e.preventDefault(); var p=picked(list); dbl(p.length?p:(cur?[cur.dataset.id]:[]))}});
  }
  wire(avail,doAdd); wire(sel,doRm);
  add.onclick=function(){doAdd()}; rm.onclick=function(){doRm()};
  document.getElementById('pk-clear').onclick=function(){ids=[];sync();out.innerHTML=''};
  go.onclick=compare;
  q.addEventListener('input',drawAvail);
  q.addEventListener('keydown',function(e){if(e.key==='ArrowDown'){e.preventDefault();avail.focus();var f=avail.querySelector('li[data-id]');if(f){f.classList.add('focus')}}
    if(e.key==='Enter'){e.preventDefault();var f=avail.querySelector('li[data-id]'); if(f&&avail.querySelectorAll('li[data-id]').length===1) doAdd([f.dataset.id])}});
  [].slice.call(document.querySelectorAll('.seg button')).forEach(function(b){b.onclick=function(){filter=b.dataset.f;
    document.querySelectorAll('.seg button').forEach(function(x){x.setAttribute('aria-pressed',x===b?'true':'false')}); drawAvail()}});
  function best(vals,hib){var nums=vals.filter(function(v){return v!=null}); if(nums.length<2||hib==null) return null;
    return hib?Math.max.apply(null,nums):Math.min.apply(null,nums)}
  function row(label,vals,unit,hib,extra){var b=best(vals,hib);
    return '<tr><th scope="row">'+label+'</th>'+vals.map(function(v){var isB=b!=null&&v===b;
      return '<td'+(isB?' class="best" title="'+T.best+'"':'')+'>'+fmt(v,unit)+(isB?' <span class="sr-only">('+T.best+')</span>':'')+'</td>'}).join('')+(extra||'')+'</tr>'}
  function compare(){
    if(ids.length<2){out.innerHTML='';return}
    var ri=relSel&&relSel.value!==''?+relSel.value:null;
    Promise.all(ids.map(function(id){return cache[id]||(cache[id]=fetch('/data/hospital/'+id+'.json').then(function(r){return r.json()}))}))
    .then(function(hs){ if(ri==null) return hs;
      return Promise.all(hs.map(function(h){return hcache[h.id]||(hcache[h.id]=fetch('/api/v1/history/'+h.id+'.json').then(function(r){return r.ok?r.json():{values:{}}}).catch(function(){return {values:{}}}))}))
      .then(function(hist){return hs.map(function(h,k){var vals=hist[k].values||{};
        function at(id){var best=null;(vals[id]||[]).forEach(function(e){if(e[0]<=ri) best=e});return best}
        var c=JSON.parse(JSON.stringify(h)); var so=at('STAR_OVERALL'); c.overall_rating=so?so[2]:null;
        c.measures=h.measures.map(function(m){var e=at(m.id); return Object.assign({},m,{v:e?e[2]:null,tx:null,nat:null})});
        if(c.facts){c.facts.recommend=(function(){var e=at('H_RECMND_DY');return e?e[2]:null})(); c.facts.margin=null; c.facts.pay=null}
        return c})})})
    .then(function(hs){
      var cols=hs.length, head='<thead><tr><th scope="col">'+T.m+'</th>'+hs.map(function(h){return '<th scope="col"><a href="'+pre+esc(h.url)+'">'+esc(h.name)+'</a>'+
        '<button type="button" class="x" data-rm="'+h.id+'" aria-label="'+T.rm+' '+esc(h.name)+'">×</button></th>'}).join('')+'<th scope="col" class="ref">'+T.tx+'</th><th scope="col" class="ref">'+T.nat+'</th></tr></thead>';
      var blank='<td class="ref"></td><td class="ref"></td>';
      var f=function(k){return hs.map(function(h){return h.facts?h.facts[k]:null})};
      var html='<div class="cmp-tools"><button type="button" class="btn ghost" id="cmp-copy">'+T.copy+'</button> <button type="button" class="btn ghost" onclick="window.print()">'+T.print+'</button></div>';
      html+='<div class="tscroll"><table class="cmp">'+head+'<tbody>';
      html+='<tr class="grp"><th colspan="'+(cols+3)+'" scope="colgroup">'+T.facts+'</th></tr>';
      html+=row(T.city,f('city'),null,null,blank)+row(T.county,f('county'),null,null,blank)+row(T.type,f('type').map(function(v){return names[v]||v}),null,null,blank)+
        row(T.er,f('er').map(function(v){return v==null?null:(v==='Yes'?T.yes:T.no)}),null,null,blank)+row(T.beds,f('beds').map(function(v){return v==null?null:Math.round(v)}),null,null,blank)+
        row(T.rural,f('rural').map(function(v){return names[v]||v}),null,null,blank)+row(T.near,f('nearest_er'),null,null,blank)+
        row(T.ov,hs.map(function(h){return h.overall_rating}),'stars',true,blank)+row(T.rec,f('recommend'),'percent',true,blank);
      html+='<tr class="grp"><th colspan="'+(cols+3)+'" scope="colgroup">'+T.fin+'</th></tr>';
      html+=row(T.margin,f('margin'),'percent',true,blank)+row(T.pay,f('pay'),'money',null,blank);
      domains.forEach(function(dm){
        var ms={}, order=[];
        hs.forEach(function(h){h.measures.forEach(function(m){if(m.d===dm[0]&&!ms[m.id]){ms[m.id]=m;order.push(m.id)}})});
        if(!order.length) return;
        order.sort(function(a,b){return ms[a].order-ms[b].order});
        html+='<tr class="grp"><th colspan="'+(cols+3)+'" scope="colgroup">'+esc(es?(names[dm[1]]||dm[1]):dm[1])+'</th></tr>';
        order.forEach(function(id){var m=ms[id];
          var vals=hs.map(function(h){var x=h.measures.find(function(y){return y.id===id});return x?x.v:null});
          html+=row(esc(names[m.name]||m.name),vals,m.unit,m.hib,'<td class="ref">'+fmt(m.tx,m.unit)+'</td><td class="ref">'+fmt(m.nat,m.unit)+'</td>')});
      });
      out.innerHTML=html+'</tbody></table></div>';
      out.querySelectorAll('[data-rm]').forEach(function(b){b.onclick=function(){doRm([b.dataset.rm]);compare()}});
      document.getElementById('cmp-copy').onclick=function(e){navigator.clipboard&&navigator.clipboard.writeText(location.href).then(function(){e.target.textContent=T.copied})};
      out.scrollIntoView({behavior:'smooth',block:'start'});
    });
  }
  if(relSel){ fetch('/data/releases.json').then(function(r){return r.json()}).then(function(rs){releases=rs;
      if(rs.length<2) return; relSel.options[0].textContent=(es?'Publicación actual de CMS (':'Current CMS release (')+dmon(rs[rs.length-1])+')';
      for(var i=rs.length-2;i>=0;i--){var o=document.createElement('option');o.value=i;o.textContent=(es?'Publicación de ':'')+dmon(rs[i])+(es?'':' release');relSel.appendChild(o)}
      document.getElementById('cmp-period').hidden=false;});
    relSel.addEventListener('change',function(){relNote.textContent=relSel.value===''?'':(es?'Valores tal como CMS los publicó en esa fecha. Las finanzas y las cifras de Texas y nacionales solo están en la publicación actual.':'Values as CMS published them in that release. Finances and Texas and national figures are shown for the current release only.');
      if(ids.length>=2) compare();});
  }
  fetch(app.dataset.index).then(function(r){return r.json()}).then(function(d){
    index=d.sort(function(a,b){return a.name.localeCompare(b.name)}); index.forEach(function(h){h._s=norm(h.name+' '+h.city+' '+h.county+' '+h.id); byId[h.id]=h});
    ids=ids.filter(function(id){return byId[id]}); sync(); if(ids.length>=2) compare();
  });
})();
