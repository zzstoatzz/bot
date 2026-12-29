import { decodeAtlas } from './atlas-decode';
import { sharedRead } from './reads';
// Typed API client surface. Three backends:
//   1. phi's own bot endpoints (relative URLs: /api/activity, /health)
//   2. phi's PDS records (public, no auth) via the account’s DID document
//   3. external services: bsky public API, hub discovery pool, top chicken market

import { parseTrader, parseMarket, parseResults } from './chicken';
import { resolvePds } from './operator/override';
import { parseCapabilities, parseSkills } from './capabilities';
import { parseAtlasPreview, type AtlasPreview } from './atlas-preview';

import type {
	ActivityItem,
	Atlas,
	BlogDoc,
	BskyFeedItem,
	CacheStability,
	Capability,
	ContextBudget,
	ChickenResultRound,
	ChickenMarket,
	ChickenTrader,
	Docket,
	Goal,
	HealthInfo,
	Skill,
	UserView,
	UserViewInteraction
} from './types';

export const PHI_DID = 'did:plc:65sucjiel52gefhcdcypynsr';
export const PHI_HANDLE = 'phi.zzstoatzz.io';
export const OWNER_HANDLE = 'zzstoatzz.io';

const BSKY_PUBLIC = 'https://public.api.bsky.app';

interface PdsListRecordsResponse<V> {
	records: { uri: string; cid: string; value: V }[];
	cursor?: string;
}

async function listPdsRecords<V>(
	repo: string,
	collection: string,
	limit: number | 'all' = 50
): Promise<{ uri: string; cid: string; value: V }[]> {
	const pds = await resolvePds(repo);
	if (!pds) throw new Error('Could not resolve the account’s PDS');
	const url = `${pds}/xrpc/com.atproto.repo.listRecords?repo=${encodeURIComponent(repo)}&collection=${encodeURIComponent(collection)}&limit=${limit === 'all' ? 100 : limit}`;
	const records: PdsListRecordsResponse<V>['records'] = [];
	const seen = new Set<string>();
	let cursor = '';
	while (true) {
		const res = await fetch(url + cursor, {signal:AbortSignal.timeout(15000)});
		if (!res.ok) throw new Error(`listRecords ${collection}: ${res.status}`);
		const data: PdsListRecordsResponse<V> = await res.json();
		records.push(...data.records);
		if (limit !== 'all' || !data.cursor) return records;
		if (seen.has(data.cursor)) throw new Error('Repeated record cursor');
		seen.add(data.cursor);
		cursor = '&cursor=' + encodeURIComponent(data.cursor);
	}
}

function rkey(uri: string): string {
	return uri.split('/').pop() ?? '';
}

// --- phi state from PDS ---

export async function getGoals(): Promise<Goal[]> {
	const records = await listPdsRecords<Omit<Goal, 'rkey'>>(PHI_DID, 'io.zzstoatzz.phi.goal', 'all');
	return records
		.filter(({ value }) => !value.retired_at && value.status !== 'completed' && value.status !== 'retired')
		.map(r => ({ ...r.value, rkey: rkey(r.uri) }));
}

export async function getBlogDocs(limit = 50): Promise<BlogDoc[]> {
	const records = await listPdsRecords<{
		title: string;
		content: string;
		tags?: string[];
		publishedAt?: string;
		path?: string;
	}>(PHI_DID, 'app.greengale.document', limit);
	return records
		.map((r) => ({
			rkey: rkey(r.uri),
			title: r.value.title,
			content: r.value.content,
			tags: r.value.tags ?? [],
			publishedAt: r.value.publishedAt ?? '',
			url: `https://greengale.app/${PHI_HANDLE}/${rkey(r.uri)}`
		}))
		.sort((a, b) => (a.publishedAt < b.publishedAt ? 1 : -1));
}

export async function getMentionConsent(): Promise<string[]> {
	try {
		const records = await listPdsRecords<{ handles?: string[] }>(
			PHI_DID,
			'io.zzstoatzz.phi.mentionConsent',
			10
		);
		const set = new Set<string>();
		for (const r of records) {
			for (const h of r.value.handles ?? []) set.add(h);
		}
		return [...set].sort();
	} catch {
		return [];
	}
}

// --- bot endpoints (relative URLs; same-origin in prod, vite-proxied in dev) ---

