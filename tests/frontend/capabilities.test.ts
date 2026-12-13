import { expect, test } from 'bun:test';
import { groupCapabilities, parseCapabilities, parseSkills } from '../../web/src/lib/capabilities';

test('an unavailable or malformed inventory cannot masquerade as an empty list', () => {
	expect(parseCapabilities([])).toEqual([]);
	expect(() => parseCapabilities({ error: 'unavailable' })).toThrow();
	expect(() =>
		parseSkills([{ name: 'self-traces', description: 'Read history', resources: null }]),
	).toThrow();
});
test('authorization markers survive parsing and cannot be inferred from truthy strings', () => {
	const tool = {
		name: 'request_workflow',
		description: 'Request work',
		operator_only: true,
	};
	expect(parseCapabilities([tool])).toEqual([tool]);
	expect(() => parseCapabilities([{ ...tool, operator_only: 'false' }])).toThrow();
});

test('purpose groups partition both inventories and retain unclassified entries', () => {
	const names = [
		'web_search',
		'read-thread',
		'find-remembered-post',
		'follow_user',
		'publish_blog_post',
		'write_self',
		'self-traces',
		'request_workflow',
		'check_top_chicken',
		'new_protocol',
	];
	const entries = names.map((name) => ({ name, operator_only: name === 'request_workflow' }));
	const groups = groupCapabilities(entries);
	expect(groups.map((g) => g.title)).toEqual([
		'Research',
		'Memory',
		'Social',
		'Publishing',
		'Identity',
		'Systems',
		'Operator',
		'Trading',
		'Other',
	]);
	expect(groups.flatMap((g) => g.members)).toEqual(entries);
	expect(groupCapabilities(entries.slice(0, 2))).toHaveLength(1);
	expect(groupCapabilities([])).toEqual([]);
});
