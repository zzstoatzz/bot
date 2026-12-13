import type { Capability, Skill } from './types';

function entries(value: unknown): Record<string, unknown>[] {
	if (!Array.isArray(value)) throw new Error('Invalid capability inventory');
	return value.map((item) => {
		if (!item || typeof item !== 'object' || Array.isArray(item))
			throw new Error('Invalid capability entry');
		return Object.fromEntries(Object.entries(item));
	});
}
function text(value: unknown): string {
	if (typeof value !== 'string') throw new Error('Invalid capability text');
	return value;
}
export function parseCapabilities(value: unknown): Capability[] {
	return entries(value).map((entry) => {
		if (typeof entry.operator_only !== 'boolean') throw new Error('Invalid authorization marker');
		return {
			name: text(entry.name),
			description: text(entry.description),
			operator_only: entry.operator_only,
		};
	});
}
export function parseSkills(value: unknown): Skill[] {
	return entries(value).map((entry) => {
		if (!Array.isArray(entry.resources)) throw new Error('Invalid skill resources');
		return {
			name: text(entry.name),
			description: text(entry.description),
			resources: entry.resources.map(text),
		};
	});
}

const domains = [
	[
		'Research',
		'Search the web and read feeds',
		/(?:^|-)(?:web|coral|trending|urls|feed|thread|search-posts|read-posts|record-media)(?:-|$)/,
	],
	[
		'Memory',
		'Recall notes and library records',
		/(?:^|-)(?:memory|notebook|atlas|archive|cosmik|remembered|operator-notes)(?:-|$)/,
	],
	[
		'Social',
		'Find people and revisit encounters',
		/(?:^|-)(?:people|follow|encounters?|own-(posts|likes)|account)(?:-|$)/,
	],
	[
		'Publishing',
		'Compose posts, images and essays',
		/(?:^|-)(?:post|publish|blog|public-revision|humanizer|grain|image|curation)(?:-|$)/,
	],
	[
		'Identity',
		'Shape voice, profile and goals',
		/(?:^|-)(?:persona|bio|goals?|personality|influences|write-self|self-presentation)(?:-|$)/,
	],
	[
		'Systems',
		'Inspect code, protocols and traces',
		/(?:^|-)(?:infra|xrpc|lexicon|pdsx|relay|own-source|prompt|traces)(?:-|$)/,
	],
	['Operator', 'Report to Nate and request work', /(?:^|-)(?:operator|workflow)(?:-|$)/],
	['Trading', 'Test strategies and place trades', /(?:^|-)(?:chicken)(?:-|$)/],
	['Other', 'Explore unclassified capabilities', /.*/],
] as const;

export function groupCapabilities<T extends { name: string }>(entries: T[]) {
	const groups = domains.map(([title, summary]) => ({ title, summary, members: [] as T[] }));
	for (const entry of entries) {
		const name = entry.name.toLowerCase().replaceAll('_', '-');
		const index = domains.findIndex(([, , pattern]) => pattern.test(name));
		groups[index].members.push(entry);
	}
	return groups.filter((group) => group.members.length);
}
