import { expect, test } from 'bun:test';
import { directory, publicCounts, publicationState } from '../../web/src/lib/discovery';
import type { ToolUsage } from '../../web/src/lib/tool-usage';

test('public counts exclude unrelated tools, traces and arguments and preserve an observed zero', () => {
	const usage = {
		tools: [
			{ name: 'coral_query', calls: 0, trace: 'private' },
			{ name: 'read_notebook', calls: 8 },
			{ name: 'web_search', calls: 5 }
		]
	} as unknown as ToolUsage;
	expect(publicCounts(usage)).toEqual([
		{ name: 'web_search', label: 'web searches', calls: 5 },
		{ name: 'coral_query', label: 'coral queries', calls: 0 }
	]);
});
test('the directory projects bindings only and freshness belongs to the publication', () => {
	const date = '2026-01-01T00:00:00Z';
	expect(
		directory({ checked_at: date, sources: { public_memory: 'library' }, activity: { private: true } })
	).toEqual({ checkedAt: date, bindings: [['public_memory', 'library']] });
	expect(publicationState(date, Date.parse(date) + 180 * 60000)).toBe('check overdue');
	expect(publicationState(null, 0)).toBe('check time unknown');
	expect(publicationState(date, 0)).toBe('check time unknown');
	expect(() => directory({ sources: [] })).toThrow();
});
