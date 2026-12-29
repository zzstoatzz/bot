import { PHI_DID, PHI_HANDLE } from './api';
import { defaultViewer } from './clients';

export function publicRecord(uri: string) {
	const match = /^at:\/\/([a-zA-Z0-9.:-]+)\/([a-zA-Z0-9.-]+)\/([a-zA-Z0-9._~:-]+)$/.exec(uri);
	if (!match || match.slice(1).some((part) => /^\.{1,2}$/.test(part))) return;
	const [, did, collection, rkey] = match;
	const own = did === PHI_DID || did === PHI_HANDLE;
	const kind =
		collection === 'app.bsky.feed.post'
			? 'post'
			: collection === 'app.greengale.document'
				? 'blog'
				: 'record';
	const service =
		kind === 'post'
			? 'Bluesky'
			: kind === 'blog'
				? 'greengale.app'
				: collection === 'network.cosmik.card'
					? 'semble.so'
					: 'AT Protocol';
	const label =
		kind === 'post' ? 'post' : kind === 'blog' ? 'essay' : service === 'semble.so' ? 'card' : collection;
	const viewer = defaultViewer(kind);
	return {
		service,
		label,
		own,
		viewer: viewer.domain,
		href: viewer.url({ did, handle: own && kind === 'blog' ? PHI_HANDLE : did, collection, rkey })
	} as const;
}

export function publicPage(value?: string | null) {
	if (!value) return;
	try {
		const url = new URL(value);
		if (url.protocol === 'https:' && !url.username && !url.password) return url;
	} catch {
		return;
	}
}

// A reviewed dashboard belongs to this record, independent of its editable title.
export function goalLabel(goal: { kind?: string; status?: string; blocked_by?: string }) {
	const noun = goal.kind === 'practice' || goal.kind === 'interest' ? 'practice' : 'goal';
	return goal.status === 'paused' || goal.blocked_by?.trim() ? 'paused ' + noun : noun;
}

export function goalDashboard(key: string) {
	if (key === '3mpovmamgkp2l') return { href: '/market', label: 'Top Chicken market' };
}

export function goalReferences(uris: unknown): string[] {
	if (!Array.isArray(uris)) return [];
	return uris.filter(
		(uri) =>
			typeof uri === 'string' &&
			/\/(app\.bsky\.feed\.post|org\.tangled\.track\.ticket)\//.test(uri) &&
			publicRecord(uri)
	);
}
