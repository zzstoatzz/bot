<script lang="ts">
	import { onDestroy, onMount, untrack, tick } from 'svelte';
	import type { Atlas, DocketCandidate } from '$lib/types';
	import { largest, labelsWithin, mapOrigin } from '$lib/atlas-map';
	import { createField } from '$lib/atlas-field';
	import { atlasPalette } from '$lib/atlas-palette';

	interface Props {
		atlas: Atlas;
		initialCluster?: number;
		initialRegion?: number;
		full: boolean;
		loading: boolean;
		failed: boolean;
		loadRecords: () => Promise<void>;
		questions?: DocketCandidate[];
		inspectCluster: () => void;
		onClose: () => void;
	}

	let {
		atlas,
		full,
		loading,
		failed,
		loadRecords,
		initialRegion,
		initialCluster,
		questions = [],
		inspectCluster,
		onClose
	}: Props = $props();

	type Point = Atlas['points'][number];
	type Cluster = Atlas['clusters_coarse'][number];
	type Bounds = { minX: number; maxX: number; minY: number; maxY: number; cx: number; cy: number };

	type PointLink = { href: string; label: string; note: string };

	function dated(value?: string): string {
		if (!value) return 'unknown';
		const date = new Date(value);
		return Number.isNaN(date.getTime()) ? 'unknown' : date.toLocaleString();
	}

	function relationship(status?: string): string {
		return (
			{
				raw: 'no nearby public anchor',
				promoted: 'public material in cluster',
				summarized: 'summary in cluster',
				connected: 'explicit public connection'
			}[status ?? ''] ?? ''
		);
	}

	let canvas: HTMLCanvasElement;
	let field: HTMLCanvasElement;
	let renderer: ReturnType<typeof createField>;
	function restoreField() {
		renderer = createField(field, drawGlyph);
		scheduleFrame();
	}
	function loseField(e: Event) {
		e.preventDefault();
		renderer = undefined;
		scheduleFrame();
	}
	let W = 0;
	let H = 0;
	let dpr = 1;
	let frame = 0;
	let bounds: Bounds | null = null;
	let scale = 1;
	let view = $state({ zoom: 1, panX: 0, panY: 0 });

	let selected = $state.raw<Point | null>(null);
	$effect(() => {
		if (selected?.cluster_fine != null) untrack(() => void inspectCluster());
	});
	let dragging = false;
	let dragStart = { x: 0, y: 0, panX: 0, panY: 0 };
	let pinchStart: {
		distance: number;
		zoom: number;
		focalX: number;
		focalY: number;
	} | null = null;
	let moved = false;
	let ro: ResizeObserver | null = null;
	const activePointers = new Map<number, { x: number; y: number }>();

	const minZoom = 1;
	const maxZoom = 180;

	const atlasById = $derived.by(() => {
		const byId = new Map<string, Point>();
		for (const point of atlas.points) if (point.id) byId.set(point.id, point);
		return byId;
	});

	function pointKind(kind: string | undefined): string {
		return (kind ?? 'point').replaceAll('-', ' ');
	}

	function refs(p: Point): Record<string, unknown> {
		return typeof p.refs === 'object' && p.refs !== null ? (p.refs as Record<string, unknown>) : {};
	}

	function parseAtUri(uri: string): { authority: string; collection?: string; rkey?: string } | null {
		const match = uri.match(/^at:\/\/([^/]+)(?:\/([^/]+)(?:\/([^/]+))?)?$/);
		if (!match) return null;
		return {
			authority: match[1],
			collection: match[2],
			rkey: match[3]
		};
	}

	function recordViewer(uri: string): string {
		const parsed = parseAtUri(uri);
		if (!parsed?.collection || !parsed.rkey) return `https://pdsls.dev/${encodeURIComponent(uri)}`;
		return `https://pdsls.dev/at/${parsed.authority}/${parsed.collection}/${parsed.rkey}`;
	}

	function urlInLabel(p: Point): string | null {
		const match = String(p.label ?? '').match(/https?:\/\/[^\s)]+/);
		return match?.[0] ?? null;
	}

	function pointLinks(p: Point): PointLink[] {
		const r = refs(p);
		const links: PointLink[] = [];
		if (Array.isArray(r.source_uris)) {
			for (const uri of r.source_uris) {
				if (typeof uri !== 'string') continue;
				const source = parseAtUri(uri);
				if (source?.collection && source.rkey) {
					links.push({
						href:
							source.collection === 'app.bsky.feed.post'
								? `https://bsky.app/profile/${source.authority}/post/${source.rkey}`
								: recordViewer(uri),
						label: source.collection === 'app.bsky.feed.post' ? 'source post' : 'source record',
						note: source.collection === 'app.bsky.feed.post' ? '' : source.collection
					});
				} else if (/^https?:\/\//.test(uri)) {
					links.push({ href: uri, label: 'source page', note: uri.split('/')[2] });
				}
			}
		}
		const handle = typeof r.handle === 'string' ? r.handle : null;
		const atUri = typeof r.at_uri === 'string' ? r.at_uri : null;
		const parsed = atUri ? parseAtUri(atUri) : null;
		if (parsed?.collection === 'app.bsky.feed.post' && parsed.rkey) {
			links.push({
				href: `https://bsky.app/profile/${parsed.authority}/post/${parsed.rkey}`,
				label: 'open post',
				note: 'public Bluesky record'
			});
		}
		if (handle) {
			links.push({
				href: `https://bsky.app/profile/${handle}`,
				label: 'open profile',
				note: '@' + handle
			});
		}
		const embedded = urlInLabel(p);
		if (embedded) {
			links.push({ href: embedded, label: 'open url', note: 'URL carried by card' });
		}
		if (atUri) {
			links.push({
				href: recordViewer(atUri),
				label: parsed?.collection === 'app.bsky.feed.post' ? 'raw record' : 'open record',
				note: parsed?.collection ?? 'AT Protocol record'
			});
		}
		const unique = [...new Map(links.map((link) => [link.href, link])).values()];
		const posts = unique.filter((link) => link.label === 'source post');
		if (posts.length > 1) posts.forEach((post, i) => (post.label += ' ' + (i + 1)));
		return unique;
	}

	function pointFingerprint(p: Point): string {
		const r = refs(p);
		if (typeof r.tpuf_namespace === 'string' && typeof r.tpuf_id === 'string')
			return `${r.tpuf_namespace} · ${r.tpuf_id}`;
		if (typeof r.collection === 'string') return r.collection;
		if (typeof r.observation_count === 'number') return `${r.observation_count} observations`;
		return p.id ?? 'atlas point';
	}

	function computeBounds(): Bounds | null {
		const pts = [...atlas.clusters_coarse, ...atlas.clusters_fine, ...(atlas.points ?? [])];
		if (!pts.length) return null;
		let minX = Infinity;
		let maxX = -Infinity;
		let minY = Infinity;
		let maxY = -Infinity;
		for (const p of pts) {
			if (!placed(p)) continue;
			const x = p.x;
			const y = p.y;
			minX = Math.min(minX, x);
			maxX = Math.max(maxX, x);
			minY = Math.min(minY, y);
			maxY = Math.max(maxY, y);
		}
		if (!Number.isFinite(minX)) return null;
		const dx = Math.max(0.001, maxX - minX);
		const dy = Math.max(0.001, maxY - minY);
		minX -= dx * 0.08;
		maxX += dx * 0.08;
		minY -= dy * 0.08;
		maxY += dy * 0.08;
		return { minX, maxX, minY, maxY, cx: (minX + maxX) / 2, cy: (minY + maxY) / 2 };
	}

	function updateScale() {
		if (!bounds) return;
		scale = Math.max(0.01, Math.min(W / (bounds.maxX - bounds.minX), H / (bounds.maxY - bounds.minY)));
	}

	function dataToScreen(x: number, y: number): [number, number] {
		if (!bounds) return [0, 0];
		const k = scale * view.zoom;
		const [ox, oy] = mapOrigin(W, H, bounds, view, k);
		return [ox + x * k, oy - y * k];
	}

	function screenToData(x: number, y: number): [number, number] {
		if (!bounds) return [0, 0];
		return [
			(x - W / 2) / (scale * view.zoom) + bounds.cx - view.panX,
			-(y - H / 2) / (scale * view.zoom) + bounds.cy - view.panY
		];
	}

	function scheduleFrame() {
		if (!frame) frame = requestAnimationFrame(draw);
	}

	function placed<T extends { x?: number; y?: number }>(p: T): p is T & { x: number; y: number } {
		return Number.isFinite(p.x) && Number.isFinite(p.y);
	}

	let region = $state.raw<Cluster>();
	let topic = $state.raw<Cluster>();
	let panel: HTMLElement;
	let browse: HTMLButtonElement;
	let expanded = $state(false);
	let hover = $state.raw<Point | null>(null);
	const kinds = $derived.by(() => {
		const found = new Set(atlas.points.map((p) => p.kind));
		return Object.entries(atlasPalette).filter(([kind]) => found.has(kind));
	});
	let limit = $state(20);
	let query = $state('');
	const regions = $derived(largest(atlas.clusters_coarse));
	const topics = $derived(largest(atlas.clusters_fine));
	const children = $derived(topics.filter((t) => t.parent_coarse === region?.id));
	const nearby = $derived.by(() => {
		const center = topic;
		if (!center || !placed(center)) return [];
		const distance = (c: Cluster) => (placed(c) ? Math.hypot(c.x - center.x, c.y - center.y) : Infinity);
		return children
			.filter((c) => c.id !== center.id && placed(c))
			.sort((a, b) => distance(a) - distance(b))
			.slice(0, 3);
	});
	const records = $derived(
		full
			? atlas.points.filter((p) =>
					topic ? p.cluster_fine === topic.id : !region || p.cluster_coarse === region.id
				)
			: []
	);
	const term = $derived(query.trim().toLowerCase());
	const matches = $derived(
		term ? records.filter((p) => p.label?.toLowerCase().includes(term)) : records
	);
	const groupsInScope = $derived.by(() => {
		if (topic) return [];
		if (!term) return region ? children : regions;
		return (region ? children : [...regions, ...topics]).filter((group) =>
			group.label?.toLowerCase().includes(term)
		);
	});
	const points = $derived(atlas.points.filter(placed));
	type Hit = {
		x: number;
		y: number;
		group?: Cluster;
		point?: Point;
		coarse?: boolean;
		box?: { x: number; y: number; w: number };
	};
	const hits: Hit[] = [];
	let zoomLevel = 1;
	function swatch(kind?: string) {
		return atlasPalette[kind ?? 'other'] ?? atlasPalette.other;
	}
	function dominantKind(kindCounts: Record<string, number> | undefined): string {
		let best = 'other';
		let count = -1;
		for (const [kind, n] of Object.entries(kindCounts ?? {})) {
			if (n > count) {
				best = kind;
				count = n;
			}
		}
		return best;
	}

	function rgba(hex: string, alpha: number): string {
		const h = hex.replace('#', '');
		const r = parseInt(h.slice(0, 2), 16);
		const g = parseInt(h.slice(2, 4), 16);
		const b = parseInt(h.slice(4, 6), 16);
		return `rgba(${r}, ${g}, ${b}, ${alpha})`;
	}

	function label(ctx: CanvasRenderingContext2D, text: string, x: number, y: number, max = 44) {
		const out = text.length > max ? `${text.slice(0, max - 1)}…` : text;
		ctx.lineWidth = 3;
		ctx.strokeStyle = 'rgba(2, 4, 8, 0.84)';
		ctx.strokeText(out, x, y);
		ctx.fillText(out, x, y);
	}

	const halos = new Map<string, HTMLCanvasElement>();
	function halo(c: (typeof atlasPalette)[string], alpha: number) {
		const key = c.core + alpha;
		const cached = halos.get(key);
		if (cached) return cached;
		const sprite = document.createElement('canvas');
		sprite.width = sprite.height = 192;
		const brush = sprite.getContext('2d')!;
		const grad = brush.createRadialGradient(96, 96, 0, 96, 96, 96);
		grad.addColorStop(0, rgba(c.core, alpha * 1.7));
		grad.addColorStop(0.42, rgba(c.mid, alpha));
		grad.addColorStop(1, rgba(c.edge, 0));
		brush.fillStyle = grad;
		brush.fillRect(0, 0, 192, 192);
		halos.set(key, sprite);
		return sprite;
	}
	function drawHalos(
		ctx: CanvasRenderingContext2D,
		clusters: Cluster[],
		alpha: number,
		radiusScale: number
	) {
		for (const cl of clusters) {
			if (typeof cl.x !== 'number' || typeof cl.y !== 'number') continue;
			const [x, y] = dataToScreen(cl.x, cl.y);
			const radius = Math.max(
				18,
				Math.min(140, Math.sqrt(cl.count ?? 1) * radiusScale * zoomLevel * Math.min(1, W / 680))
			);
			if (x + radius < 0 || x - radius > W || y + radius < 0 || y - radius > H) continue;
			const c = swatch(
				dominantKind(cl.kind_counts ?? regions.find((r) => r.id === cl.parent_coarse)?.kind_counts)
			);
			ctx.drawImage(halo(c, alpha), x - radius, y - radius, 2 * radius, 2 * radius);
			if (zoomLevel < 1.8 && (cl.count ?? 0) > 55) {
				ctx.strokeStyle = rgba(c.core, alpha * 0.48);
				ctx.lineWidth = 0.55;
				ctx.beginPath();
				ctx.ellipse(x, y, radius * 0.82, radius * 0.36, -0.18, 0, Math.PI * 2);
				ctx.stroke();
			}
		}
	}

	function baseRadius() {
		return zoomLevel < 2 ? (W < 600 ? 0.72 : 1.05) : Math.min(4.6, 1.15 + zoomLevel * 0.3);
	}
	function pointRadius(p: Point, base = baseRadius()): number {
		const promoted = p.promotion_status === 'promoted';

		if (p.kind === 'handle-engaged') return base * (promoted ? 2.05 : 1.72);
		if (p.kind === 'goal') return base * 2.1;
		if (p.kind === 'summary' || p.kind === 'blog') return base * 1.55;
		return promoted ? base * 1.4 : base;
	}

	function polygon(
		ctx: CanvasRenderingContext2D,
		x: number,
		y: number,
		r: number,
		sides: number,
		rotation = 0
	) {
		ctx.beginPath();
		for (let i = 0; i < sides; i++) {
			const a = rotation + (Math.PI * 2 * i) / sides;
			const px = x + Math.cos(a) * r;
			const py = y + Math.sin(a) * r;
			if (i === 0) ctx.moveTo(px, py);
			else ctx.lineTo(px, py);
		}
		ctx.closePath();
	}

	function drawGlyph(ctx: CanvasRenderingContext2D, p: Point, x: number, y: number, overview?: boolean) {
		const c = swatch(p.kind);
		const promoted = p.promotion_status === 'promoted';
		const r = pointRadius(p, overview == null ? baseRadius() : 4.6);
		const hot = promoted || p.kind === 'goal';
		ctx.globalAlpha = hot ? 0.95 : 0.58;
		ctx.fillStyle = hot ? c.core : c.mid;
		ctx.strokeStyle = hot ? c.core : c.mid;
		ctx.lineWidth = Math.max(0.75, Math.min(1.4, r * 0.24));
		if ((overview ?? zoomLevel < 1.35) && p.kind !== 'handle-engaged' && p.kind !== 'goal') {
			ctx.fillRect(x - r, y - r, r * 2, r * 2);
			return;
		}
		switch (p.kind) {
			case 'observation':
				polygon(ctx, x, y, r * 1.15, 4, Math.PI / 4);
				ctx.fill();
				break;
			case 'interaction':
				ctx.beginPath();
				ctx.arc(x, y, r * 1.2, 0, Math.PI * 2);
				ctx.stroke();
				ctx.beginPath();
				ctx.arc(x, y, r * 0.42, 0, Math.PI * 2);
				ctx.fill();
				break;
			case 'summary':
				polygon(ctx, x, y, r * 1.18, 6, Math.PI / 6);
				ctx.fill();
				break;
			case 'episodic':
				polygon(ctx, x, y + r * 0.08, r * 1.25, 3, -Math.PI / 2);
				ctx.fill();
				break;
			case 'post':
				ctx.beginPath();
				ctx.moveTo(x - r * 1.35, y + r * 0.35);
				ctx.lineTo(x + r * 1.15, y - r * 0.55);
				ctx.lineTo(x + r * 0.45, y + r * 0.72);
				ctx.closePath();
				ctx.fill();
				break;
			case 'blog':
			case 'note':
				ctx.fillRect(x - r * 1.05, y - r * 0.75, r * 2.1, r * 1.5);
				if (p.kind === 'blog') ctx.strokeRect(x - r * 1.05, y - r * 0.75, r * 2.1, r * 1.5);
				break;
			case 'url':
				ctx.beginPath();
				ctx.moveTo(x - r * 1.25, y);
				ctx.lineTo(x + r * 1.25, y);
				ctx.moveTo(x, y - r * 1.25);
				ctx.lineTo(x, y + r * 1.25);
				ctx.stroke();
				break;
			case 'handle-engaged':
				ctx.beginPath();
				ctx.arc(x, y, r * 1.1, 0, Math.PI * 2);
				ctx.stroke();
				ctx.beginPath();
				ctx.arc(x, y, r * 0.62, 0, Math.PI * 2);
				ctx.fill();
				break;
			case 'goal':
				polygon(ctx, x, y, r * 1.2, 6, Math.PI / 6);
				ctx.fill();
				ctx.stroke();
				break;
			default:
				ctx.beginPath();
				ctx.arc(x, y, r, 0, Math.PI * 2);
				ctx.fill();
		}
	}

	function drawReticle(ctx: CanvasRenderingContext2D, p: Point) {
		if (typeof p.x !== 'number' || typeof p.y !== 'number') return;
		const [x, y] = dataToScreen(p.x, p.y);
		const r = Math.max(12, pointRadius(p) + 8);
		ctx.beginPath();
		for (const [sx, sy] of [
			[-1, -1],
			[1, -1],
			[-1, 1],
			[1, 1]
		]) {
			ctx.moveTo(x + sx * r, y + sy * (r + 7));
			ctx.lineTo(x + sx * r, y + sy * r);
			ctx.lineTo(x + sx * (r + 7), y + sy * r);
		}
		ctx.strokeStyle = '#000';
		ctx.lineWidth = 4;
		ctx.stroke();
		ctx.strokeStyle = '#ffba89';
		ctx.lineWidth = 1.6;
		ctx.stroke();
	}

	const visible: Hit[] = [];
	function drawConnections(ctx: CanvasRenderingContext2D) {
		if (zoomLevel < 2.4) return;
		const previous = new Map<number, { hit: Hit; count: number }>();
		const paths = new Map<string, Path2D>();
		ctx.lineWidth = 0.5;
		ctx.globalAlpha = Math.min(0.16, (zoomLevel - 2.4) / 12);
		for (const hit of visible) {
			const id = hit.point?.cluster_fine;
			if (id == null || id < 0) continue;
			const last = previous.get(id);
			if (last && last.count >= 22) continue;
			if (last) {
				const color = swatch(last.hit.point?.kind).mid;
				if (!paths.has(color)) paths.set(color, new Path2D());
				const path = paths.get(color)!;
				path.moveTo(last.hit.x, last.hit.y);
				path.lineTo(hit.x, hit.y);
			}
			previous.set(id, { hit, count: (last?.count ?? 0) + 1 });
		}
		for (const [color, path] of paths) {
			ctx.strokeStyle = color;
			ctx.stroke(path);
		}
		ctx.globalAlpha = 1;
	}

	function draw() {
		frame = 0;
		const ctx = canvas?.getContext('2d');
		if (!ctx || !bounds || !W || !H) return;
		ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
		ctx.clearRect(0, 0, W, H);
		zoomLevel = view.zoom;
		const overview = zoomLevel < 1.9;
		const groups = overview ? regions : topics;
		drawHalos(ctx, groups, overview ? 0.065 : 0.045, overview ? 4.4 : 3.2);

		const k = scale * zoomLevel;
		const [ox, oy] = mapOrigin(W, H, bounds, view, k);
		const accelerated = renderer?.draw(points, W, H, ox, oy, k, dpr * baseRadius(), zoomLevel < 1.35);
		visible.length = 0;
		if (!accelerated || zoomLevel >= 2.4)
			for (const point of points) {
				const x = ox + point.x! * k;
				const y = oy - point.y! * k;
				if (x < -10 || y < -10 || x > W + 10 || y > H + 10) continue;
				visible.push({ x, y, point });
			}
		drawConnections(ctx);
		if (!accelerated) for (const hit of visible) drawGlyph(ctx, hit.point!, hit.x, hit.y);
		ctx.globalAlpha = 1;
		hits.length = 0;
		const labels = labelsWithin(W, H);
		if (selected && placed(selected)) {
			const [x, y] = dataToScreen(selected.x, selected.y);
			labels(x, y - 22, 52);
		}
		const narrow = W < 600;
		ctx.textBaseline = 'middle';
		ctx.textAlign = 'center';
		ctx.font = (narrow ? 11 : overview ? 13 : 12) + 'px ui-monospace, monospace';
		ctx.fillStyle = '#efece5';
		function caption(hit: Hit, raw: string) {
			const max = narrow && hit.point ? 24 : 36;
			const text = raw.length > max ? raw.slice(0, max - 1) + '…' : raw;
			const box = labels(hit.x, hit.y, ctx!.measureText(text).width + 8);
			if (!box) return false;
			hit.box = box;
			label(ctx!, text, box.x + box.w / 2, box.y + 12);
			return true;
		}
		if (!full || zoomLevel < 6) {
			let budget = narrow ? (overview ? 5 : 7) : 18;
			for (const group of groups) {
				if (!placed(group)) continue;
				const x = ox + group.x * k,
					y = oy - group.y * k;
				if (x < 0 || x > W || y < 0 || y > H) continue;
				if (narrow && overview && hits.some(h => Math.hypot(x - h.x, y - h.y) < 56)) continue;
				const hit = { x, y, group, coarse: overview };
				if (group.label && caption(hit, group.label)) {
					hits.push(hit);
					if (!--budget) break;
				}
			}
		} else {
			let budget = narrow ? 4 : 14;
			for (const hit of visible) {
				if (hit.point === selected || !hit.point?.label) continue;
				if (caption(hit, hit.point.label)) {
					hits.push(hit);
					if (!--budget) break;
				}
			}
		}
		if (selected) drawReticle(ctx, selected);
	}

	function zoom(factor: number) {
		view.zoom = Math.min(maxZoom, Math.max(minZoom, view.zoom * factor));
		scheduleFrame();
	}
	function position(p: Cluster | Point, level: number) {
		view.zoom = level;
		if (placed(p)) focusDataAtScreen(p.x, p.y, W / 2, H / 2);
		scheduleFrame();
	}
	function resetPanel() {
		query = '';
		limit = 20;
		expanded = true;
		hover = null;
		panel.scrollTop = 0;
		void tick().then(() => panel?.querySelector('h2')?.focus({ preventScroll: true }));
	}
	function home() {
		selected = null;
		region = topic = undefined;
		view = { zoom: 1, panX: 0, panY: 0 };
		collapse();
	}
	function chooseRegion(group: Cluster) {
		selected = null;
		topic = undefined;
		region = group;
		position(group, 3);
		resetPanel();
	}
	function chooseTopic(group: Cluster) {
		selected = null;
		topic = group;
		region = regions.find((c) => c.id === group.parent_coarse);
		position(group, 12);
		resetPanel();
	}
	function choosePoint(p: Point) {
		selected = p;
		topic = topics.find((c) => c.id === p.cluster_fine);
		region = regions.find((c) => c.id === p.cluster_coarse);
		position(p, view.zoom);
		resetPanel();
	}
	function back() {
		if (selected && topic) chooseTopic(topic);
		else if ((selected || topic) && region) chooseRegion(region);
		else {
			home();
			resetPanel();
		}
	}
	function nearest(x: number, y: number, radius: number) {
		let best: Point | null = null;
		let d = radius * radius;
		const [u, v] = screenToData(x, y);
		d /= (scale * view.zoom) ** 2;
		for (const point of points) {
			const distance = (u - point.x!) ** 2 + (v - point.y!) ** 2;
			if (distance < d) {
				best = point;
				d = distance;
			}
		}
		return best;
	}
	function chooseAt(x: number, y: number) {
		const hit = hits.find(({ box: b }) => b && x >= b.x && x <= b.x + b.w && y >= b.y && y <= b.y + 24);
		if (hit?.group) return hit.coarse ? chooseRegion(hit.group) : chooseTopic(hit.group);
		const point = full && (hit?.point ?? nearest(x, y, W < 700 ? 20 : 10));
		if (point) choosePoint(point);
		else collapse();
	}
	function collapse() {
		expanded = false;
		selected = null;
		browse?.focus({ preventScroll: true });
		scheduleFrame();
	}

	function onWheel(e: WheelEvent) {
		hover = null;
		e.preventDefault();
		const rect = canvas.getBoundingClientRect();
		const mx = e.clientX - rect.left;
		const my = e.clientY - rect.top;
		const before = screenToData(mx, my);
		const dy = e.deltaMode === 1 ? e.deltaY * 40 : e.deltaY;
		view.zoom = Math.max(minZoom, Math.min(maxZoom, view.zoom * Math.pow(0.995, dy)));
		const after = screenToData(mx, my);
		view.panX += after[0] - before[0];
		view.panY += after[1] - before[1];
		scheduleFrame();
	}

	function pointerMidpoint(): { x: number; y: number } | null {
		const pointers = [...activePointers.values()];
		if (pointers.length < 2) return null;
		return {
			x: (pointers[0].x + pointers[1].x) / 2,
			y: (pointers[0].y + pointers[1].y) / 2
		};
	}

	function pointerDistance(): number {
		const pointers = [...activePointers.values()];
		if (pointers.length < 2) return 0;
		return Math.hypot(pointers[0].x - pointers[1].x, pointers[0].y - pointers[1].y);
	}

	function startPinch() {
		const mid = pointerMidpoint();
		if (!mid) return;
		const [focalX, focalY] = screenToData(mid.x, mid.y);
		pinchStart = {
			distance: Math.max(1, pointerDistance()),
			zoom: view.zoom,
			focalX,
			focalY
		};
		dragging = false;
	}

	function focusDataAtScreen(dataX: number, dataY: number, screenX: number, screenY: number) {
		if (!bounds) return;
		view.panX = (screenX - W / 2) / (scale * view.zoom) + bounds.cx - dataX;
		view.panY = -(screenY - H / 2) / (scale * view.zoom) + bounds.cy - dataY;
	}

	function onPointerDown(e: PointerEvent) {
		e.preventDefault();
		hover = null;
		canvas.setPointerCapture(e.pointerId);
		const rect = canvas.getBoundingClientRect();
		activePointers.set(e.pointerId, { x: e.clientX - rect.left, y: e.clientY - rect.top });
		moved = false;
		if (activePointers.size >= 2) {
			startPinch();
			return;
		}
		dragging = true;
		dragStart = { x: e.clientX, y: e.clientY, panX: view.panX, panY: view.panY };
	}

	function onPointerMove(e: PointerEvent) {
		const rect = canvas.getBoundingClientRect();
		if (activePointers.has(e.pointerId)) {
			activePointers.set(e.pointerId, { x: e.clientX - rect.left, y: e.clientY - rect.top });
		}
		if (activePointers.size >= 2 && pinchStart) {
			const mid = pointerMidpoint();
			const distance = pointerDistance();
			if (!mid || distance <= 0) return;
			view.zoom = Math.max(
				minZoom,
				Math.min(maxZoom, pinchStart.zoom * (distance / pinchStart.distance))
			);
			focusDataAtScreen(pinchStart.focalX, pinchStart.focalY, mid.x, mid.y);
			moved = true;
			scheduleFrame();
			return;
		}
		if (dragging) {
			const dx = e.clientX - dragStart.x;
			const dy = e.clientY - dragStart.y;
			moved = moved || Math.hypot(dx, dy) > 4;
			view.panX = dragStart.panX + dx / (scale * view.zoom);
			view.panY = dragStart.panY - dy / (scale * view.zoom);
			scheduleFrame();
			return;
		}
		if (e.pointerType === 'mouse' && full && !expanded)
			hover = nearest(e.clientX - rect.left, e.clientY - rect.top, 8);
	}

	function onPointerUp(e: PointerEvent) {
		if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
		activePointers.delete(e.pointerId);
		if (activePointers.size >= 2) {
			startPinch();
			return;
		}
		pinchStart = null;
		dragging = activePointers.size === 1;
		const rect = canvas.getBoundingClientRect();
		if (!moved && !dragging && e.type === 'pointerup')
			chooseAt(e.clientX - rect.left, e.clientY - rect.top);
		if (dragging) {
			moved = true;
			const remaining = [...activePointers.values()][0];
			dragStart = {
				x: remaining.x + rect.left,
				y: remaining.y + rect.top,
				panX: view.panX,
				panY: view.panY
			};
		}
		scheduleFrame();
	}

	function resize() {
		const rect = canvas.getBoundingClientRect();
		W = rect.width;
		H = rect.height;
		dpr = Math.min(window.devicePixelRatio || 1, 2);
		canvas.width = W * dpr;
		canvas.height = H * dpr;
		field.width = canvas.width;
		field.height = canvas.height;
		updateScale();
		scheduleFrame();
	}

	function handleKey(e: KeyboardEvent) {
		if (
			e.key !== 'Escape' &&
			(e.target instanceof HTMLInputElement || e.ctrlKey || e.metaKey || e.altKey)
		)
			return;
		if (e.key === '/') {
			e.preventDefault();
			home();
			resetPanel();
			void tick().then(() => panel.querySelector('input')?.focus());
		}
		if (e.key === '0') home();
		if (e.key === '+' || e.key === '=') zoom(2);
		if (e.key === '-') zoom(0.5);
		if (e.key === 'Escape' && expanded) {
			e.preventDefault();
			collapse();
		}
	}

	onMount(() => {
		field.addEventListener('webglcontextlost', loseField);
		field.addEventListener('webglcontextrestored', restoreField);
		restoreField();
		bounds = computeBounds();
		resize();
		const startTopic = topics.find((c) => c.id === initialCluster);
		const startRegion = regions.find((c) => c.id === initialRegion);
		if (startTopic) chooseTopic(startTopic);
		else if (startRegion) chooseRegion(startRegion);
		ro = new ResizeObserver(resize);
		ro.observe(canvas);
		window.addEventListener('keydown', handleKey);
	});
	$effect(() => {
		const loaded = full;
		untrack(() => {
			if (!canvas) return;
			bounds = computeBounds();
			updateScale();
			const active = topic ?? region;
			if (loaded && active && placed(active) && !selected)
				focusDataAtScreen(active.x, active.y, W / 2, H / 2);
			scheduleFrame();
		});
	});
	onDestroy(() => {
		ro?.disconnect();
		field?.removeEventListener('webglcontextlost', loseField);
		field?.removeEventListener('webglcontextrestored', restoreField);
		renderer?.destroy();
		cancelAnimationFrame(frame);
		window.removeEventListener('keydown', handleKey);
	});
