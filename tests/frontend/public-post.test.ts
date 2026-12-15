import { expect, test } from 'bun:test';
import { latestPost } from '../../web/src/lib/public-post';
import { PHI_DID } from '../../web/src/lib/api';

const post = {
	type: 'post' as const,
	uri: `at://${PHI_DID}/app.bsky.feed.post/example`,
	text: 'hello',
	time: '2026-12-14T08:00:00Z',
};

test('only a public post by Phi can appear as her words', () => {
	expect(latestPost([
		{ ...post, type: 'note' },
		{ ...post, type: 'url' },
		{ ...post, uri: 'at://did:plc:someone/app.bsky.feed.post/example' },
		{ ...post, time: 'unknown' },
		{ ...post, text: ' ' },
	])).toBeUndefined();
});

test('the newest post wins regardless of feed order', () => {
	const newer = { ...post, time: '2026-12-15T08:00:00Z' };
	expect(latestPost([post, newer])).toBe(newer);
	expect(latestPost([newer, post])).toBe(newer);
});
