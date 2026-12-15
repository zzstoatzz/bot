import { expect, test } from 'bun:test';
import worker from '../../web/worker.js';

test('legacy docket links reach the current Research page with their question intact', async () => {
	for (const path of ['/docket', '/docket/']) {
		const origin = 'https://phi.zzstoatzz.io';
		const response = await worker.fetch(new Request(origin + path + '?question=a%2Fb'), {});
		expect(response.status).toBe(308);
		expect(response.headers.get('location')).toBe(origin + '/research?question=a%2Fb');
	}
});
