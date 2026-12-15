import { expect, test } from 'bun:test';
import { getAtlas } from '../../web/src/lib/api';

test('the atlas reads only its own endpoint and closing cancels the response', async () => {
	const original = globalThis.fetch;
	const controller = new AbortController();
	const urls: string[] = [];
	try {
		globalThis.fetch = (async (url, options) => {
			urls.push(String(url));
			expect(options?.signal).toBe(controller.signal);
			return new Promise<Response>((_, reject) => {
				controller.signal.addEventListener('abort', () => reject(controller.signal.reason));
			});
		}) as typeof fetch;
		const pending = getAtlas(controller.signal);
		controller.abort();
		await expect(pending).rejects.toThrow();
		expect(urls).toEqual(['/api/atlas']);
	} finally {
		globalThis.fetch = original;
	}
});
