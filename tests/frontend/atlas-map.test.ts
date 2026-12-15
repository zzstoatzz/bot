import { expect, test } from 'bun:test';
import { largest, labelsWithin } from '../../web/src/lib/atlas-map';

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
