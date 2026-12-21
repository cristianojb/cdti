// Credenciais pertencem à aba. Cookies e localStorage nunca autenticam a API.
const CDTITabAuth=(()=>{
 const storageKey='cdti-tab-auth-v1',channelName='cdti-tab-owner-v1';
 const randomId=()=>[...crypto.getRandomValues(new Uint8Array(16))].map(value=>value.toString(16).padStart(2,'0')).join('');
 let tabId=randomId(),token='',generation=0,owned=false,releaseLock=null,channel=null;
 const probes=new Map(),responseGenerations=new WeakMap();
 function removeSnapshot(){try{sessionStorage.removeItem(storageKey)}catch{}}
 function clear(){token='';generation++;removeSnapshot()}
 function connect(){
  if(typeof BroadcastChannel==='undefined')return;
  try{
   channel=new BroadcastChannel(channelName);
   channel.onmessage=event=>{
    const message=event.data;
    if(!message||message.tab!==tabId)return;
    if(message.kind==='probe'&&owned)channel.postMessage({kind:'owned',tab:tabId,request:message.request});
    if(message.kind==='owned')probes.get(message.request)?.(false);
   };
  }catch{channel=null}
 }
 async function availableOverChannel(){
  if(!channel)return false;
  return new Promise(resolve=>{
   const request=randomId();let finished=false;
   const finish=value=>{if(finished)return;finished=true;clearTimeout(timer);probes.delete(request);resolve(value)};
   const timer=setTimeout(()=>finish(true),400);
   probes.set(request,finish);channel.postMessage({kind:'probe',tab:tabId,request});
  });
 }
 async function claim(resuming){
  if(navigator.locks?.request){
   const accepted=await new Promise(resolve=>{
    navigator.locks.request('cdti-tab-'+tabId,{ifAvailable:true},lock=>{
     if(!lock){resolve(false);return}
     return new Promise(release=>{releaseLock=release;resolve(true)});
    }).catch(()=>resolve(null));
   });
   if(accepted!==null)return accepted;
  }
  return resuming?availableOverChannel():true;
 }
 async function initialize(allowReload=true){
  let saved;
  try{saved=JSON.parse(sessionStorage.getItem(storageKey)||'null')}catch{}
  const navigation=performance.getEntriesByType('navigation')[0];
  const resuming=allowReload&&navigation?.type==='reload'&&/^[a-f0-9]{32}$/.test(saved?.tab||'')&&/^[A-Za-z0-9_-]{32,128}$/.test(saved?.token||'');
  clear();
  if(resuming)tabId=saved.tab;
  connect();
  if(!await claim(resuming)){
   // Snapshot copiado de outra aba: não revogar a sessão da aba original.
   tabId=randomId();await claim(false);
  }else if(resuming){token=saved.token;try{sessionStorage.setItem(storageKey,JSON.stringify({tab:tabId,token}))}catch{}}
  owned=true;
 }
 let ready=initialize();
 function assertCurrent(response){
  if(responseGenerations.get(response)!==generation){const error=Error('A sessão desta aba mudou. Entre novamente.');error.status=401;throw error}
 }
 async function authFetch(path,options={}){
  await ready;
  const requestGeneration=generation,headers=new Headers(options.headers||{});
  headers.set('X-CDTI-Tab',tabId);
  if(token)headers.set('Authorization','Bearer '+token);else headers.delete('Authorization');
  const response=await fetch(path,{...options,headers,credentials:'omit'});
  responseGenerations.set(response,requestGeneration);assertCurrent(response);
  return response;
 }
 function accept(newToken){
  if(typeof newToken!=='string'||!/^[A-Za-z0-9_-]{32,128}$/.test(newToken))throw Error('Resposta de autenticação inválida. Atualize a página.');
  token=newToken;generation++;
  try{sessionStorage.setItem(storageKey,JSON.stringify({tab:tabId,token}))}catch{}
 }
 window.addEventListener('pagehide',()=>{
  owned=false;token='';releaseLock?.();releaseLock=null;channel?.close();channel=null;
 });
 window.addEventListener('pageshow',event=>{
  if(!event.persisted)return;
  clear();tabId=randomId();
  ready=initialize(false);
  window.dispatchEvent(new Event('cdti-tab-reset'));
 });
 return Object.freeze({ready:()=>ready,fetch:authFetch,assertCurrent,accept,clear});
})();
