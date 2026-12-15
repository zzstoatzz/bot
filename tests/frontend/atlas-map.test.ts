import { expect, test } from 'bun:test';
import { largest, labelsWithin, mapOrigin, tilePoints } from '../../web/src/lib/atlas-map';

test('the digest ranks real groups without changing the source order', () => {
	const groups = [
		{ id: 0, count: 4 },
		{ id: 1, count: 19 },
		{ id: 2, count: 7 },
		{ id: 3, count: 5 }
	];
	expect(
		largest(groups)
			.slice(0, 3)
			.map((c) => c.id)
	).toEqual([1, 2, 3]);
	expect(groups[0].id).toBe(0);
});

test('crowded mobile labels stay in view and yield to higher priority labels', () => {
	const place = labelsWithin(320, 100);
	expect(place(0, 0, 180)?.x).toBe(6);
	expect(place(319, 0, 180)).toBeUndefined();
	expect(place(319, 99, 180)?.x).toBe(134);
	expect(place(-1, 22, 80)).toBeUndefined();
	expect(place(10, 50, 310)).toBeUndefined();
});

test('small tiles reduce detail while retaining the map orientation and scale', () => {
	const preview = {
		generated_at: null,
		point_count: 600,
		group_count: 2,
		dots: Array.from({ length: 600 }, (_, i) => [i / 600, i / 1200, 'post'] as const)
	};
	const tiny = tilePoints(preview, 80, 60);
	expect(tiny.points.length).toBeLessThan(600);
	expect(tilePoints(preview, 220, 200).points).toHaveLength(600);
	const first = tiny.points[0],
		last = tiny.points.at(-1)!;
	expect(first.y).toBeGreaterThan(last.y);
	expect((last.x - first.x) / (first.y - last.y)).toBeCloseTo(2);
	expect(tiny.points.every((p) => p.x >= 0 && p.y >= 0 && p.x <= 80 && p.y <= 60)).toBe(true);
});

test('selecting a point centers its glyph under the reticle at every zoom and aspect ratio', () => {
	const center = { cx: 3, cy: 1 };
	const x = -3.68,
		y = -2.63;
	const pan = { panX: center.cx - x, panY: center.cy - y };
	for (const [w, h, k] of [
		[390, 433, 264],
		[1280, 820, 70],
		[320, 300, 33]
	]) {
		const [ox, oy] = mapOrigin(w, h, center, pan, k);
		expect(ox + x * k).toBeCloseTo(w / 2);
		expect(oy - y * k).toBeCloseTo(h / 2);
	}
});