</script>

<div class="atlas-shell" class:expanded>
	<header>
		<button aria-label="reset atlas" onclick={home}>memory atlas</button>
		<button
			bind:this={browse}
			aria-expanded={expanded}
			onclick={() => (expanded ? collapse() : resetPanel())}>{expanded ? 'hide' : 'browse'}</button
		>
		<button aria-label="zoom out" onclick={() => zoom(0.5)}>−</button>
		<button aria-label="zoom in" onclick={() => zoom(2)}>+</button>
		<button class="close" onclick={onClose}>close</button>
	</header>
	<div class="plot">
		<canvas
			aria-label="memory map. use the list to browse regions, topics and records."
			bind:this={canvas}
			onwheel={onWheel}
			onpointerdown={onPointerDown}
			onpointermove={onPointerMove}
			onpointerup={onPointerUp}
			onpointercancel={onPointerUp}
			onpointerleave={() => (hover = null)}
		></canvas>
		<canvas aria-hidden="true" class="field" bind:this={field}></canvas>
		{#if hover && placed(hover) && !expanded}
			{@const pos = dataToScreen(hover.x, hover.y)}
			<div class="hover" style:left={pos[0] + 'px'} style:top={pos[1] + 'px'}></div>
			<div class="hint">
				<span style:color={swatch(hover.kind).core}>{pointKind(hover.kind)}</span> · {hover.label}
			</div>
		{/if}
	</div>
	{#if !expanded}
		<footer>
			{#if loading}<span role="status">loading {(atlas.point_count ?? 0).toLocaleString()} records…</span
				>
			{:else if failed}<button onclick={loadRecords}>records unavailable · retry</button>
			{:else}
				<div class="legend" aria-label="record types">
					{#each kinds as [kind, swatch]}
						<span class="legend-item"
							><i class={'dot glyph-' + kind} style:--dot={swatch.core}></i>{pointKind(kind)}</span
						>
					{/each}
				</div>
				<span
					>{atlas.points.length.toLocaleString()} records · {regions.length} regions · {topics.length} topics</span
				>
			{/if}
		</footer>
	{/if}
	<section hidden={!expanded} bind:this={panel} class="panel" aria-label="atlas details">
		<div class="panel-head">
			{#if region || topic || selected}
				<button class="back" onclick={back}
					>‹ {selected && topic
						? 'topic'
						: (topic || selected) && region
							? 'region'
							: 'all regions'}</button
				>
			{:else}
				<span>{regions.length} regions · {topics.length} topics</span>
			{/if}
			{#if !full}
				<button disabled={loading} onclick={loadRecords}>{loading ? 'loading…' : 'retry'}</button>
			{:else if (selected && topic) || (topic && region)}
				<button
					onclick={() => {
						home();
						resetPanel();
					}}>all regions</button
				>
			{/if}
		</div>
		{#if expanded}
			{#if failed}<p role="alert">records unavailable. the topic map is still available.</p>{/if}
			{#if selected}
				{@const p = selected}
				{@const links = pointLinks(p)}
				{@const neighbors =
					(p.neighbor_ids as string[] | undefined)?.filter((id) => atlasById.has(id)).slice(0, 5) ?? []}
				<div class="readout">
					<h2 tabindex="-1" style:color={atlasPalette[p.kind ?? 'other']?.core}>{pointKind(p.kind)}</h2>
					<p class="title">{p.label || p.id || 'untitled record'}</p>
					<div class="sources">
						{#each links as link}
							<a href={link.href} target="_blank" rel="noreferrer"
								>{link.label} ↗{#if link.note}
									<small>{link.note}</small>{/if}</a
							>
						{:else}
							<p>private memory · no public link</p>
						{/each}
					</div>
					{#key p.id}<details>
							<summary>record details</summary>
							<p>recorded {dated(p.created_at)}</p>
							{#if p.updated_at && p.updated_at !== p.created_at}<p>
									updated {dated(p.updated_at)}
								</p>{/if}
							{#if p.memory_status}<p>status · {p.memory_status}</p>{/if}
							{#if p.supersedes}<p>replaces {p.supersedes} · earlier revision retained</p>{/if}
							{#if p.promotion_status}<p>{relationship(p.promotion_status)}</p>{/if}
							<p>{pointFingerprint(p)}</p>
							{#if p.tags?.length}<p>{p.tags.join(' · ')}</p>{/if}
						</details>{/key}
					{#each questions.filter((q) => q.atlas_cluster_fine === p.cluster_fine) as q}
						<a href={'/research?question=' + encodeURIComponent(q.id)} onclick={onClose}
							>related question · {q.title}</a
						>
					{/each}
					{#if neighbors.length}
						<h3>nearby</h3>
						{#each neighbors as id}
							{@const neighbor = atlasById.get(id)!}
							<button class="item" onclick={() => choosePoint(neighbor)}>
								<span>{neighbor.label || pointKind(neighbor.kind)}</span>
							</button>
						{/each}
					{/if}
				</div>
			{:else}
				<h2 tabindex="-1">{topic?.label || region?.label || 'all regions'}</h2>
				{#if !topic && !region}
					<p>
						{(atlas.point_count ?? atlas.points.length).toLocaleString()} records · mapped {new Date(
							atlas.generated_at
						).toLocaleDateString()}
					</p>
				{:else if topic}
					<p>{topic.count} records · {region?.label ?? 'no parent region'}</p>
				{:else}
					<p>{region?.count} records · {children.length} topics</p>
				{/if}
				<input
					type="search"
					placeholder={topic ? 'find a record' : 'find topics or records'}
					aria-label={topic ? 'find a record' : 'find topics or records'}
					bind:value={query}
					oninput={() => (limit = 20)}
				/>
				{#if !topic}
					{#each groupsInScope as group}
						<button
							class="item"
							onclick={() => (regions.includes(group) ? chooseRegion(group) : chooseTopic(group))}
						>
							<i style:background={swatch(dominantKind(group.kind_counts ?? region?.kind_counts)).core}
							></i>
							<span
								>{group.label || 'unnamed group'}{#if term && !region}<small>
										· {regions.includes(group) ? 'region' : 'topic'}</small
									>{/if}</span
							><small>{group.count?.toLocaleString()}</small>
						</button>
					{/each}
				{/if}
				{#if full}
					<h3>records</h3>
					{#each matches.slice(0, limit) as record}
						<button class="item" onclick={() => choosePoint(record)}>
							<i style:background={atlasPalette[record.kind ?? 'other']?.core}></i>
							<span>{record.label || record.id}</span>
						</button>
					{:else}<p>no matching records</p>{/each}
					{#if matches.length > limit}<button onclick={() => (limit += 20)}>more records</button>{/if}
				{:else if topic && nearby.length}
					<h3>nearby topics</h3>
					{#each nearby as group}
						<button class="item" onclick={() => chooseTopic(group)}>
							<span>{group.label || 'unnamed topic'}</span><small>{group.count?.toLocaleString()}</small>
						</button>
					{/each}
				{/if}
			{/if}
		{/if}
	</section>
</div>

<style>
	.atlas-shell {
		position: absolute;
		inset: 0;
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		grid-template-rows: auto minmax(0, 1fr) auto;
		background: #000;
		color: var(--text);
		font: 1rem/1.45 var(--font-content);
		padding: env(safe-area-inset-top) env(safe-area-inset-right) env(safe-area-inset-bottom)
			env(safe-area-inset-left);
	}
	header,
	.panel-head {
		display: flex;
		align-items: center;
		gap: 4px;
	}
	header {
		grid-column: 1/-1;
		padding: 5px 14px;
		font:
			0.875rem ui-monospace,
			monospace;
	}
	header button:first-child {
		margin-right: auto;
		color: var(--text);
	}
	header button[aria-label^='zoom'] {
		font-size: 1.35rem;
	}
	button,
	a,
	summary {
		min-width: 44px;
		min-height: 44px;
		color: var(--scan-hot);
		font: inherit;
	}
	a,
	summary {
		display: block;
		padding: 11px 0;
		text-decoration: underline;
		text-underline-offset: 4px;
	}
	summary {
		display: list-item;
	}
	.plot {
		position: relative;
		min-height: 0;
		min-width: 0;
	}
	canvas {
		display: block;
		width: 100%;
		height: 100%;
		touch-action: none;
		cursor: grab;
	}
	canvas.field {
		position: absolute;
		inset: 0;
		pointer-events: none;
		z-index: -1;
	}
	.plot {
		isolation: isolate;
	}
	canvas:active {
		cursor: grabbing;
	}
	.panel {
		min-width: 0;
		min-height: 0;
		overflow: auto;
		overflow-wrap: anywhere;
		overscroll-behavior: contain;
		background: #0b0d11;
		padding: 0 20px 24px;
		scroll-padding-block: 58px 12px;
	}
	.panel-head {
		position: sticky;
		top: 0;
		background: #0b0d11;
		z-index: 1;
		justify-content: space-between;
		min-height: 48px;
		flex-wrap: wrap;
		color: var(--text-dim);
		font-size: 0.9rem;
	}
	h2,
	h3,
	p {
		margin: 0 0 0.65rem;
	}
	h2 {
		font-size: 1.18rem;
		font-weight: 550;
	}
	h3 {
		margin-top: 1rem;
		font-size: 1rem;
	}
	p,
	small {
		font-size: 0.9rem;
		color: var(--text-dim);
	}
	.sources {
		display: flex;
		flex-wrap: wrap;
		gap: 0 18px;
	}
	.sources a {
		font-size: 0.95rem;
		min-width: 0;
	}
	.title {
		white-space: pre-wrap;
		color: var(--text);
		font-size: 1rem;
		line-height: 1.55;
	}
	.item {
		width: 100%;
		display: flex;
		gap: 10px;
		align-items: center;
		text-align: left;
		padding: 10px 0;
		color: var(--text);
		border-top: 1px solid #26282c;
	}
	.item:hover {
		color: var(--scan-hot);
	}
	.item span {
		flex: 1;
		min-width: 0;
		display: -webkit-box;
		-webkit-box-orient: vertical;
		-webkit-line-clamp: 2;
		line-clamp: 2;
		overflow: hidden;
	}
	.item i {
		flex: none;
		width: 7px;
		height: 7px;
		border-radius: 50%;
	}
	.item small {
		font-variant-numeric: tabular-nums;
	}
	input {
		width: 100%;
		min-width: 0;
		min-height: 44px;
		color: inherit;
		padding: 8px;
		background: transparent;
		border: 1px solid #555;
		margin-bottom: 10px;
		font: inherit;
	}
	.atlas-shell.expanded {
		grid-template-columns: minmax(0, 1fr) clamp(320px, 31vw, 460px);
		grid-template-rows: auto minmax(0, 1fr);
	}
	footer {
		display: grid;
		gap: 10px;
		text-align: center;
		color: var(--text-dim);
		font:
			12px/1.4 ui-monospace,
			monospace;
		padding: 10px 10px 16px;
	}
	.legend {
		display: flex;
		flex-wrap: wrap;
		justify-content: center;
		gap: 6px 15px;
		color: var(--text);
	}
	.hover {
		position: absolute;
		pointer-events: none;
		width: 20px;
		height: 20px;
		transform: translate(-50%, -50%);
		border: 1px solid var(--scan-hot);
		border-radius: 50%;
	}
	h2:focus {
		outline-offset: 3px;
	}
	.hint {
		position: absolute;
		bottom: 4px;
		left: 50%;
		transform: translateX(-50%);
		width: min(500px, 94%);
		pointer-events: none;
		background: #06070aee;
		padding: 8px 12px;
		display: -webkit-box;
		-webkit-line-clamp: 2;
		line-clamp: 2;
		-webkit-box-orient: vertical;
		overflow: hidden;
		overflow-wrap: anywhere;
		font-size: 14px;
	}
	.legend-item {
		display: flex;
		align-items: center;
		gap: 6px;
		white-space: nowrap;
	}

	.dot {
		position: relative;
		width: 7px;
		height: 7px;
		border-radius: 50%;
		background: var(--dot);
		box-shadow: 0 0 10px var(--dot);
	}

	.glyph-observation {
		border-radius: 1px;
		transform: rotate(45deg);
	}

	.glyph-interaction,
	.glyph-handle-engaged {
		background: transparent;
		border: 1px solid var(--dot);
	}

	.glyph-summary,
	.glyph-goal {
		clip-path: polygon(25% 0, 75% 0, 100% 50%, 75% 100%, 25% 100%, 0 50%);
	}

	.glyph-episodic {
		clip-path: polygon(50% 0, 100% 100%, 0 100%);
	}

	.glyph-post {
		clip-path: polygon(0 70%, 100% 20%, 66% 100%);
	}

	.glyph-note,
	.glyph-blog {
		border-radius: 0;
	}

	.glyph-url {
		width: 9px;
		height: 1px;
		border-radius: 0;
	}

	@media (max-width: 480px) {
		header {
			padding: 2px 6px;
			gap: 0;
			font-size: 0.8rem;
		}
		footer {
			font-size: 11px;
		}
		.legend {
			gap: 5px 12px;
		}
	}
	@media (max-width: 760px) and (orientation: portrait) {
		.atlas-shell.expanded {
			grid-template-columns: minmax(0, 1fr);
			grid-template-rows: auto minmax(0, 1fr) 43%;
		}
		.panel {
			border-radius: 18px 18px 0 0;
			padding-inline: 16px;
		}
	}
	@media (max-width: 760px) and (orientation: landscape) {
		.atlas-shell.expanded {
			grid-template-columns: minmax(0, 1fr) 46%;
		}
		.panel {
			padding-inline: 12px;
		}
	}
</style>
