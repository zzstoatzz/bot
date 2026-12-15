import { sampleKinds } from "../../web/src/lib/atlas-sample";
import { expect, test } from 'bun:test';
import {
	atlasFetchState,
	atlasOpenDecision,
	parseAtlasPreview,
	reusableAtlas,
	type AtlasPreview,
} from '../../web/src/lib/atlas-preview';

function preview(generated_at: string): AtlasPreview {
	return { generated_at, point_count: 1, group_count: 1, dots: [] };
}

test('a preview keeps its totals and its dots', () => {
	const preview = parseAtlasPreview({
		generated_at: '2026-10-07T20:08:28+00:00',
		point_count: 9712,
		group_count: 8,
		dots: [
			[0, 0.5, 'observation'],
			[1, 0.25, 'post'],
		],
	});
	expect(preview.point_count).toBe(9712);
	expect(preview.group_count).toBe(8);
	expect(preview.dots).toEqual([
		[0, 0.5, 'observation'],
		[1, 0.25, 'post'],
	]);
});

test('a malformed dot is rejected at the boundary', () => {
	expect(() =>
		parseAtlasPreview({ point_count: 1, group_count: 1, dots: [[0, 'x']] }),
	).toThrow('Invalid atlas preview dot');
});

test('A -> close -> preview refresh to B makes the lazy full-map cache unusable', () => {
	const generationA = preview('2026-10-07T20:08:28+00:00');
	const generationB = preview('2026-10-08T20:08:28+00:00');
	const cachedMap = { generated_at: generationA.generated_at, points: [] };

	// Closing the overlay does not clear `atlas`; reopening compares its
	// generation with the independently refreshed preview.
	expect(reusableAtlas(cachedMap, generationA)).toBe(true);
	expect(reusableAtlas(cachedMap, generationB)).toBe(false);
});

test('an unchanged preview generation keeps the full-map cache', () => {
	const generation = preview('2026-10-07T20:08:28+00:00');
	const cachedMap = { generated_at: generation.generated_at, points: [] };
	expect(reusableAtlas(cachedMap, { ...generation })).toBe(true);
});

test('a preview without a generation never reuses a full-map cache', () => {
	const cachedMap = { generated_at: '2026-10-07T20:08:28+00:00' };
	expect(
		reusableAtlas(cachedMap, {
			...preview('2026-10-07T20:08:28+00:00'),
			generated_at: null,
		}),
	).toBe(false);
});

test('opening reuses a matching map and fetches a stale one', () => {
	const generation = preview('2026-10-07T20:08:28+00:00');
	const cachedMap = { generated_at: generation.generated_at, points: [] };
	expect(atlasOpenDecision(cachedMap, generation)).toBe('reuse');
	expect(atlasOpenDecision(cachedMap, preview('2026-10-08T20:08:28+00:00'))).toBe(
		'fetch',
	);
});

test('a null full-map response enters the existing failed state', () => {
	expect(atlasFetchState(null)).toBe('failed');
	expect(atlasFetchState({ points: [] })).toBe('open');
});

test('preview boundary errors remain errors for loading/error UI', () => {
	expect(() =>
		parseAtlasPreview({ point_count: 1, group_count: 1, dots: 'loading' }),
	).toThrow('Invalid atlas preview dots');
});

test('the legend partitions only sampled points and keeps rare kinds selectable', () => {
	const dots = ['post', 'observation', 'note', 'post', 'blog', 'interaction', 'note', 'observation', 'post']
		.map(kind => [0, 0, kind] as const);
	const groups = sampleKinds(dots);
	expect(groups.map(g => g.count)).toEqual([3, 2, 2, 2]);
	expect(groups.at(-1)?.kinds).toEqual(['blog', 'interaction']);
	expect(sampleKinds([])).toEqual([]);
	expect(sampleKinds(dots.slice(0, 5))).toHaveLength(4);
});
