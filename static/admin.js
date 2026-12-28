let songs=[],S=null,sel=0;
const $=id=>document.getElementById(id);

async function api(body){
 const r=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 if(!r.ok){$('info').textContent=await r.text();return false;}
 S=await r.json();
 if(body.action==='reset')sel=0;
 render();return true;
}

$('reset').onclick=()=>api({action:'reset'});

function btn(text,fn,on){
 const b=document.createElement('button');b.textContent=text;if(on)b.className='on';
 b.onclick=e=>{e.stopPropagation();fn()};return b;
}

function render(){
 const grid=$('slots');grid.replaceChildren();
 S.slots.forEach((song,i)=>{
  const card=document.createElement('div');
  card.className='slot'+(i===sel?' sel':'')+(song&&song.status?' '+song.status:'');
  card.onclick=()=>{sel=i;render()};
  const title=document.createElement('b');title.textContent=(i+1)+'. '+(song?song.name:'(empty)');card.append(title);
  if(song){
   for(const [label,status] of [['Ban','ban'],['Pick','pick'],['Neutral','']])
    card.append(btn(label,()=>api({action:'status',slot:i,status}),song.status===status));
   card.append(btn('Remove',()=>api({action:'remove',slot:i})));
  }
  grid.append(card);
 });
 $('ph').replaceChildren(...['BAN','PICK'].map(phase=>btn(phase,()=>api({action:'phase',phase}),S.phase===phase)));
 $('finalize').disabled=S.finalized;
 $('finalize').textContent=S.finalized?'Ban/pick finalized':'Finalize ban/pick';
 updateRandom();
}

async function choose(id){
 if(!await api({action:'song',slot:sel,song:id}))return;
 const next=S.slots.findIndex((song,i)=>!song&&i>sel);if(next>=0)sel=next;
 render();
}

const pack=$('pack'),random=$('random');
let visible=[];
function updateRandom(){
 const used=new Set(S?.slots.map(song=>song?.id));
 const pool=visible.filter(song=>!used.has(song.id));
 random.disabled=!S||!pool.length;
 random.title=pool.length?'Choose an unused song for the selected slot':'No unused songs in this pack';
 random.onclick=()=>choose(pool[Math.floor(Math.random()*pool.length)].id);
}

function showSongs(){
 visible=songs.filter(song=>!pack.value||song.pack===pack.value);
 updateRandom();
 $('info').textContent=songs.length?`${visible.length} of ${songs.length} songs. Click a slot, then choose a song.`:'No songs found in songs/ or ../songs.txt.';
 const list=$('songlist');
 list.replaceChildren();
 visible.forEach(song=>{
  const button=document.createElement('button');button.className='song';button.onclick=()=>choose(song.id);
  const image=new Image();image.src='/jackets/'+encodeURIComponent(song.id)+'.png?v='+(song.artwork||'');image.onerror=()=>image.remove();
  const text=document.createElement('span'),title=document.createElement('b'),detail=document.createElement('small');
  title.textContent=song.name;detail.textContent=`${song.artist} · ${song.diff} · ${song.pack?'':'Lv'}${song.level}`;
  button.title=[song.pack_label,song.name,detail.textContent].filter(Boolean).join(' — ');
  text.append(title,detail);button.append(image,text);list.append(button);
 });
}
pack.onchange=()=>{sessionStorage.songPack=pack.value;showSongs()};
let revision;
async function sync(){
 try{
  const state=await liveState();
  if(revision!==state.revision){
   const response=await fetch('/songs');
   if(!response.ok)throw Error('Cannot load songs');
   songs=await response.json();
   const packs=new Map(songs.filter(s=>s.pack).map(s=>[s.pack,s.pack_label]));
   pack.replaceChildren(new Option('All songs',''));
   for(const [id,label] of packs)pack.add(new Option(label,id));
   if(packs.has(sessionStorage.songPack))pack.value=sessionStorage.songPack;
   showSongs();revision=state.revision;
  }
  if(JSON.stringify(S)!==JSON.stringify(state)){S=state;render()}
 }catch(e){console.warn(e)}
 finally{setTimeout(sync,1000)}
}
sync();
