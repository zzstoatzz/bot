import { expect, test } from 'bun:test';
import manifest from '../../src/bot/core/architecture.json';
import { connections, releaseRevision, type Component } from '../../web/src/lib/architecture';

test('component details follow manifest edges including planned connections', () => {
	for (const node of manifest.nodes) {
		const edges = connections(manifest, node.id);
		expect(edges).toEqual(manifest.edges.filter((e) => e.source === node.id || e.target === node.id));
	}
	expect(connections({ edges: [] }, 'agent')).toEqual([]);
});
test('inventory links require one unambiguous backend revision', () => {
	const hash = 'a'.repeat(40);
	const node = (ref: string, repo = 'bot') =>
		({
			sources: [{ repo, url: 'https://github.com/zzstoatzz/' + repo + '/blob/' + ref + '/x' }]
		}) as Component;
	expect(releaseRevision([node(hash), node('main', 'external')])).toBe(hash);
	expect(releaseRevision([node(hash), node('b'.repeat(40))])).toBeUndefined();
	expect(releaseRevision([node('main')])).toBeUndefined();
	expect(releaseRevision([])).toBeUndefined();
});
