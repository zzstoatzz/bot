import { expect, test } from 'bun:test';
import manifest from '../../src/bot/core/architecture.json';
import { architectureView, views } from '../../web/src/lib/architecture';

test('each system view opens on a distinct component along a reviewed path', () => {
	const maps = views.slice(0, 3).map((view) => architectureView(manifest, view));
	expect(maps.map((m) => m.active?.id)).toEqual(['agent', 'context', 'judge']);
	for (const map of maps) {
		expect(map.path).toHaveLength(3);
		expect(map.incoming.some((e) => e.source === map.path[0].id)).toBe(true);
		expect(map.outgoing.some((e) => e.target === map.path[2].id)).toBe(true);
	}
});

test('a shared component exposes only connections within the selected view', () => {
	const memory = architectureView(manifest, views[1], 'tools');
	const delivery = architectureView(manifest, views[2], 'tools');
	expect(memory.outgoing.map((e) => e.target)).toContain('memory');
	expect(delivery.outgoing.map((e) => e.target)).not.toContain('memory');
	expect(delivery.outgoing.map((e) => e.target)).toContain('override');
	expect(memory.outgoing.map((e) => e.target)).not.toContain('override');
	expect(architectureView(manifest, views[2], 'memory').active.id).toBe('judge');
	expect(architectureView({ ...manifest, edges: [] }, views[2]).path).toEqual([]);
});
