import type { AtlasCluster } from './types';

export const colors = [
	'#79dfca',
	'#a9bfff',
	'#efae89',
	'#eb99be',
	'#cab0ff',
	'#78c9ef',
	'#f2d182',
	'#b6d99a'
];
export function tint(id?: number | null) {
	return id == null || id < 0 ? '#aab0bd' : colors[id % colors.length];
}

export function largest(groups: AtlasCluster[]) {
	return [...groups].sort((a, b) => (b.count ?? 0) - (a.count ?? 0));
}

export function labelsWithin(width: number, height: number) {
	const used: { x: number; y: number; w: number }[] = [];
	return (cx: number, cy: number, w: number) => {
		if (width < w + 12 || cx < 0 || cx > width || cy < 0 || cy > height) return;
		const x = Math.min(width - w - 6, Math.max(6, cx - w / 2));
		for (const y of [cy + 10, cy - 36, cy + 36, cy - 62]) {
			if (y < 4 || y + 26 > height) continue;
			if (used.some((r) => Math.abs(r.y - y) < 28 && x < r.x + r.w + 6 && x + w + 6 > r.x)) continue;
			used.push({ x, y, w });
			return { x, y, w };
		}
	};
}
