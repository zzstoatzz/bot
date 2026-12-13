<script lang="ts">
 import { onDestroy } from 'svelte';
 import ContextBudget from './ContextBudget.svelte';
 import CachePanel from './CachePanel.svelte';
 type Receipt = { read_at?:string; failed_at?:string; last_error?:string; state?:string };
 type Status = { checked_at:string|null; activity:Record<string,Receipt>; changes:Record<string,string>; sources:Record<string,string>; unmapped:string[] };
 let ticket=$state('');
 let input=$state('');
 let info=$state<Status|null>(null);
 let message=$state('');
 let busy=$state(false);
 let timer:ReturnType<typeof setInterval>|undefined;
 let end:ReturnType<typeof setTimeout>|undefined;
 let sequence=0;
 const streams=[['discovery_pool','Discovery'],['fastmcp_triage','FastMCP'],['context_catalog','Catalog']];
 function date(value?:string|null){return value?new Date(value).toLocaleString(undefined,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}):'—'}
 function reset(){
   sequence++;
   clearInterval(timer);clearTimeout(end);
   ticket='';input='';info=null;busy=false;
 }
 function lock(){
   const token=ticket;reset();message='';
   if(token)void fetch('/api/context/lock',{method:'POST',headers:{Authorization:'Bearer '+token},keepalive:true}).catch(()=>{});
 }
 onDestroy(lock);
 async function load(action:'status'|'recheck'='status'){
   const token=ticket||input.trim();
   if(!token||busy)return;
   const id=++sequence;
   input='';busy=true;message='';
   try{
     const res=await fetch('/api/context/'+action,{method:action==='status'?'GET':'POST',headers:{Authorization:'Bearer '+token},cache:'no-store',redirect:'error'});
     if(id!==sequence)return;
     if(res.status===401||res.status===503){reset(); message='Access unavailable. Run just cockpit for a new ticket.';return}
     if(!res.ok)throw new Error();
     const json=await res.json();
     if(id!==sequence)return;
     info=json;
     if(!ticket){
       ticket=token;
       timer=setInterval(()=>{if(!document.hidden)void load()},30000);
       end=setTimeout(lock,900000);
     }
     if(action==='recheck')message=json.activity.context_catalog?.state==='failed'?'Hub did not answer. Showing the previous catalog.':'Catalog checked. Publication runs separately.';
   }catch{if(id===sequence)message='Unable to check the catalog. Try again.'}
   finally{if(id===sequence)busy=false}
 }
</script>
<section class="console" aria-label="Private context console">
 <div class="top"><h2>Context console</h2><a href="/diagnostic">Public map ↗</a></div>
 {#if info}
 <div class="controls">
 <span>Last successful publication · {date(info.checked_at)}</span>
 <button disabled={busy} onclick={()=>load('recheck')}>{busy?'Checking…':'Recheck Hub'}</button>
 <button onclick={lock}>Lock</button>
 </div>
 <div class="table">
 <div class="columns"><span>Source</span><span>Changed</span><span>Last read</span><span>Last failure</span></div>
 {#each streams as [key,name]}
  {@const item=info.activity[key]}
  <div class="row" class:failed={item?.state==='failed'}>
   <strong>{name}</strong>
   <span><small>Changed</small>{date(info.changes[key])}</span>
   <span><small>Last read</small>{date(item?.read_at)}</span>
   <span><small>Last failure</small>{date(item?.failed_at)} {item?.last_error??''}</span>
  </div>
 {/each}
 </div>
 <p>Changes track published content. Reads and failures cover this process only. A dash means no observation. Rechecking fetches metadata without running a model or rebuilding Hub.</p>
 {#if info.unmapped.length}<p class="warn">Missing bindings · {info.unmapped.join(', ')}</p>{/if}
 <details>
 <summary>Run-local context · {Object.keys(info.sources).filter(k=>k!=='fastmcp_triage').length} blocks</summary>
 {#each Object.entries(info.sources).filter(([key])=>key!=='fastmcp_triage') as [key,source]}
  {@const record=info.activity['block/'+key]}
  <div class="block"><span>{key.replaceAll('_',' ')}</span><span>{source.replaceAll('_',' ')}</span><span>{record?.state??'unseen'}</span><span>{date(record?.read_at)}</span></div>
 {/each}
 </details>
 {:else}
 <p>Source health, context size and cache use require a private ticket. The public override below uses a separate sign-in.</p>
 <form onsubmit={(event)=>{event.preventDefault();void load()}}>
  <label>Context ticket<input type="password" autocomplete="off" name="ticket" placeholder="Paste ticket" bind:value={input} /></label>
  <button disabled={!input.trim()||busy}>{busy?'Checking…':'Unlock'}</button>
 </form>
 <p>Run <code>just cockpit</code> in the bot repository on your Mac. It copies a 15-minute ticket using your SSH access. The ticket cannot read prompts or control posting.</p>
 {/if}
 {#if message}<p role="status" class="warn">{message}</p>{/if}
</section>
{#if ticket && info}
 <ContextBudget {ticket} />
 <CachePanel {ticket} />
{/if}
<style>
 .console{margin-bottom:28px;border-top:2px solid var(--scan-hot);background:#111d29;padding:22px 24px;color:var(--text)}
 .console .top,.controls,form{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
 .console .top{justify-content:space-between}
 .console p{max-width:78ch;color:var(--text-mid);margin:12px 0;font-size:14px}
 .console a,code,summary{color:var(--scan-hot)}
 form{align-items:flex-end;margin:16px 0}
 label{display:grid;gap:4px;flex:1;min-width:170px}
 input{border:1px solid #516875;border-radius:5px;background:#08121b;color:var(--text);padding:10px 12px;font:16px var(--font-content);width:100%;height:44px}
 .console button{font:500 14px var(--font-content);text-transform:none;letter-spacing:normal;cursor:pointer;min-height:44px;padding:8px 16px;background:#203949;border:1px solid var(--scan-hot);border-radius:5px;color:#d8eef6}
 .console button:disabled{opacity:.65;cursor:default}
 .controls{padding:14px 0}
 .controls span{margin-right:auto}
 .columns,.row,.block{display:grid;grid-template-columns:1fr 1fr 1fr 1.2fr;gap:10px;align-items:center;border-bottom:1px solid #344651;padding:12px 0;overflow-wrap:anywhere}
 .columns,.block{color:#b4ccda;font-size:13px}
 .block span:first-child{color:var(--text)}
 .console .warn,.failed{color:var(--warn-hot)}
 small{display:none}
 summary{cursor:pointer;padding:12px 0}
 @media(max-width:700px){
  .console{padding:14px}
  .columns{display:none}
  .row,.block{grid-template-columns:1fr 1fr;font-size:13px}
  .row strong{grid-column:1/-1;font-size:16px}
  small{display:block;color:var(--text-mid);font-size:12px}
 }
</style>