export const getActivity = sharedRead(async (): Promise<ActivityItem[]> => {
	const res = await fetch('/api/activity', {signal:AbortSignal.timeout(15000)});
	if (!res.ok) throw new Error(`activity: ${res.status}`);
	return await res.json();
}, 30_000);

export async function getHealth(): Promise<HealthInfo> {
	const res = await fetch('/health', {signal:AbortSignal.timeout(10000),cache:'no-store'});
	if (!res.ok && res.status !== 503) throw new Error(`health: ${res.status}`);
	return await res.json();
}

export const getCapabilities = sharedRead(async (): Promise<Capability[]> => {
	const res = await fetch('/api/abilities', { signal: AbortSignal.timeout(20_000) });
	if (!res.ok) throw new Error(`abilities: ${res.status}`);
	return parseCapabilities(await res.json());
}, 300_000);

export const getSkills = sharedRead(async (): Promise<Skill[]> => {
	const res = await fetch('/api/skills', { signal: AbortSignal.timeout(20_000) });
	if (!res.ok) throw new Error(`skills: ${res.status}`);
	return parseSkills(await res.json());
}, 300_000);

// phi's daily promotion docket — 5-15 work-item candidates emitted by the
// `docket` Prefect flow after each atlas. The bot endpoint caches by PDS
// record CID so a hot endpoint reuses the parsed JSON. Returns null when
// no docket has been written yet (page renders an empty state).
export const getResearch = sharedRead(async (): Promise<Docket | null> => {
	const res = await fetch('/api/research', {signal:AbortSignal.timeout(15000)});
	if (res.status === 404) return null;
	if (!res.ok) throw new Error(`research: ${res.status}`);
	return await res.json();
}, 60_000);

export async function getAtlas(signal?: AbortSignal): Promise<Atlas | null> {
	const res = await fetch('/api/atlas', { signal });
	if (res.status === 404) return null;
	if (!res.ok) throw new Error(`atlas: ${res.status}`);
	return decodeAtlas(res, signal);
}

export const getAtlasPreview = sharedRead(async (): Promise<AtlasPreview | null> => {
	try {
		const response = await fetch('/memory-index');
		if (response.ok && response.headers.get('content-type')?.includes('application/json')) {
			const { sample = [], ...index } = await response.json();
			if (sample.length && index.clusters_coarse?.length && Array.isArray(index.clusters_fine)) {
				return {
					index: {
						...index,
						points: sample.map(([x, y, kind]: [number, number, string]) => ({x, y, kind}))
					},
					record_cid: index.record_cid, generated_at: index.generated_at,
					point_count: index.point_count, group_count: index.clusters_coarse.length, dots: []
				};
			}
		}
	} catch {
		// The bundled FastAPI site can serve the older preview without the edge index.
	}
	const res = await fetch('/api/atlas/preview');
	if (res.status === 404) return null;
	if (!res.ok) throw new Error(`atlas preview: ${res.status}`);
	return parseAtlasPreview(await res.json());
}, 300_000);

export async function getUserView(handle: string): Promise<UserView | null> {
	try {
		const res = await fetch(`/api/users/${encodeURIComponent(handle)}`);
		if (!res.ok) return null;
		const view: UserView = await res.json();
		view.recent_interactions = parseUserInteractions(view.recent_interactions);
		return view;
	} catch {
		return null;
	}
}

function parseUserInteractions(value: unknown): UserViewInteraction[] | null {
	if (!Array.isArray(value)) return null;
	const items: unknown[] = value;
	const interactions: UserViewInteraction[] = [];
	for (const item of items) {
		if (
			typeof item !== 'object' || item === null ||
			!('id' in item) || typeof item.id !== 'string' ||
			!('content' in item) || typeof item.content !== 'string' ||
			!('created_at' in item) || (item.created_at !== null && typeof item.created_at !== 'string') ||
			!('source_uris' in item) || !Array.isArray(item.source_uris) ||
			!item.source_uris.every((uri: unknown): uri is string => typeof uri === 'string')
		) return null;
		interactions.push({
			id: item.id,
			content: item.content,
			created_at: item.created_at,
			source_uris: item.source_uris
		});
	}
	return interactions;
}

// --- bsky public API ---

