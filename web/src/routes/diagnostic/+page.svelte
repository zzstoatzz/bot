<script lang="ts">
	import '$lib/reading.css';
	import { onMount } from 'svelte';
	type MapData = { checked_at: string | null; sources: Record<string,string> };
	const paths = [
		{ key:'discovery_pool', title:'Discovery', input:'Public likes', model:'Liked posts', asset:'Reading pool', gate:'30+ authors', use:'Explore', local:'Prior exchanges and people notes', detail:'Phi skips people she has filed, then fills up to 30 places. On notifications she ranks by topic and reads three authors. Private messages skip discovery.',check:'Each sample needs text and a matching author ID. A short pool blocks publication.' },
		{ key:'fastmcp_triage', title:'FastMCP', input:'GitHub activity', model:'dbt cohorts', asset:'PR history', gate:'Valid cohorts', use:'Weekly review', local:'Phi’s question and time window', detail:'Phi reads how long contributors wait for a response and which pull requests are still open. Prefect Cloud handles maintainer triage.',check:'Dagster checks the report date and complete cohorts. The floor can read only the aggregate.' }
	];
	let selected = $state(0);
	let data = $state<MapData | null>(null);
	let failed = $state(false);
	let now = $state(Date.now());
	const route = $derived(paths[selected]);
	const age = $derived(data?.checked_at ? Math.max(0, Math.floor((now - Date.parse(data.checked_at))/60000)) : null);
	const stamp = $derived(failed ? 'Update unavailable' : !data ? 'Checking publication…' : age===null ? 'Waiting for first check' : (age>=180?'Overdue · ':'Checked · ')+(age<1?'just now':age<60?age+' min ago':Math.floor(age/60)+' h ago'));
	const groups = $derived([...new Set(Object.values(data?.sources ?? {}))].sort());
	let expanded = $state('');
	onMount(()=>{
		let active=true;
		async function sync(){
			if(document.hidden)return;
			try{
				const res=await fetch('/api/context/map',{cache:'no-store'});
				if(!res.ok)throw new Error();
				const json=await res.json();
				if(active){data=json;failed=false;}
			}catch{if(active)failed=true;}
			now=Date.now();
		}
		void sync();
		const tick=setInterval(sync,60000);
		document.addEventListener('visibilitychange',sync);
		return ()=>{active=false;clearInterval(tick);document.removeEventListener('visibilitychange',sync);};
	});
</script>

