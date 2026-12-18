(function(){
  var f=document.getElementById('map-controls'), m=document.getElementById('map'); if(!f||!m) return; f.hidden=false;
  var paths=m.querySelectorAll('path');
  document.getElementById('layer').addEventListener('change',function(e){var k=e.target.value;
    paths.forEach(function(p){p.setAttribute('class','c'+p.dataset[k])})});
  document.getElementById('only-rural').addEventListener('change',function(e){m.classList.toggle('hide-other',e.target.checked)});
})();
