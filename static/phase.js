async function tick(){
 try{
  const state=await liveState();
  const phase=document.getElementById('phase');
  phase.textContent=state.phase;
  phase.style.visibility=state.finalized?'visible':'hidden';
 }catch(e){}
}
setInterval(tick,300);tick();
