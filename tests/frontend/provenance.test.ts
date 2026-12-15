import { expect, test } from 'bun:test';
import { publicRecord, publicPage, goalReferences, goalDashboard } from '../../web/src/lib/provenance';
import { PHI_DID, PHI_HANDLE } from '../../web/src/lib/api';

test('collection determines the service independently of the viewer and author', () => {
	const uri = 'at://' + PHI_DID + '/';
	expect(publicRecord(uri + 'app.greengale.document/abc')).toMatchObject({
		service: 'greengale.app',
		href: 'https://greengale.app/' + PHI_HANDLE + '/abc',
		own: true
	});
	expect(publicRecord(uri + 'network.cosmik.card/abc')).toMatchObject({
		service: 'semble.so',
		viewer: 'pdsls.dev'
	});
	expect(publicRecord('at://did:plc:someone/app.bsky.feed.post/xyz')).toMatchObject({
		service: 'Bluesky',
		own: false
	});
	expect(publicRecord(uri + 'org.tangled.track.ticket/abc')?.service).toBe('AT Protocol');
	expect(publicRecord('at://bad/name/..')).toBeUndefined();
	expect(publicPage('javascript:alert(1)')).toBeUndefined();
	expect(publicPage('https://news.example/story')?.hostname).toBe('news.example');
});
test('the market dashboard is scoped to its reviewed goal', () => {
	expect(goalDashboard('3mpovmamgkp2l')?.href).toBe('/market');
	expect(goalDashboard('chicken market')).toBeUndefined();
});
test('only explicit public post and ticket references appear on goals', () => {
	const uri = 'at://' + PHI_DID + '/app.bsky.feed.post/abc';
	expect(
		goalReferences([
			uri,
			uri.replace('app.bsky.feed.post', 'example.private'),
			null,
			'https://example.com'
		])
	).toEqual([uri]);
	expect(goalReferences(undefined)).toEqual([]);
});
