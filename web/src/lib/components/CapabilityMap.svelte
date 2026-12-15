<script lang="ts">
	type Group = { title: string; summary: string; members: { kind: 'tool' | 'skill' }[] };
	let { groups, choose }: { groups: Group[]; choose: (title: string) => void } = $props();
</script>

<div class="map">
	{#each groups as group (group.title)}
		{@const tools = group.members.filter(m => m.kind === 'tool').length}
		<button class="group" onclick={() => choose(group.title)}
			aria-label={group.title + ', ' + tools + ' tools, ' + (group.members.length - tools) + ' skills'}>
			<span>{group.title}</span>
			<small>{group.summary}</small>
			<span class="marks" aria-hidden="true">
				{#each group.members as _, index}<i class:skill={index >= tools}></i>{/each}
			</span>
			<span class="total">{group.members.length}</span>
		</button>
	{/each}
</div>

<style>
	.map { margin: 20px 0; }
	.group {
		width: 100%;
		display: grid;
		grid-template-columns: 14ch minmax(0, 1fr) 23% 3ch;
		align-items: center;
		gap: 12px;
		min-height: 58px;
		padding: 12px 0;
		text-align: left;
		color: var(--text);
		border-bottom: 1px solid var(--line-dim);
	}
	.group:is(:hover, :focus-visible) { color: var(--scan-hot); }
	.group:is(:hover, :focus-visible) i { box-shadow: 0 0 7px currentColor; }
	small { font-size: 13px; color: var(--text-dim); }
	.marks { display: flex; gap: 5px; flex-wrap: wrap; }
	i { width: 6px; height: 6px; border-radius: 50%; background: currentColor; color: var(--scan-hot); }
	.skill { background: transparent; color: #c8b0ff; border: 1px solid currentColor; }
	.total { text-align: right; color: var(--text-mid); }
	@media (max-width: 760px) {
		.group { grid-template-columns: 12ch 1fr 3ch; gap: 5px 10px; }
		small { grid-row: 2; grid-column: 1/-1; }
	}
</style>