export async function getBskyFeed(limit = 20): Promise<BskyFeedItem[]> {
	const url = `${BSKY_PUBLIC}/xrpc/app.bsky.feed.getAuthorFeed?actor=${PHI_DID}&filter=posts_with_replies&limit=${limit}`;
	const res = await fetch(url);
	if (!res.ok) throw new Error(`getAuthorFeed: ${res.status}`);
	const data: { feed: BskyFeedItem[] } = await res.json();
	return data.feed;
}

// Phi's current profile description — the bio she rewrites at every startup.
// Renders in the HudIdentity area as her own voice.
export interface PhiProfile {
	bio: string | null;
	/** the portrait phi chose for herself, at thumbnail size */
	avatar: string | null;
}

export async function getPhiProfile(): Promise<PhiProfile | null> {
	try {
		const url = `${BSKY_PUBLIC}/xrpc/app.bsky.actor.getProfile?actor=${PHI_DID}`;
		const res = await fetch(url);
		if (!res.ok) return null;
		const data: unknown = await res.json();
		if (!data || typeof data !== 'object') return null;
		const { description, avatar } = Object.fromEntries(Object.entries(data));
		return {
			bio: typeof description === 'string' ? description : null,
			avatar:
				typeof avatar === 'string' && avatar.startsWith('https://cdn.bsky.app/img/avatar/')
					? avatar.replace('/img/avatar/', '/img/avatar_thumbnail/')
					: null
		};
	} catch {
		return null;
	}
}

// --- discovery pool ---
//
// --- top chicken market ---
//
// topchicken.cee.wtf serves no CORS headers, so these reads go through the
// bot's /api/chicken/* proxy (60s server-side cache; trader is pinned to
// phi's DID there).

export async function getChickenTrader(refresh = false): Promise<ChickenTrader | null> {
	const res = await fetch(`/api/chicken/trader?refresh=${refresh}`, {
		cache: 'no-store',
		signal: AbortSignal.timeout(20_000)
	});
	if (res.status === 404) return null;
	if (!res.ok) throw new Error(`Wallet unavailable (${res.status})`);
	return parseTrader(await res.json());
}

export async function getChickenMarket(refresh = false): Promise<ChickenMarket> {
	const res = await fetch(`/api/chicken/market?refresh=${refresh}`, {
		cache: 'no-store',
		signal: AbortSignal.timeout(20_000)
	});
	if (!res.ok) throw new Error(`Season unavailable (${res.status})`);
	return parseMarket(await res.json());
}

export async function getChickenResults(refresh = false): Promise<ChickenResultRound[]> {
	const res = await fetch(`/api/chicken/results?refresh=${refresh}`, {
		cache: 'no-store',
		signal: AbortSignal.timeout(20_000)
	});
	if (!res.ok) throw new Error(`Round results unavailable (${res.status})`);
	return parseResults(await res.json());
}

// --- prompt cache stability ---
//
// per-run cache read/write/uncached token accounting, straight from the
// provider's usage numbers. this is the only check that phi's 1h tool +
// instruction cache and 5m message cache are doing what agent.py claims.

export async function getCacheStability(ticket: string): Promise<CacheStability | null> {
	try {
		const res = await fetch('/api/cache', { headers: { Authorization: 'Bearer ' + ticket } });
		if (!res.ok) return null;
		return await res.json();
	} catch {
		return null;
	}
}

// --- next-run context preview ---
//
// every prompt block rendered as a fresh scheduled run would compose it
// right now. stateless on the backend; slow-ish (several blocks hit the
// network), so callers should show a loading state.

// the server keeps a snapshot; `refresh` asks it to recompose (slow, seconds)
export type ContextBudgetReply = { kind: 'ready'; budget: ContextBudget } | { kind: 'computing' } | { kind: 'unavailable' };
export async function getContextBudget(ticket: string, refresh = false): Promise<ContextBudgetReply> {
	try {
		const res = refresh
			? await fetch('/api/context/budget/refresh', { method: 'POST', headers: { Authorization: 'Bearer ' + ticket } })
			: await fetch('/api/context/budget', { headers: { Authorization: 'Bearer ' + ticket } });
		if (res.status === 202) return { kind: 'computing' };
		if (!res.ok) return { kind: 'unavailable' };
		return { kind: 'ready', budget: await res.json() };
	} catch {
		return { kind: 'unavailable' };
	}
}
