import { test, expect } from 'bun:test';
import { sharedRead } from '../../web/src/lib/reads';

test('overlapping reads share a request and explicit refresh bypasses a warm result', async () => {
	let calls = 0;
	const read = sharedRead(async () => ++calls, 60_000);
	expect(await Promise.all([read(), read(), read(true)])).toEqual([1, 1, 1]);
	expect(await read()).toBe(1);
	expect(await read(true)).toBe(2);
});

test('failures, missing data and zero lifetime do not stick', async () => {
	let calls = 0;
	const read = sharedRead(async () => {
		if (++calls === 1) throw new Error('offline');
		return calls === 2 ? null : calls;
	}, 60_000);
	await expect(read()).rejects.toThrow('offline');
	expect(await read()).toBeNull();
	expect(await read()).toBe(3);
	const fresh = sharedRead(async () => ++calls, 0);
	expect(await fresh()).toBe(4);
	expect(await fresh()).toBe(5);
});
