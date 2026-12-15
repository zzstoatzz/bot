import { sharedRead } from '../reads';
// public, unauthenticated read of the operator's override record — used by
// the cockpit banner and the /operator page. DID doc -> PDS -> getRecord,
// no appview. mirrors bot/core/override.py.

// must match owner_did in bot config (a did:plc is permanent).
export const OPERATOR_DID = 'did:plc:xbtmt2zjwlrfegqvch7fboei';
// lives here, not in oauth.ts: the banner on every page reads the override,
// and importing from oauth.ts would ship the whole OAuth client with it
export const OVERRIDE_COLLECTION = 'io.zzstoatzz.phi.override';

export interface Override {
	active: boolean;
	message: string;
	updatedAt?: string;
}

let pdsCache: string | null = null;

export async function resolvePds(did: string): Promise<string | null> {
	if (did === OPERATOR_DID && pdsCache) return pdsCache;
	try {
		const url = did.startsWith('did:plc:')
			? `https://plc.directory/${did}`
			: `https://${did.replace('did:web:', '')}/.well-known/did.json`;
		const doc = await (await fetch(url)).json();
		const svc = (doc.service ?? []).find(
			(s: { type: string }) => s.type === 'AtprotoPersonalDataServer'
		);
		const pds = svc?.serviceEndpoint ?? null;
		if (did === OPERATOR_DID) pdsCache = pds;
		return pds;
	} catch {
		return null;
	}
}

const readOperator = sharedRead(() => readOverride(OPERATOR_DID).catch(() => null), 0);

export function fetchOverride(did: string = OPERATOR_DID) {
	return did === OPERATOR_DID ? readOperator() : readOverride(did);
}

async function readOverride(did: string): Promise<Override | null> {
	const pds = await resolvePds(did);
	if (!pds) return null;
	const params = new URLSearchParams({
		repo: did,
		collection: OVERRIDE_COLLECTION,
		rkey: 'self'
	});
	const res = await fetch(`${pds}/xrpc/com.atproto.repo.getRecord?${params}`);
	if (res.status === 400) return { active: false, message: '' }; // no record yet
	if (!res.ok) return null;
	const value = (await res.json()).value ?? {};
	return {
		active: Boolean(value.active),
		message: String(value.message ?? ''),
		updatedAt: value.updatedAt
	};
}
