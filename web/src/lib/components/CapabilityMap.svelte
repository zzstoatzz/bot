<script lang="ts">
	type Group = { title: string; summary: string; members: { kind: 'tool' | 'skill' }[] };
	let { groups, choose }: { groups: Group[]; choose: (title: string) => void } = $props();
	let hover = $state('');
	const focus = $derived(groups.find((g) => g.title === hover));
	const members = $derived(focus?.members ?? groups.flatMap((g) => g.members));
	const skills = $derived(members.filter((m) => m.kind === 'skill').length);
	const split = $derived(Math.ceil(groups.length / 2));
	const step = $derived(360 / groups.length);
	function angle(i: number) {
		return (i < split ? -i - 0.5 : i - split + 0.5) * step;
	}
</script>

<div class="map">
	<div class="dial" aria-hidden="true">
		<svg viewBox="-210 -210 420 420" fill="none">
			<circle r="196" stroke="#7bc4d6" stroke-dasharray="1 5" stroke-width="6"/>
			<circle r="126" stroke="#439dc4" stroke-width="2"/>
			<circle r="119" stroke="#55a7c488" stroke-dasharray="2 4" stroke-width="5"/>
			{#each groups as group,i}
				{@const a=angle(i)}
				{@const pitch=(step-5)/group.members.length}
				<g class:dim={focus && group!==focus} class:lit={group===focus}>
					<g transform="rotate({a})">
						<circle r="153" pathLength="360" stroke="#194763" stroke-width="42" stroke-dasharray="{step-3} 360" transform="rotate({-90-step/2+1.5})"/>
						{#each group.members as item,j}
							<circle r="153" pathLength="360" stroke={item.kind==='tool'?'#74e4ff':'#ffb849'} stroke-width="26" stroke-dasharray="{pitch*.8} 360" transform="rotate({-90-step/2+2.5+j*pitch})"/>
						{/each}
						<text y="-181" transform="rotate({-a} 0 -181)">0{i+1}</text>
					</g>
				</g>
			{/each}
		</svg>
		<div class="readout">
			<span>{focus?.title ?? 'Inventory'}</span>
			<strong>{members.length}</strong>
			<div>{members.length-skills} tools <b>{skills} skills</b></div>
		</div>
	</div>
	{#each [groups.slice(0,split),groups.slice(split)] as bank,side}
		<div class="bank" class:right={side}>
			{#each bank as group,i (group.title)}
				<button class="group" onmouseenter={()=>hover=group.title} onmouseleave={()=>hover=''}
					onfocus={()=>hover=group.title} onblur={()=>hover=''} onclick={()=>choose(group.title)}>
					<span class="number" aria-hidden="true">0{side*split+i+1}</span>
					<span>{group.title}</span><strong>{group.members.length}</strong>
					<small>{group.summary}</small>
				</button>
			{/each}
		</div>
	{/each}
</div>
<style>
	.map {
		display: grid;
		grid-template-columns: 1fr 39% 1fr;
		align-items: center;
		gap: 2%;
		margin: auto 0;
		padding: 14px 0;
	}
	.dial {
		position: relative;
		grid-column: 2;
		grid-row: 1;
		background: radial-gradient(circle, #09456588, #018ac122 50%, transparent 68%);
		container-type: inline-size;
	}
	svg {
		width: 100%;
		display: block;
	}
	text {
		font: 600 13px var(--font-chrome);
		fill: #bcefff;
		text-anchor: middle;
		dominant-baseline: middle;
	}
	.lit {
		filter: drop-shadow(0 0 4px #9defff);
	}
	.dim {
		opacity: 0.28;
	}
	.readout {
		position: absolute;
		inset: 0;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		color: #95e5ff;
		font: 600 3.6cqw var(--font-chrome);
		text-transform: uppercase;
		letter-spacing: 0.09em;
	}
	.readout strong {
		color: #edfdff;
		font-size: 17cqw;
		line-height: 1.14;
		text-shadow: 0 0 17px #5accff99;
	}
	.readout div {
		letter-spacing: 0;
		font-size: 3.3cqw;
	}
	b {
		color: #ffc677;
		margin-left: 1cqw;
	}
	.bank {
		display: grid;
		gap: clamp(8px, 1.8vh, 20px);
		grid-column: 1;
		grid-row: 1;
	}
	.right {
		grid-column: 3;
	}
	button {
		display: grid;
		grid-template-columns: auto 1fr auto;
		align-items: center;
		text-align: left;
		gap: 3px 12px;
		cursor: pointer;
		padding: 14px 16px;
		min-height: 64px;
		color: #e3f9ff;
		background: linear-gradient(110deg, #144866b3, #0c243bbe);
		border: 0;
		border-block: 1px solid #4bacca88;
		border-left: 3px solid #61c9eb;
		clip-path: polygon(0 0, calc(100% - 14px) 0, 100% 14px, 100% 100%, 0 100%);
		font: 600 clamp(15px, 1.5vw, 21px) var(--font-chrome);
		text-transform: uppercase;
		letter-spacing: 0.04em;
	}
	.number {
		font: 13px var(--font-mono);
		color: #86cee7;
	}
	small {
		grid-column: 2/-1;
		font: 400 14px/1.3 var(--font-content);
		color: #bad4e1;
		text-transform: none;
		letter-spacing: 0;
	}
	button strong {
		color: #ffc575;
	}
	button:hover,
	button:focus-visible {
		border-color: #ffbe51;
		background: linear-gradient(105deg, #844215ab, #392918ba);
		color: #ffdb95;
		outline-offset: -4px;
	}
	@media (max-width: 1000px) {
		button {
			padding: 12px 8px;
			gap: 4px 7px;
		}
		small {
			grid-column: 1/-1;
			font-size: 13px;
		}
	}
	@media (max-width: 760px) {
		.map {
			grid-template-columns: 1fr 1fr;
			gap: 8px;
			padding: 4px 0;
		}
		.dial {
			grid-column: 1/-1;
			width: clamp(180px, 28vh, 255px);
			margin: auto;
		}
		.bank {
			grid-row: 2;
			gap: 6px;
			align-self: start;
		}
		.right {
			grid-column: 2;
		}
		button {
			min-height: 48px;
			font-size: clamp(12px, 3.6vw, 16px);
			letter-spacing: 0;
			gap: 5px;
			padding: 10px 6px;
		}
		.number {
			font-size: 10px;
		}
		.readout div,
		.readout span {
			font-size: 4.15cqw;
		}
		small {
			display: none;
		}
	}
	@media (max-width: 355px) {
		button {
			font-size: 11px;
			gap: 3px;
			padding-inline: 4px;
		}
	}
</style>
