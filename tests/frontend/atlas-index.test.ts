import { expect, test } from 'bun:test';
import { atlasIndex } from '../../web/atlas-index.js';

test('the index stops before records, including with a split UTF-8 topic and points key', async () => {
	const header =
		JSON.stringify({
			generated_at: 'time',
			point_count: 100,
			clusters_coarse: [{ id: 1, label: 'café', x: 1, y: 2, count: 100, extra: 'omit' }],
			clusters_fine: []
		}).slice(0, -1) + ',"points":[';
	const bytes = new TextEncoder().encode(header);
	let i = 0,
		stopped = false;
	const stream = new ReadableStream(
		{
			pull(c) {
				if (i < bytes.length) c.enqueue(bytes.slice(i, ++i));
				else c.error('read past index');
			},
			cancel() {
				stopped = true;
			}
		},
		{ highWaterMark: 0 }
	);
	const result = await atlasIndex(stream);
	expect(stopped).toBe(true);
	expect(result.clusters_coarse[0].label).toBe('café');
	expect(JSON.stringify(result)).not.toContain('omit');
	expect(result).not.toHaveProperty('points');
});

test('a reordered export cannot silently become an index', async () => {
	await expect(atlasIndex(new Response('{"points":[],"clusters_coarse":[]}').body!)).rejects.toThrow();
});
