"""Keyboard control: arrow keys move a cursor over whatever is on screen (cell by cell in a table), Enter opens it, and the search list is walked with the arrows. Used by webpage.py."""

KEYS = [("Arrow keys", "Move the cursor; in a table, one cell at a time"), ("Enter", "Open or press what the cursor is on"), ("/", "Search a stock, then ↑ ↓ and Enter"),
        ("Number keys", "Go to a tab: 1 is Today, 2 is Stocks, and so on"), ("Backspace", "From a stock, go back to the list you came from"), ("← → on the price chart", "Read it day by day"),
        ("Ctrl + arrow", "Jump to the edge of a table"), ("Home, End", "First or last column of a table"), ("Ctrl + C", "Copy the cell the cursor is on"),
        ("Enter on a dropdown", "Choose with ↑ ↓, then Enter again"), ("Page Up, Page Down", "Scroll"), ("Esc", "Close, or put the cursor away"), ("?", "Show this list")]

BUTTON = '<button type="button" id="kbbtn" aria-label="Keyboard shortcuts" title="Keyboard shortcuts (press ?)">?</button>'
DIALOG = ('<dialog id="kbhelp" aria-labelledby="kbhelpt"><form method="dialog"><h2 id="kbhelpt">Keyboard</h2><button class="seg">Close</button></form><dl>'
          + "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in KEYS) + "</dl></dialog>")

CSS = r"""
.kbc:focus{outline:2px solid var(--ac);outline-offset:1px}td.kbc:focus,th.kbc:focus{outline-offset:-2px}select.kbe:focus{outline-width:3px;background:var(--raise)}a.peerdot.kbc:focus circle{stroke:var(--ac);stroke-width:2}
#chartbox{position:relative}.kbro{position:absolute;top:7px;right:10px;max-width:72%;padding:4px 8px;background:var(--raise);border:1px solid var(--line2);font-size:12px;font-variant-numeric:tabular-nums}
#list .li.kb{background:var(--raise);box-shadow:inset 3px 0 0 var(--ac)}
#kbbtn{display:none;width:34px;height:34px;padding:0;font:700 14px var(--sans);color:var(--ink);background:var(--panel);border:1px solid var(--line2);border-radius:3px;cursor:pointer}#kbbtn:hover{background:var(--raise)}#kbbtn:focus-visible{outline:2px solid var(--ac);outline-offset:1px}@media(hover:hover) and (pointer:fine){#kbbtn{display:block}}
#kbhelp{width:min(520px,92vw);background:var(--panel);color:var(--ink);border:1px solid var(--line2);box-shadow:0 12px 30px var(--shadow);padding:16px 20px}#kbhelp form{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}#kbhelp h2{margin:0;font-size:19px}#kbhelp dl{margin:0}#kbhelp dl div{display:grid;grid-template-columns:170px 1fr;gap:12px;padding:6px 0;border-top:1px solid var(--line);font-size:13px}#kbhelp dt{font-weight:700}#kbhelp dd{margin:0;color:var(--mut)}
"""

JS = r"""
/* ---------- keyboard ---------- */
/* The search list: the arrows move a highlight, Enter opens it. With nothing typed the highlight starts on the open stock, so an arrow and Enter steps to the next one. */
{const q=document.getElementById('q'),box=document.getElementById('list');let at=-1;
 const rows=()=>box.querySelectorAll('.li[data-s]');
 const mark=i=>{const r=rows();box.querySelector('.li.kb')?.classList.remove('kb');at=r.length?Math.max(0,Math.min(r.length-1,i)):-1;const x=r[at];if(!x){q.removeAttribute('aria-activedescendant');return}x.classList.add('kb');q.setAttribute('aria-activedescendant',x.id);x.scrollIntoView({block:'nearest'})};
 const fresh=()=>{const r=rows();r.forEach((x,i)=>{x.id='li-'+i;x.setAttribute('role','option')});mark(q.value.trim()?0:Math.max(0,[...r].findIndex(x=>x.dataset.s===cur)))};
 q.setAttribute('role','combobox');q.setAttribute('aria-controls','list');q.setAttribute('aria-autocomplete','list');box.setAttribute('role','listbox');box.setAttribute('aria-label','Stocks');
 q.addEventListener('input',fresh);q.addEventListener('focus',()=>{q.setAttribute('aria-expanded','true');fresh()});q.addEventListener('blur',()=>q.setAttribute('aria-expanded','false'));
 q.onkeydown=e=>{const step={ArrowDown:1,ArrowUp:-1,PageDown:8,PageUp:-8}[e.key];
  if(step){e.preventDefault();mark(at+step)}
  else if(e.key==='Enter'){const x=rows()[at];if(x){e.preventDefault();pick(x.dataset.s);kbPut(document.getElementById('chartbox'),true)}}
  else if(e.key==='Escape'){e.preventDefault();if(q.value){q.value='';list();fresh()}else q.blur()}
  e.stopPropagation()}}
/* The cursor. It is the browser's own focus, moved by position on screen. */
const KBSEL='button,a[href],a.stk,a[data-jump],a[data-tl],select,input,textarea,summary,td,th,#chartbox',KBIN='button,a[href],a.stk,select,input,summary';
let kbCur=null,kbPos=null,kbBack=null,kbDay=0,kbEdit=null;
const kbSeen=x=>{if(!x||!x.isConnected||(x.checkVisibility&&!x.checkVisibility()))return null;const r=x.getBoundingClientRect();return r.width&&r.height?r:null};
const kbStuck=x=>x.closest('nav.tabs,.tdjump');
function kbTop(){let t=0;document.querySelectorAll('nav.tabs,.tdjump').forEach(x=>{const r=kbSeen(x);if(r&&r.top<100&&r.bottom<innerHeight/2)t=Math.max(t,r.bottom)});return t}
function kbAll(){const P=document.querySelector('.panel:not([hidden])');return [...document.querySelectorAll('header button'),...document.querySelectorAll('nav.tabs button'),...(P?P.querySelectorAll(KBSEL):[])].filter(x=>!x.disabled&&!(/^T[DH]$/.test(x.tagName)&&x.querySelector(KBIN))).map(x=>({x,r:kbSeen(x)})).filter(o=>o.r)}
function kbPut(x,still){if(!x)return;if(!x.matches('button,input,select,textarea,summary,a[href]')&&!x.hasAttribute('tabindex'))x.setAttribute('tabindex','-1');x.classList.add('kbc');
 if(!still){const r=x.getBoundingClientRect(),t=kbTop()+8,b=innerHeight-24;if(!kbStuck(x)||scrollY<5){if(r.top<t)scrollBy(0,r.top-t);else if(r.bottom>b)scrollBy(0,Math.min(r.bottom-b,r.top-t))}x.scrollIntoView({block:'nearest',inline:'nearest'});const r2=x.getBoundingClientRect();if(!kbStuck(x)&&r2.top<t)scrollBy(0,r2.top-t)}
 x.focus({preventScroll:true});kbCur=x;const r=x.getBoundingClientRect();kbPos={x:r.left+r.width/2,y:r.top+scrollY+r.height/2};
 if(x.id==='chartbox')kbDay=0;
 if(x.matches('a.stk[data-s]'))setTimeout(()=>{if(document.activeElement===x)x.dispatchEvent(new FocusEvent('focusin',{bubbles:true}))},80)}
const kbCell=c=>c&&(c.querySelector(KBIN)||c);
/* Inside a table: the next cell, or null at its edge. */
function kbTable(x,k,far){const c=x.closest('td,th');if(!c)return null;const tr=c.parentElement,T=c.closest('table');
 if(k==='ArrowLeft'||k==='ArrowRight'){const d=k==='ArrowRight'?1:-1;if(!far){const n=[...c.querySelectorAll(KBIN)].filter(kbSeen),i=n.indexOf(x);if(i>=0&&n[i+d])return n[i+d]}
  const cs=[...tr.children].filter(kbSeen),i=cs.indexOf(c);return kbCell(far?cs[d>0?cs.length-1:0]:cs[i+d])}
 const rs=[...T.rows].filter(kbSeen),i=rs.indexOf(tr),d=k==='ArrowDown'?1:-1,t=far&&(d>0?i<rs.length-1:i>0)?rs[d>0?rs.length-1:0]:rs[i+d];return t?kbCell(t.children[Math.min(c.cellIndex,t.children.length-1)]):null}
/* Anywhere else: the closest thing in that direction, preferring what lines up. */
function kbNear(r,k,from,all){const v=k==='ArrowUp'||k==='ArrowDown',s=k==='ArrowDown'||k==='ArrowRight'?1:-1,gap=(a0,a1,b0,b1)=>Math.max(0,b0-a1,a0-b1);let best=null,bs=1e18;
 for(const {x,r:c} of all){if(x===from)continue;const d=v?(s>0?c.top-r.bottom:r.top-c.bottom):(s>0?c.left-r.right:r.left-c.right);if(d<-4)continue;
  const off=v?gap(r.left,r.right,c.left,c.right):gap(r.top+3,r.bottom-3,c.top+3,c.bottom-3);if(!v&&off>0)continue;
  const side=v?Math.abs(c.left-r.left):Math.abs((c.top+c.bottom)-(r.top+r.bottom))/2,sc=Math.max(0,d)+off*(v?.6:3)+side*.04;if(sc<bs){bs=sc;best=x}}return best}
function kbMove(k,far){const act=document.activeElement;if(act&&act!==document.body&&act.closest('header,nav.tabs,.panel'))kbCur=act;
 let r=kbSeen(kbCur);if(r){const t=kbTable(kbCur,k,far);if(t){kbPut(t);return}}
 const top=kbTop(),all=kbAll(),stuck=r&&kbStuck(kbCur);let pool=all.filter(o=>{const s=kbStuck(o.x);return !s||s===stuck||scrollY<5});
 if(!r&&kbPos&&kbCur){r={left:kbPos.x,right:kbPos.x,top:kbPos.y-scrollY,bottom:kbPos.y-scrollY}}                       /* what was under the cursor has been redrawn */
 if(!r||(!stuck&&!kbCur.closest('header')&&(r.bottom<top||r.top>innerHeight))){const vis=pool.filter(o=>!kbStuck(o.x)&&!o.x.closest('header')&&o.r.top>=top-2&&o.r.bottom<=innerHeight);
  if(vis.length){const up=r&&k==='ArrowUp';vis.sort((a,b)=>up?b.r.bottom-a.r.bottom:a.r.top-b.r.top||a.r.left-b.r.left);kbPut(vis[0].x);return}
  r={left:0,right:innerWidth,top:k==='ArrowUp'?innerHeight:top,bottom:k==='ArrowUp'?innerHeight:top}}
 let t=kbNear(r,k,kbCur,pool);if(!t&&k==='ArrowUp')t=kbNear(r,k,kbCur,all);
 const v=k==='ArrowUp'||k==='ArrowDown',half=innerHeight/2;
 if(!t){if(v)scrollBy(0,k==='ArrowDown'?half:-half);return}
 const c=t.getBoundingClientRect();if(v&&!kbStuck(t)&&(c.top>innerHeight+half||c.bottom<top-half)){scrollBy(0,k==='ArrowDown'?half:-half);return}   /* a long read in between: scroll it instead of jumping past */
 kbPut(t)}
function kbChart(k){const svg=document.getElementById('ch'),n=ensureStock(cur).c.length,N=n-1-Math.max(0,n-rng),W=svg.viewBox.baseVal.width,L=W<560?46:58,r=svg.getBoundingClientRect();
 if(k==='Home')kbDay=N;else if(k==='End')kbDay=0;else kbDay=Math.max(0,Math.min(N,kbDay+(k==='ArrowLeft'?1:document.getElementById('xh').getAttribute('visibility')==='visible'?-1:0)));
 svg.dispatchEvent(new PointerEvent('pointermove',{clientX:r.left+(L+(N-kbDay)*(W-L-8)/N)/W*r.width,clientY:r.top+20}));
 const box=document.getElementById('chartbox');let t=box.querySelector('.kbro');if(!t){t=document.createElement('div');t.className='kbro';t.setAttribute('aria-live','polite');box.append(t);box.addEventListener('focusout',()=>t.remove())}t.innerHTML=document.getElementById('ro').innerHTML}
function kbTab(i){const b=document.querySelectorAll('nav.tabs .tab')[i];if(!b)return;b.click();kbCur=kbPos=null;if(document.activeElement)document.activeElement.blur();scrollTo(0,0)}
function kbKey(e){const h=document.getElementById('kbhelp'),T=e.target,k=e.key;if(h.open||e.defaultPrevented||e.altKey)return;
 const type=T.matches&&T.matches('textarea,input:not([type=checkbox]):not([type=radio]):not([type=button])'),sel=T.tagName==='SELECT'&&kbEdit===T,ctl=e.ctrlKey||e.metaKey;
 /* A dropdown: Enter starts choosing (the arrows then change it), Enter or Esc finishes. */
 if(T.tagName==='SELECT'&&(k==='Enter'||(k==='Escape'&&sel))){e.preventDefault();kbEdit=sel?null:T;T.classList.toggle('kbe',!sel);return}
 if(sel)return;
 if(k==='Escape'){if(document.activeElement)document.activeElement.blur();kbCur=kbPos=null;return}
 if(k.startsWith('Arrow')&&!e.shiftKey){const v=k==='ArrowUp'||k==='ArrowDown';if(type&&!v)return;e.preventDefault();
  if(!v&&document.activeElement.id==='chartbox'){kbChart(k);return}kbMove(k,ctl);return}
 if(type)return;
 if(ctl){if(k.toLowerCase()==='c'&&!e.shiftKey&&!String(getSelection())&&kbSeen(kbCur)&&document.activeElement===kbCur&&navigator.clipboard){const c=kbCur;navigator.clipboard.writeText(c.textContent.trim()).catch(()=>{})}return}
 if(k==='Home'||k==='End'){if(document.activeElement.id==='chartbox'){e.preventDefault();kbChart(k)}else if(document.activeElement.closest('td,th')){e.preventDefault();kbPut(kbTable(document.activeElement,k==='End'?'ArrowRight':'ArrowLeft',true))}return}
 if(k==='Enter'&&T.matches&&(T.matches('a:not([href])')||T.matches('input[type=checkbox]'))){e.preventDefault();T.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true}));return}
 if(k==='?'){e.preventDefault();h.showModal();return}
 if(/^[1-9]$/.test(k)){e.preventDefault();kbTab(+k-1);return}
 if(k==='Backspace'&&kbBack&&!document.getElementById('p-stocks').hidden){e.preventDefault();const b=kbBack;kbBack=null;tab(b.t);scrollTo(0,b.y);if(kbSeen(b.x))kbPut(b.x)}}
document.addEventListener('keydown',kbKey);document.addEventListener('focusout',e=>{if(e.target===kbEdit){kbEdit.classList.remove('kbe');kbEdit=null}});
document.addEventListener('click',e=>{const a=e.target.closest('a.stk[data-s]'),on=document.querySelector('.tab.on');if(a&&on&&on.dataset.t!=='stocks'){kbBack={t:on.dataset.t,x:a,y:scrollY};kbCur=kbPos=null}},true);
document.addEventListener('pointerdown',e=>{const x=e.target.closest&&e.target.closest(KBSEL);if(x&&x.closest('.panel')){kbCur=x;kbPos={x:e.clientX,y:e.clientY+scrollY}}});
document.getElementById('kbbtn').onclick=()=>document.getElementById('kbhelp').showModal();
/* The pharma page sits in a frame, which keeps its own keys: Esc, a tab number or / hands them back. */
document.addEventListener('load',e=>{if(e.target.tagName!=='IFRAME')return;const f=e.target;try{f.contentDocument.addEventListener('keydown',v=>{if(/^(INPUT|SELECT|TEXTAREA)$/.test(v.target.tagName)||v.ctrlKey||v.metaKey||v.altKey)return;if(v.key==='Escape'||v.key==='/'||v.key==='?'||/^[1-9]$/.test(v.key)){v.preventDefault();f.blur();window.focus();document.body.dispatchEvent(new KeyboardEvent('keydown',{key:v.key,bubbles:true,cancelable:true}))}})}catch(x){}},true);
"""
