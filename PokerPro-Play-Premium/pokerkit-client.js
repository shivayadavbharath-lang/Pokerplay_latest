const DEFAULT_TIMEOUT_MS=15000;
function engineUrl(){return String(process.env.POKERKIT_ENGINE_URL||'').replace(/\/+$/,'')}
async function request(path,options={}){
  const base=engineUrl();
  if(!base)throw new Error('POKERKIT_ENGINE_URL is not configured');
  const controller=new AbortController();
  const timer=setTimeout(()=>controller.abort(),DEFAULT_TIMEOUT_MS);
  try{
    const response=await fetch(base+path,{
      ...options,
      signal:controller.signal,
      headers:{
        'content-type':'application/json',
        ...(process.env.POKERKIT_API_KEY?{'x-engine-key':process.env.POKERKIT_API_KEY}:{}),
        ...(options.headers||{})
      }
    });
    const data=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(data.detail||data.error||'PokerKit engine request failed');
    return data;
  }finally{clearTimeout(timer)}
}
module.exports={
  configured:()=>!!engineUrl(),
  health:()=>request('/health'),
  capabilities:()=>request('/capabilities'),
  createGame:payload=>request('/games',{method:'POST',body:JSON.stringify(payload)}),
  rakeLedger:(ownerPhone,roomCode)=>request('/rake-ledger?owner_phone='+encodeURIComponent(ownerPhone)+'&room_code='+encodeURIComponent(roomCode)),
  action:(tableId,payload)=>request('/games/'+encodeURIComponent(tableId)+'/actions',{method:'POST',body:JSON.stringify(payload)}),
  runoutVote:(tableId,payload)=>request('/games/'+encodeURIComponent(tableId)+'/runout-votes',{method:'POST',body:JSON.stringify(payload)}),
  deleteGame:tableId=>request('/games/'+encodeURIComponent(tableId),{method:'DELETE'})
};
