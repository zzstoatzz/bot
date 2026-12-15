import type { AtlasPreview } from './atlas-preview';
import { atlasPalette } from './atlas-palette';

const labels: Record<string, string> = {
	post: 'posts', observation: 'observations', episodic: 'episodes',
	interaction: 'interactions', note: 'notes', blog: 'essays', url: 'links',
	'handle-engaged': 'people', goal: 'goals', summary: 'summaries',
};

export function sampleKinds(dots: AtlasPreview['dots']) {
	const counts = new Map<string, number>();
	for (const [, , kind] of dots) counts.set(kind, (counts.get(kind) ?? 0) + 1);
	const ranked = [...counts].sort((a, b) => b[1] - a[1]);
	const groups = ranked.slice(0, ranked.length > 4 ? 3 : 4).map(([kind, count]) => ({
		label: labels[kind] ?? kind, color: atlasPalette[kind]?.core ?? atlasPalette.other.core,
		count, kinds: [kind],
	}));
	if (ranked.length > 4) {
		const rest = ranked.slice(3);
		groups.push({
			label: 'other', color: atlasPalette.other.core,
			count: rest.reduce((total, [, n]) => total + n, 0),
			kinds: rest.map(([kind]) => kind),
		});
	}
	return groups;
}