<svelte:head><title>Phi · Context map</title></svelte:head>
<main class="reading-page">
 <div class="reading-inner">
	<header class="page-heading"><h1>Context map</h1><a href="/operator#current-context">Operator console ↗</a></header>
	<p class="intro">How Phi decides what to read</p>
	<div class="switch">
		{#each paths as item,i}
			<button aria-pressed={i===selected} onclick={()=>selected=i}>{item.title}</button>
		{/each}
		<span class:warn={failed || age===null || age>=180} title={data?.checked_at ?? ''} role="status">{stamp}</span>
	</div>
	<section class="map" aria-label="From source to reader">
		<div class="track">
			<div><small>Source</small><strong>{route.input}</strong><em>Public records</em></div>
			<div><small>Hub</small><strong>{route.model}</strong><em>Hourly export</em></div>
			<div class="checked"><small>Dagster</small><strong>{route.asset}</strong><em>{route.gate}</em></div>
			<div class="private"><small>Phi</small><strong>{route.use}</strong><em>Private context</em></div>
		</div>
		<div class="branch"><span>Local input</span> {route.local}</div>
	</section>
	<div class="explain">
		<article><h2>What passes</h2><p>{route.check} A failed check leaves the last good snapshot in place. Hub stops serving it after three hours.</p></article>
		<article><h2>What stays with Phi</h2><p>{route.detail}</p></article>
	</div>
	<section class="index">
		<h2>Source directory</h2>
		<p>Only the wiring and publication time are public. Select a source to see which parts of context use it.</p>
		{#if data?.checked_at}<p class="timestamp">Last successful publication · {new Date(data.checked_at).toLocaleString()}</p>{/if}
		<div class="directory">
			{#each groups as group}
				{@const keys=Object.keys(data?.sources ?? {}).filter(k=>data?.sources[k]===group)}
				<button aria-expanded={expanded===group} onclick={()=>expanded=expanded===group?'':group}>
					<span>{group.replaceAll('_',' ')}</span><b>{keys.length} {expanded===group?'−':'+'}</b>
					{#if expanded===group}<em>{keys.map(k=>k.replaceAll('_',' ')).join(' · ')}</em>{/if}
				</button>
			{/each}
		</div>
		{#if !groups.length}<p>{failed?'Source directory unavailable. The diagram shows the intended path.':'Waiting for the catalog from Hub.'}</p>{/if}
		<p class="links"><a href="https://github.com/zzstoatzz/my-prefect-server/blob/main/hub_dagster/context.py">Dagster definitions ↗</a><a href="https://github.com/zzstoatzz/bot/blob/main/src/bot/core/context_pipeline.py">Phi’s reader ↗</a></p>
	</section>
 </div>
</main>
<style>
 a {color:var(--scan-hot)}
 .reading-page .intro{font-size:clamp(20px,2.8vw,32px);letter-spacing:-.035em}
 .switch,.links{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
 .switch{margin:16px 0}
 button{font:inherit;cursor:pointer;border:1px solid #40515c;padding:9px 18px;min-height:44px;background:#101922;color:var(--text);border-radius:5px;text-transform:none;letter-spacing:normal}
 .switch button[aria-pressed=true]{border-color:var(--scan-hot);background:#18343e;color:#b9eef9}
 button:hover,button:focus-visible{border-color:var(--hud-hot)}
 .switch span{margin-left:auto;color:#8fdbb5;font:13px var(--font-mono)}
 .switch span.warn{color:var(--warn-hot)}
 .map{padding:34px 26px 24px;background:radial-gradient(circle,#32414b80 1px,transparent 1px) 0 0/16px 16px,#0a121b;border-block:1px solid #344854}
 .track{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:4%}
 .track>div{position:relative;padding:14px;background:#101d29;border:1px solid #456272;border-top:3px solid #79baca;border-radius:4px;display:grid;align-content:center}
 .track>div:not(:first-child)::before{content:'';position:absolute;right:100%;top:50%;width:19%;height:10px;background:#77adbe;clip-path:polygon(0 42%,78% 42%,78% 0,100% 50%,78% 100%,78% 60%,0 60%)}
 .track .checked{border-color:#79baca;background:#122731}
 .track .private{border-color:var(--hud-hot);background:#251e1c}
 small,.branch span{font:13px var(--font-mono);color:var(--scan-hot)}
 strong{font-weight:500;font-size:clamp(15px,2vw,22px);letter-spacing:-.025em;margin:6px 0}
 em{font:13px/1.5 var(--font-content);color:var(--text-mid)}
 .branch{position:relative;margin:28px 0 0 auto;max-width:fit-content;border:1px dashed #9a704d;padding:9px 15px;color:#eac7a5;background:#151719}
 .branch span,.private small{color:#f6ac7b}
 .branch span{margin-right:10px}
 .branch::before{content:'↑';position:absolute;right:12%;bottom:100%;font:24px/28px var(--font-mono);color:var(--hud-hot)}
 .explain,.directory{display:grid;grid-template-columns:1fr 1fr;gap:18px 44px}
 .explain{padding:24px 0;border-bottom:1px solid #35404a;margin-bottom:20px}
 article p,.index p{color:var(--text-mid);max-width:72ch;margin-top:7px}
 .index .timestamp{font:12px/1.6 var(--font-mono);color:var(--scan-hot)}
 .directory{margin:18px 0;gap:0 36px;align-items:start}
 .directory button{display:grid;grid-template-columns:1fr auto;text-align:left;gap:6px;background:none;border:0;border-top:1px solid #33404a;border-radius:0;padding:11px 4px}
 .directory button:hover,.directory button[aria-expanded=true]{background:#15232c}
 b{color:var(--scan-hot);font:14px var(--font-mono);align-self:center}
 .directory em{grid-column:1/-1;color:#efba8e}
 .links{padding:4px 0 30px;gap:20px}
 @media(max-width:760px){
 .page-heading a{font-size:13px;text-align:right}
 .switch span{margin:0;width:100%}
 .map{padding:16px}
 .track{grid-template-columns:1fr;gap:18px}
 .track>div{grid-template-columns:66px 1fr;align-items:center;padding:8px 12px;border-top-width:1px;border-left-width:3px}
 small{grid-row:span 2}
 strong{margin:0;font-size:17px}
 .track>div:not(:first-child)::before{top:-15px;left:20px;right:auto;width:17px;transform:rotate(90deg)}
 .branch{font-size:13px;margin-top:22px;padding:8px 10px}
 .branch::before{line-height:22px}
 .explain,.directory{grid-template-columns:1fr}
 }
</style>
