import { expect, test } from 'bun:test';
import { getGoals, PHI_DID } from '../../web/src/lib/api';

test('goals follow Phi to the server in her DID document', async () => {
	const original = globalThis.fetch;
	const requests: string[] = [];
	globalThis.fetch = (async (input: RequestInfo | URL) => {
		requests.push(String(input));
		return Response.json(requests.length === 1
			? { service: [{ type: 'AtprotoPersonalDataServer', serviceEndpoint: 'https://moved.example' }] }
			: { records: [{ uri: `at://${PHI_DID}/io.zzstoatzz.phi.goal/abc`, value: { title: 'Test goal' } }] });
	}) as typeof fetch;
	try {
		expect(await getGoals()).toEqual([{ rkey: 'abc', title: 'Test goal' }]);
		expect(requests[0]).toBe('https://plc.directory/' + PHI_DID);
		const url = new URL(requests[1]);
		expect(url.origin).toBe('https://moved.example');
		expect(url.searchParams.get('repo')).toBe(PHI_DID);
		expect(url.searchParams.get('collection')).toBe('io.zzstoatzz.phi.goal');
	} finally {
		globalThis.fetch = original;
	}
});
