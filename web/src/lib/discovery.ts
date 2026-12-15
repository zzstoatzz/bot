import type { ToolUsage } from './tool-usage';

const channels = [
	['web_search', 'web searches'],
	['read_web_page', 'web page reads'],
	['coral_query', 'coral queries'],
	['get_trending', 'trending queries'],
	['pub_search', 'publication searches'],
	['search_posts', 'post searches'],
	['read_feed', 'feed reads'],
	['semble_search_tools', 'semble.so tool searches'],
	['semble_call_tool', 'semble.so tool calls']
] as const;

export function publicCounts(usage: ToolUsage) {
	return channels
		.flatMap(([name, label]) => {
			const row = usage.tools.find((t) => t.name === name);
			return row ? [{ name, label, calls: row.calls }] : [];
		})
		.sort((a, b) => b.calls - a.calls);
}

export type Directory = { checkedAt: string | null; bindings: [string, string][] };
export function directory(data: unknown): Directory {
	if (
		!data ||
		typeof data !== 'object' ||
		!('sources' in data) ||
		!data.sources ||
		typeof data.sources !== 'object' ||
		Array.isArray(data.sources)
	)
		throw new Error('Invalid context map');
	const checkedAt =
		'checked_at' in data &&
		typeof data.checked_at === 'string' &&
		Number.isFinite(Date.parse(data.checked_at))
			? data.checked_at
			: null;
	const bindings = Object.entries(data.sources).filter(
		(entry): entry is [string, string] => typeof entry[1] === 'string'
	);
	return { checkedAt, bindings };
}
export function publicationState(date: string | null, now: number) {
	const age = date ? now - Date.parse(date) : NaN;
	if (!Number.isFinite(age) || age < 0) return 'check time unknown';
	return age >= 180 * 60_000 ? 'check overdue' : 'checked';
}
