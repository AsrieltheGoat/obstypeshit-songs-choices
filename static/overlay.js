const el=(tag,cls,text)=>{
 const node=document.createElement(tag);node.className=cls||'';
 if(text!=null)node.textContent=text;
 return node;
};

function renderSlot(song,i){
  const grid=$('g');
  const card=grid.children[i]||grid.appendChild(el('div','card'));
  const cls='card '+(song?song.status||'':'empty');
  if(card.className!==cls)card.className=cls;
  // Keep the jacket loaded when only a ban or pick changes.
  const key=song?JSON.stringify([song.id,song.artwork,song.name,song.artist,song.diff,song.level,song.pack]):'';
  if(card.dataset.song===key)return;
  card.dataset.song=key;
  card.replaceChildren();
  if(!song)return;

  const image=new Image();
  image.onerror=()=>{image.style.visibility='hidden'};
  image.src=J.replace('{id}',encodeURIComponent(song.id))+'?v='+(song.artwork||'');
  const details=el('div','details');
  details.append(el('div','name',song.name),el('div','art',song.artist));
  const badge=el('div','badge');
  const type=song.diff.toUpperCase()==='DX'?'dx':'std';
  badge.append(el('span',type,song.pack?song.diff:'MASTER'),song.level);
  card.append(image,details,badge);
}

async function tick(){
  try{
    const state=await liveState();
    state.slots.forEach(renderSlot);
    $('g').style.visibility=state.finalized?'visible':'hidden';
  }catch(e){console.warn(e)}
  finally{setTimeout(tick,300)}
}

function $(id){return document.getElementById(id)}
tick();
