import { expect, test } from 'bun:test';
import { goalLabel } from '../../web/src/lib/provenance';
import { getGoals, PHI_DID } from '../../web/src/lib/api';

test('goals follow Phi to the server in her DID document', async () => {
	const original = globalThis.fetch;
	const requests: string[] = [];
	globalThis.fetch = (async (input: RequestInfo | URL) => {
		requests.push(String(input));
		return Response.json(requests.length === 1
			? { service: [{ type: 'AtprotoPersonalDataServer', serviceEndpoint: 'https://moved.example' }] }
			: requests.length === 2
			? { cursor: 'next+', records: [
				{ uri: 'old', value: { retired_at: 'yesterday' } },
				{ uri: 'closed', value: { status: 'retired' } },
				{ uri: 'done', value: { status: 'completed' } }
			] }
			: { records: [{ uri: `at://${PHI_DID}/io.zzstoatzz.phi.goal/abc`, value: { title: 'Test goal' } }] });
	}) as typeof fetch;
	try {
		expect(await getGoals()).toEqual([{ rkey: 'abc', title: 'Test goal' }]);
		expect(new URL(requests[2]).searchParams.get('cursor')).toBe('next+');
		expect(requests[0]).toBe('https://plc.directory/' + PHI_DID);
		const url = new URL(requests[1]);
		expect(url.origin).toBe('https://moved.example');
		expect(url.searchParams.get('repo')).toBe(PHI_DID);
		expect(url.searchParams.get('collection')).toBe('io.zzstoatzz.phi.goal');
	} finally {
		globalThis.fetch = original;
	}
});

test('scope and pause are independent', () => {
	expect(goalLabel({})).toBe('goal');
	expect(goalLabel({ kind: 'practice' })).toBe('practice');
	expect(goalLabel({ status: 'paused' })).toBe('paused goal');
	expect(goalLabel({ kind: 'interest' })).toBe('practice');
	expect(goalLabel({ blocked_by: 'no round' })).toBe('paused goal');
	expect(goalLabel({ kind: 'interest', blocked_by: 'break' })).toBe('paused practice');
});
