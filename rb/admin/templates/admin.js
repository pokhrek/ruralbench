(function(){
  var el=document.getElementById('app');
  firebase.initializeApp({apiKey:el.dataset.apiKey,authDomain:el.dataset.authDomain,projectId:el.dataset.project});
  var auth=firebase.auth(), poll=null;
  function $(id){return document.getElementById(id)}
  function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
  function ct(ts){ if(!ts) return '–'; var d=new Date(ts); if(isNaN(d)) return esc(ts);
    return '<span title="'+esc(d.toISOString())+' UTC">'+d.toLocaleString('en-US',{timeZone:'America/Chicago',dateStyle:'medium',timeStyle:'short'})+' CT</span>' }
  function api(path,opt){ opt=opt||{}; return auth.currentUser.getIdToken().then(function(t){
      opt.headers=Object.assign({'Authorization':'Bearer '+t,'Content-Type':'application/json'},opt.headers||{});
      return fetch('/admin/api'+path,opt)}).then(function(r){return r.json().then(function(j){if(!r.ok) throw new Error(j.error||j.detail||r.status); return j})}) }
  $('btn-signin').onclick=function(){ auth.signInWithPopup(new firebase.auth.GoogleAuthProvider()).catch(function(e){$('signin-err').hidden=false;$('signin-err').textContent=e.message}) };
  auth.onAuthStateChanged(function(u){ if(!u){$('signin').hidden=false;$('console').hidden=true;return}
    $('who').textContent=u.email; api('/status').then(function(){ $('signin').hidden=true;$('console').hidden=false;refresh();usage() })
    .catch(function(e){ $('signin-err').hidden=false; $('signin-err').textContent='Access refused: '+e.message }) });
  function setBusy(b){ document.querySelectorAll('button[data-mode]').forEach(function(x){x.disabled=b}) }
  function refresh(){
    api('/status').then(function(s){ var l=s.last_load||{}, r=s.latest_run||{};
      $('status').innerHTML=[['Data loaded',ct(l.data_loaded_at)],['CMS release',esc(l.source_release_date||'–')],['Last checked',ct(s.last_checked)],
        ['Last run',esc(r.status||'–')],['Hospitals',esc(l.hospitals||'–')],['Total rows',esc(l.total_rows||'–')]]
        .map(function(x){return '<div class="card"><span class="k">'+x[0]+'</span><b>'+x[1]+'</b></div>'}).join('');
      var running=r.status==='running'||r.status==='queued'; setBusy(running);
      if(running){ $('run-msg').innerHTML='<div class="msg info">Run '+esc(r.run_id)+' in progress: '+esc(r.current_step)+'</div>';
        if(!poll) poll=setInterval(refresh,5000) }
      else { if(poll){clearInterval(poll);poll=null}
        if(r.run_id){ var cls=r.status==='failed'?'bad':'ok';
          $('run-msg').innerHTML='<div class="msg '+cls+'">Last run '+esc(r.status)+': '+esc(r.message)+
          (r.status==='failed'?' The live site was not changed.':'')+' <a href="#" data-run="'+esc(r.run_id)+'">Run detail</a></div>' } }
      $('review').innerHTML=(s.needs_review||[]).length? '<p>Measures not in the measure dictionary (hidden from pages until added to measure_dim.csv):</p><ul>'+
        s.needs_review.map(function(m){return '<li>'+esc(m.measure_id)+': '+esc(m.official_name)+'</li>'}).join('')+'</ul>':'<p>Nothing to review.</p>';
      if((s.schema_changes||[]).length) $('review').innerHTML+='<p>Schema changes in the last run:</p><ul>'+s.schema_changes.map(function(d){return '<li>'+esc(d.title)+': '+esc(d.schema_changes)+'</li>'}).join('')+'</ul>';
    });
    api('/runs').then(function(rs){
      $('runs').innerHTML='<table><thead><tr><th>Started</th><th>By</th><th>Mode</th><th>Status</th><th>Seconds</th><th>Loaded/skipped/failed</th><th>Inserted/updated/deleted</th><th>Published</th></tr></thead><tbody>'+
      rs.map(function(r){return '<tr><td><a href="#" data-run="'+esc(r.run_id)+'">'+ct(r.started_at)+'</a></td><td>'+esc(r.triggered_by)+'</td><td>'+esc(r.mode)+'</td><td>'+esc(r.status)+'</td><td>'+esc(r.duration_seconds)+'</td><td>'+
        esc(r.datasets_loaded)+' / '+esc(r.datasets_skipped)+' / '+esc(r.datasets_failed)+'</td><td>'+esc(r.rows_inserted)+' / '+esc(r.rows_updated)+' / '+esc(r.rows_deleted)+'</td><td>'+(r.site_published?'Yes':'No')+'</td></tr>'}).join('')+'</tbody></table>';
    });
  }
  document.addEventListener('click',function(e){ var a=e.target.closest('[data-run]'); if(!a) return; e.preventDefault();
    api('/runs/'+a.dataset.run).then(function(d){
      $('detail').innerHTML='<p>Run '+esc(d.run.run_id)+' ('+esc(d.run.status)+'): '+esc(d.run.message)+'</p><table><thead><tr><th>Dataset</th><th>Status</th><th>Source modified</th><th>File bytes</th><th>Rows in file</th><th>Texas rows</th><th>Ins/upd/del/same</th><th>Schema changes</th><th>Error</th></tr></thead><tbody>'+
      d.datasets.map(function(x){return '<tr><td>'+esc(x.title)+'</td><td>'+esc(x.status)+'</td><td>'+esc(x.source_modified)+'</td><td>'+esc(x.file_bytes)+'</td><td>'+esc(x.rows_in_file)+'</td><td>'+esc(x.rows_state)+'</td><td>'+
      esc(x.rows_inserted)+'/'+esc(x.rows_updated)+'/'+esc(x.rows_deleted)+'/'+esc(x.rows_unchanged)+'</td><td>'+esc(x.schema_changes)+'</td><td>'+esc(x.error_message)+'</td></tr>'}).join('')+'</tbody></table>' }) });
  document.querySelectorAll('button[data-mode]').forEach(function(b){ b.onclick=function(){
    var mode=b.dataset.mode;
    if(mode==='force'&&!confirm('Reload every dataset from the source, even unchanged ones?')) return;
    setBusy(true);
    api('/runs',{method:'POST',body:JSON.stringify({mode:mode,override_row_check:$('override').checked})})
      .then(function(){ refresh() }).catch(function(e){ $('run-msg').innerHTML='<div class="msg bad">'+esc(e.message)+'</div>'; setBusy(false) }) } });
  $('btn-sources').onclick=function(){ $('sources').textContent='Reading the CMS catalog…';
    api('/sources').then(function(rows){ $('sources').innerHTML='<table><thead><tr><th>Dataset</th><th>Source modified</th><th>Loaded modified</th><th>State</th><th>Texas rows</th><th>Last result</th></tr></thead><tbody>'+
      rows.map(function(r){return '<tr><td>'+esc(r.title)+' <small>'+esc(r.dataset_id)+'</small></td><td>'+esc(r.source_modified)+'</td><td>'+esc(r.loaded_modified)+'</td><td>'+esc(r.state)+'</td><td>'+esc(r.state_rows)+'</td><td>'+esc(r.last_result)+'</td></tr>'}).join('')+'</tbody></table>' }) };
  function usage(){ api('/usage').then(function(u){ function m(label,pct,used,lim){ var c=pct>=80?'red':pct>=50?'amber':'';
      return '<p>'+label+': '+(used/1048576).toFixed(1)+' MB of '+(lim/1073741824).toFixed(0)+' GiB ('+pct+'%)</p><div class="meter '+c+'"><span style="width:'+Math.min(pct,100)+'%"></span></div>' }
    $('usage').innerHTML=m('BigQuery storage',u.storage_pct,u.storage_bytes,u.storage_limit)+m('BigQuery queries this month',u.query_pct,u.query_bytes_month,u.query_limit) }) }
})();
