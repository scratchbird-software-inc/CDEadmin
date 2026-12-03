(function(){
function rows(t){return Array.prototype.slice.call(t.querySelectorAll('.n'));}
function layout(t){var r=rows(t),hide=-1;r.forEach(function(n){var d=+n.dataset.d;
 if(hide>=0&&d>hide){n.classList.add('hid');return;} hide=-1;n.classList.remove('hid');
 if(n.dataset.t==='1'&&n.dataset.o==='0'){hide=d;}});
 var vis=r.filter(function(n){return !n.classList.contains('hid');});
 r.forEach(function(n){var s=n.querySelector('.slot');if(!s)return;var i=vis.indexOf(n);
  var open=n.dataset.t==='1'&&n.dataset.o==='1'&&i>=0&&vis[i+1]&&+vis[i+1].dataset.d>+n.dataset.d;s.classList.toggle('stem',!!open);});}
document.querySelectorAll('.tree').forEach(function(t){layout(t);
 t.addEventListener('click',function(ev){var n=ev.target.closest('.n');if(!n)return;
  var g=ev.target.closest('.tg');
  if(g){n.dataset.o=n.dataset.o==='1'?'0':'1';g.textContent=n.dataset.o==='1'?'−':'+';layout(t);return;}
  rows(t).forEach(function(x){x.classList.remove('sel');});n.classList.add('sel');});});
})();