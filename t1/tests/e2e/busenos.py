"""What every control of the page shows in one state of the engraver: read the same way for the state table
(planas/tinylaser-busenu-lentele) and for the test that checks it (test_busenos.py).

A button reads as '-' (hidden), 'grey' (disabled or in a locked part) or 'on', with its label when it changes, and
'orange' when it is the main one (not .sec). A section of Control reads 'open' / 'closed', with 'locked' or 'pinned'.
A page of the other tabs reads 'locked' or 'free'.
"""

ELEMENTS = [
    ('home', 'Home'), ('fire', 'Beam on'), ('frame', 'Frame'), ('arrows', 'Arrows'), ('steps', 'Steps'),
    ('cal', 'Move / Calibrate'), ('drag', 'Drag the head'), ('mode', '1 Head and beam'), ('job', '2 Job'),
    ('run', 'Start / Pause'), ('stop', 'Stop'), ('image', 'Image'), ('files', 'Files'), ('settings', 'Settings'),
]

READ = r"""(()=>{
const lab=e=>(e.textContent||'').replace(/\s+/g,' ').trim().replace(/ · \d+ s$/,' · N s');
const btn=(s,withLabel)=>{const e=document.querySelector(s);if(!e||getComputedStyle(e).display==='none')return'-';
  const off=e.disabled||!!e.closest('[inert]');let v=off?'grey':'on';
  if(!off&&e.classList.contains('b')&&!e.classList.contains('sec'))v+=' orange';
  if(e.classList.contains('stopping'))v+=' red';
  return withLabel?v+' "'+lab(e)+'"':v};
const sec=s=>{const d=document.querySelector(s);let v=d.open?'open':'closed';if(d.classList.contains('locked'))v+=' locked';if(d.classList.contains('pinned'))v+=' pinned';return v};
const page=s=>[...document.querySelectorAll(s)].every(c=>c.inert)?'locked':[...document.querySelectorAll(s)].some(c=>c.inert)?'part':'free';
return{home:btn('#bHome',1),fire:btn('#bFire',1),frame:btn('#bFrame',1),
  arrows:btn(".jog button[data-j='X1']"),steps:btn('#steps button[data-s="1"]'),cal:btn("#modes button[data-m='cal']"),
  drag:typeof handCan==='function'&&handCan()?'yes':'no',mode:sec('#cMode'),job:sec('#cJob'),
  run:btn('#bRun',1),stop:btn('#bStop'),image:page('#p-img .imSet, #p-img .imPv'),files:page('#p-files .card'),settings:page('#p-set .card')}
})()"""


def read(p):
    return p.js(READ)
