(function(){
  var el=document.getElementById('app');
  firebase.initializeApp({apiKey:el.dataset.apiKey,authDomain:el.dataset.authDomain,projectId:el.dataset.project});
  var auth=firebase.auth(), poll=null, loaded={};
  function $(id){return document.getElementById(id)}
  function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
  function n(v){return v==null||v===''?'–':Number(v).toLocaleString('en-US')}
  function ct(ts){ if(!ts) return '–'; var d=new Date(ts); if(isNaN(d)) return esc(ts);
    return '<span title="'+esc(d.toISOString())+' UTC">'+d.toLocaleString('en-US',{timeZone:'America/Chicago',dateStyle:'medium',timeStyle:'short'})+' CT</span>' }
  function badge(s){ var c={'success':'ok','no change':'ok','up to date':'ok','loaded':'ok','unchanged':'ok','partial':'warn','new data available':'info',
      'running':'warn','queued':'warn','failed':'bad','disabled':''}[s]; if(c===undefined) c=/error|fail/.test(s||'')?'bad':'';
    return '<span class="badge '+c+'">'+esc(s||'–')+'</span>' }
  function api(path,opt){ opt=opt||{}; return auth.currentUser.getIdToken().then(function(t){
      opt.headers=Object.assign({'Authorization':'Bearer '+t,'Content-Type':'application/json'},opt.headers||{});
      return fetch('/admin/api'+path,opt)}).then(function(r){return r.json().then(function(j){if(!r.ok) throw new Error(j.error||j.detail||r.status); return j})}) }
  $('btn-signin').onclick=function(){ auth.signInWithPopup(new firebase.auth.GoogleAuthProvider()).catch(function(e){$('signin-err').hidden=false;$('signin-err').textContent=e.message}) };
  $('btn-out').onclick=function(){auth.signOut()};
  auth.onAuthStateChanged(function(u){ if(!u){$('signin').hidden=false;$('console').hidden=true;return}
    $('who').textContent=u.email; api('/status').then(function(){ $('signin').hidden=true;$('console').hidden=false;refresh();costs();go(location.hash.slice(1)||'overview') })
    .catch(function(e){ $('signin-err').hidden=false; $('signin-err').textContent='Access refused: '+e.message }) });
  var titles={overview:'Overview',loads:'Data loads',sources:'Sources',costs:'Costs and limits',qa:'Public Q&A',review:'Data review'};
  function go(p){ if(!titles[p]) p='overview';
    document.querySelectorAll('section.panel').forEach(function(s){s.classList.toggle('on',s.id==='p-'+p)});
    document.querySelectorAll('aside nav a').forEach(function(a){a.classList.toggle('on',a.dataset.p===p)});
    $('ptitle').textContent=titles[p];
    if(p==='costs'&&!loaded.usage){loaded.usage=1;usage()} }
  document.addEventListener('click',function(e){var a=e.target.closest('a[data-p]'); if(a){e.preventDefault();history.replaceState(null,'','#'+a.dataset.p);go(a.dataset.p)}});
  function setBusy(b){ document.querySelectorAll('button[data-mode]').forEach(function(x){x.disabled=b}) }
  function runTable(rs,full){
    return '<table><thead><tr><th>Started</th><th>Mode</th><th>Status</th>'+(full?'<th>By</th>':'')+'<th class="num">Seconds</th><th class="num">Datasets loaded / skipped / failed</th>'+
      (full?'<th class="num">Rows ins / upd / del</th>':'')+'<th>Published</th></tr></thead><tbody>'+
      rs.map(function(r){return '<tr><td><a href="#loads" data-run="'+esc(r.run_id)+'">'+ct(r.started_at)+'</a></td><td>'+esc(r.mode)+'</td><td>'+badge(r.status)+'</td>'+
        (full?'<td>'+esc(r.triggered_by||r.trigger_type)+'</td>':'')+'<td class="num">'+n(r.duration_seconds)+'</td><td class="num">'+
        n(r.datasets_loaded)+' / '+n(r.datasets_skipped)+' / '+n(r.datasets_failed)+'</td>'+
        (full?'<td class="num">'+n(r.rows_inserted)+' / '+n(r.rows_updated)+' / '+n(r.rows_deleted)+'</td>':'')+'<td>'+(r.site_published?'<span class="badge ok">Yes</span>':'<span class="badge">No</span>')+'</td></tr>'}).join('')+'</tbody></table>' }
  function refresh(){
    api('/status').then(function(s){ var l=s.last_load||{}, r=s.latest_run||{};
      $('kpis').innerHTML=[['Data loaded',ct(l.data_loaded_at),''],['CMS release',esc(l.source_release_date||'–'),''],['Hospitals',n(l.hospitals),'Texas, all types'],
        ['Rows loaded',n(l.total_rows),'Across all datasets'],['Last checked',ct(s.last_checked),'Monthly on the 5th, 7 AM CT'],['Last run',badge(r.status),esc(r.mode||'')]]
        .map(function(x){return '<div class="kpi"><div class="l">'+x[0]+'</div><div class="v">'+x[1]+'</div><div class="s">'+x[2]+'</div></div>'}).join('');
      var running=r.status==='running'||r.status==='queued'; setBusy(running);
      $('live').innerHTML=running?'<span class="dot run"></span>Run in progress':'<span class="dot"></span>Idle';
      if(running){ $('run-msg').innerHTML='<div class="msg info"><b>Run in progress.</b> '+esc(r.current_step)+' <span class="muted">('+esc(r.run_id)+')</span></div>';
        if(!poll) poll=setInterval(refresh,5000) }
      else { if(poll){clearInterval(poll);poll=null}
        if(r.run_id){ var cls=r.status==='failed'?'bad':'ok';
          $('run-msg').innerHTML='<div class="msg '+cls+'"><b>Last run '+esc(r.status)+'.</b> '+esc(r.message)+
          (r.status==='failed'?' The live site was not changed.':'')+' <a href="#loads" data-run="'+esc(r.run_id)+'">Details</a></div>' } }
      var rv=(s.needs_review||[]);
      $('review').innerHTML=(rv.length? '<p>Measures CMS published that are not in the measure dictionary. They stay hidden from pages until added to <code>measure_dim.csv</code>.</p><table><thead><tr><th>Measure</th><th>Official name</th></tr></thead><tbody>'+
        rv.map(function(m){return '<tr><td>'+esc(m.measure_id)+'</td><td>'+esc(m.official_name)+'</td></tr>'}).join('')+'</tbody></table>':'<p class="muted">Nothing to review.</p>')+
        ((s.schema_changes||[]).length?'<h3>Schema changes in the last run</h3><ul>'+s.schema_changes.map(function(d){return '<li>'+esc(d.title)+': '+esc(d.schema_changes)+'</li>'}).join('')+'</ul>':'');
    });
    api('/runs').then(function(rs){ $('runs').innerHTML=runTable(rs,true); $('runs-mini').innerHTML=runTable(rs.slice(0,5),false) });
  }
  document.addEventListener('click',function(e){ var a=e.target.closest('[data-run]'); if(!a) return; e.preventDefault(); go('loads');
    $('detail').innerHTML='<p class="muted">Loading…</p>';
    api('/runs/'+a.dataset.run).then(function(d){
      $('detail').innerHTML='<p>'+badge(d.run.status)+' <b>'+esc(d.run.run_id)+'</b> '+esc(d.run.message)+'</p><table><thead><tr><th>Dataset</th><th>Status</th><th>Source modified</th><th class="num">File MB</th><th class="num">Rows in file</th><th class="num">Texas rows</th><th class="num">Ins / upd / del / same</th><th>Schema changes</th><th>Error</th></tr></thead><tbody>'+
      d.datasets.map(function(x){return '<tr><td>'+esc(x.title)+'</td><td>'+badge(x.status)+'</td><td>'+esc(x.source_modified)+'</td><td class="num">'+(x.file_bytes?(x.file_bytes/1048576).toFixed(1):'–')+'</td><td class="num">'+n(x.rows_in_file)+'</td><td class="num">'+n(x.rows_state)+'</td><td class="num">'+
      n(x.rows_inserted)+' / '+n(x.rows_updated)+' / '+n(x.rows_deleted)+' / '+n(x.rows_unchanged)+'</td><td>'+esc(x.schema_changes)+'</td><td>'+esc(x.error_message)+'</td></tr>'}).join('')+'</tbody></table>' }) });
  document.querySelectorAll('button[data-mode]').forEach(function(b){ b.onclick=function(){
    var mode=b.dataset.mode;
    if(mode==='force'&&!confirm('Reload every dataset from the source, even unchanged ones?')) return;
    setBusy(true);
    api('/runs',{method:'POST',body:JSON.stringify({mode:mode,override_row_check:$('override').checked})})
      .then(function(){ refresh() }).catch(function(e){ $('run-msg').innerHTML='<div class="msg bad">'+esc(e.message)+'</div>'; setBusy(false) }) } });
  $('btn-sources').onclick=function(){ $('sources').innerHTML='<p class="muted">Reading the CMS catalog…</p>';
    api('/sources').then(function(rows){ $('sources').innerHTML='<table><thead><tr><th>Dataset</th><th>State</th><th>Source modified</th><th>Loaded modified</th><th class="num">Texas rows</th><th>Last result</th></tr></thead><tbody>'+
      rows.map(function(r){return '<tr><td>'+esc(r.title)+'<br><small class="muted">'+esc(r.dataset_id)+(r.required?' · required':'')+'</small></td><td>'+badge(r.state)+'</td><td>'+esc(r.source_modified||'–')+'</td><td>'+esc(r.loaded_modified||'–')+'</td><td class="num">'+n(r.state_rows)+'</td><td>'+badge(r.last_result)+'</td></tr>'}).join('')+'</tbody></table>' }) };
  function meter(label,pct,used,lim,unit){ var c=pct>=80?'red':pct>=50?'amber':'';
    return '<div style="margin-bottom:14px"><div style="display:flex;justify-content:space-between"><b>'+label+'</b><span class="muted">'+used+' of '+lim+' ('+pct+'%)</span></div><div class="meter '+c+'"><span style="width:'+Math.max(Math.min(pct,100),.5)+'%"></span></div></div>' }
  function usage(){ api('/usage').then(function(u){
    $('usage').innerHTML=meter('Storage',u.storage_pct,(u.storage_bytes/1048576).toFixed(1)+' MB',(u.storage_limit/1073741824).toFixed(0)+' GiB')+
      meter('Queries this month',u.query_pct,(u.query_bytes_month/1048576).toFixed(1)+' MB',(u.query_limit/1099511627776).toFixed(0)+' TiB') }) }
  function costs(){ api('/costs').then(function(c){
    var b=c.billing.enabled, bs=b==null?'<span class="badge">Unknown</span>':b?'<span class="badge ok">Billing linked</span>':'<span class="badge bad">Billing unlinked (site offline)</span>';
    $('guard').innerHTML='<p><b>$'+c.budget_usd.toFixed(0)+' monthly budget</b> '+bs+'</p><p class="muted">Email alerts at '+c.alerts.join('%, ')+'%. '+esc(c.cutoff)+', which takes the site offline until it is relinked.</p>'+
      '<p class="muted">Everything runs inside Google\'s free tiers; expected cost is $0.</p><a href="#costs" data-p="costs">Costs and limits</a>';
    $('budget').innerHTML='<div class="kpis"><div class="kpi"><div class="l">Monthly budget</div><div class="v">$'+c.budget_usd.toFixed(2)+'</div><div class="s">Alerts at '+c.alerts.join(', ')+'%</div></div>'+
      '<div class="kpi"><div class="l">Billing status</div><div class="v">'+bs+'</div><div class="s">'+esc(c.project)+'</div></div>'+
      '<div class="kpi"><div class="l">Automatic cutoff</div><div class="v"><span class="badge ok">Armed</span></div><div class="s">Unlinks billing at 100%</div></div></div>'+
      '<p class="muted">See actual spend in the <a href="https://console.cloud.google.com/billing" target="_blank" rel="noopener">Google Cloud billing console</a>.</p>';
    $('free').innerHTML='<table><thead><tr><th>Service</th><th>Free allowance</th></tr></thead><tbody>'+c.free_tier.map(function(f){return '<tr><td>'+esc(f.service)+'</td><td>'+esc(f.limit)+'</td></tr>'}).join('')+'</tbody></table>';
    var q=c.qa, pct=Math.round(100*q.today/q.daily_cap);
    $('qa').innerHTML='<p>'+(q.enabled?'<span class="badge ok">On</span>':'<span class="badge bad">Off: no API key</span>')+' '+esc(q.tier)+', model <code>'+esc(q.model)+'</code>.</p>'+
      meter('Questions today (this instance)',pct,n(q.today),n(q.daily_cap))+
      '<p class="muted">Limits: '+n(q.daily_cap)+' questions a day for the whole site and '+n(q.per_visitor_hour)+' an hour per visitor. Questions are not stored. Answers use only the site\'s published CSV files. Because the key is on the free tier, Google may use questions to improve its products; the public page says so.</p>'+
      '<p><a href="'+esc(c.site_url)+'/ask/" target="_blank" rel="noopener">Open the public Ask page ↗</a></p>';
  }) }
})();
