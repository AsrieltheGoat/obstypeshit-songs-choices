let uiVersion;
async function liveState(){
 const state=await (await fetch('/state',{cache:'no-store'})).json();
 if(uiVersion && uiVersion!==state.ui) location.reload();
 uiVersion=state.ui;
 return state;
}
