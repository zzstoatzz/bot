import type { AtlasCluster } from './types';
import type { AtlasPreview } from './atlas-preview';

export function tilePoints(preview: AtlasPreview, width: number, height: number) {
	const sample = preview.index?.points ?? [];
	const dots = sample.length
		? sample.flatMap(({ x, y, kind }) =>
				x == null || y == null ? [] : [[x, y, kind ?? 'other'] as const]
			)
		: preview.dots;
	if (!dots.length) return { points: [], project: () => ({ x: width / 2, y: height / 2 }) };
	const xs = dots.map((d) => d[0]),
		ys = dots.map((d) => d[1]);
	const left = Math.min(...xs),
		right = Math.max(...xs),
		top = Math.max(...ys),
		bottom = Math.min(...ys);
	const scale = Math.max(
		0,
		Math.min((width - 10) / Math.max(1e-6, right - left), (height - 10) / Math.max(1e-6, top - bottom))
	);
	const project = (x: number, y: number) => ({
		x: width / 2 + (x - (left + right) / 2) * scale,
		y: height / 2 - (y - (top + bottom) / 2) * scale
	});
	const count = Math.min(dots.length, Math.max(1, Math.round((width * height) / 25)));
	const points = Array.from({ length: count }, (_, i) => {
		const [x, y, kind] = dots[Math.floor((i * dots.length) / count)];
		return { ...project(x, y), kind };
	});
	return { points, project };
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

export function mapOrigin(
	width: number,
	height: number,
	center: { cx: number; cy: number },
	view: { panX: number; panY: number },
	k: number
) {
	return [width / 2 + (view.panX - center.cx) * k, height / 2 + (center.cy - view.panY) * k] as const;
}
