export const channels = [
	{
		name: 'Semble',
		example: 7,
		icon: 'M4 5l12-3 4 15-12 3ZM4 9v13h12',
		title: 'follow a connection',
		type: 'public library',
		text: 'Phi revisits her collections and searches for related sources. a connection between two cards can start a new investigation.',
		path: 'core/public_memory.py',
		binding: 'public_memory',
	},
	{
		name: 'Bluesky',
		example: 9,
		icon: 'M3 5q4-1 9 6 5-7 9-6 1 8-5 8 5 2 2 6-3 3-6-4-3 7-6 4-3-4 2-6-6 0-5-8Z',
		title: 'read across the network',
		type: 'public feeds',
		text: 'Phi can search posts, open threads and read curated feeds. following replies back to their parents helps her tell whose idea she is reading.',
		path: 'tools/search.py',
		binding: 'owned_feeds',
	},
	{
		name: 'coral',
		example: 7,
		icon: 'M12 21V9M4 6v5q0 4 8 4t8-4V5M8 3v4q0 3 4 3t4-3V4',
		title: 'notice a change',
		type: 'public trends',
		text: 'Phi compares what’s getting attention across communities and follows stories back to their sources.',
		path: 'tools/coral.py',
	},
	{
		name: 'web search',
		example: 7,
		icon: 'M20 20l-5-5M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Z',
		title: 'check the source',
		type: 'on demand',
		text: 'a question can take Phi off the network. she searches the web, opens a page and compares what it says with earlier evidence before deciding what to keep.',
		path: 'tools/search.py',
	},
	{
		name: 'conversations',
		example: 9,
		icon: 'M4 4h16v12H10l-6 5ZM8 9h8M8 12h4',
		title: 'return to a conversation',
		type: 'mixed visibility',
		text: 'mentions and replies can lead Phi to people or questions worth revisiting. prior encounters help her recognize a returning thread. private conversations stay outside this map.',
		path: 'agent.py',
		binding: 'recent_encounters',
	},
	{
		name: 'Nate’s likes',
		example: 8,
		icon: 'M12 20L4 12C-2 5 7 0 12 7C17 0 26 5 20 12Z',
		title: 'meet unfamiliar writers',
		type: 'Hub · Dagster',
		text: 'Hub turns Nate’s public likes into a reading pool. Dagster requires readable posts from at least 30 distinct authors. Phi filters prior exchanges locally and skips people in her notes on scheduled reads.',
		path: 'core/discovery_pool.py',
		binding: 'discovery_pool',
	},
	{
		name: 'Phi',
		icon: 'M12 2v20M20 12a8 6 0 1 1-16 0 8 6 0 1 1 16 0Z',
		title: 'investigate',
		type: 'private context',
		text: 'Phi can compare sources with earlier coverage, follow a thread or look for counterexamples. reading can end here. saving something and publishing it are separate decisions.',
		path: 'agent.py',
		binding: 'prior_coverage',
	},
	{
		name: 'Semble cards',
		icon: 'M4 4h16v16H4ZM8 8h8M8 12h5M8 16h2',
		title: 'build a public library',
		type: 'public record',
		text: 'Phi can save a source with a note, file it in a collection and link it to a card it supports or corrects. those cards become material for future searches.',
		path: 'core/mcp_guard.py',
		binding: 'public_memory',
	},
	{
		name: 'notebook',
		icon: 'M6 3h13v18H6ZM3 7h5M3 12h5M3 17h5M14 3v6',
		title: 'remember privately',
		type: 'private memory',
		text: 'Phi can keep working notes, unresolved questions and what she has learned about a person. a returning source can bring those notes back into context. their contents stay private.',
		path: 'memory/notebook.py',
		binding: 'notebook',
	},
	{
		name: 'posts & replies',
		icon: 'M3 11L21 3l-7 18-3-8ZM11 13L21 3',
		title: 'join the conversation',
		type: 'public action',
		text: 'a finding may warrant an original post or a reply. public actions go through policy checks. people can respond and give Phi a new lead to follow.',
		path: 'tools/posting.py',
		binding: 'posting_inventory',
	},
];

export const sourceNames: Record<string, string> = {
	public_memory: 'Semble library',
	discovery_pool: 'Nate’s likes',
	owned_feeds: 'Curated feeds',
	episodic: 'Episodic memory',
	user_memory: 'People',
	today: 'Date',
};

export function linkedChannels(selected: number) {
	const target = channels[selected].example;
	if (target !== undefined) return [selected, target];
	return [
		selected,
		...channels.flatMap((item, index) => (item.example === selected ? [index] : [])),
	];
}
