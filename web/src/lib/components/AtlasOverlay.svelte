<script lang="ts">
	import { onDestroy, onMount, untrack, tick } from 'svelte';
	import type { Atlas, DocketCandidate } from '$lib/types';
	import { largest, labelsWithin, tint } from '$lib/atlas-map';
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
						note: 'stored evidence'
					});
				} else if (/^https?:\/\//.test(uri)) {
					links.push({ href: uri, label: 'source page', note: 'stored evidence' });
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
				note: p.kind === 'handle-engaged' ? 'this person' : 'source profile'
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
		return links.filter(
			(link, index, arr) => arr.findIndex((other) => other.href === link.href) === index
		);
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
		return [
			W / 2 + (x - bounds.cx + view.panX) * scale * view.zoom,
			H / 2 - (y - bounds.cy + view.panY) * scale * view.zoom
		];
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
	const matches = $derived(
		records.filter((p) => !query || p.label?.toLowerCase().includes(query.toLowerCase()))
	);
	const grid = $derived.by(() => {
		const buckets = new Map<string, Point[]>();
		for (const p of atlas.points) {
			if (!placed(p)) continue;
			const key = Math.floor(p.x * 2) + ':' + Math.floor(p.y * 2);
			if (!buckets.has(key)) buckets.set(key, []);
			buckets.get(key)!.push(p);
		}
		return buckets;
	});

	type Hit = {
		x: number;
		y: number;
		group?: Cluster;
		point?: Point;
		coarse?: boolean;
		box?: { x: number; y: number; w: number };
	};
	const hits: Hit[] = [];
	function draw() {
		frame = 0;
		const ctx = canvas?.getContext('2d');
		if (!ctx || !bounds || !W || !H) return;
		ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
		ctx.clearRect(0, 0, W, H);
		hits.length = 0;
		const z = view.zoom;
		const detail = full && (z >= 6 || !topics.length);
		const overview = z < 2 && regions.length > 0;
		const labels = labelsWithin(W, H);
		const onMap = (x: number, y: number) => x >= 0 && x <= W && y >= 0 && y <= H;
		function circle(x: number, y: number, r: number, color: string) {
			ctx!.fillStyle = color;
			ctx!.beginPath();
			ctx!.arc(x, y, r, 0, Math.PI * 2);
			ctx!.fill();
		}
		if (!detail) {
			for (const c of topics) {
				if (!placed(c)) continue;
				const [x, y] = dataToScreen(c.x, c.y);
				if (!onMap(x, y)) continue;
				const color = tint(c.parent_coarse);
				const r = Math.min(10, 1 + Math.sqrt(c.count ?? 1) * (overview ? 0.24 : 0.68));
				circle(x, y, r * 2, color + '11');
				circle(x, y, r, color + (overview ? '8c' : 'cc'));
			}
		} else {
			const [left, top] = screenToData(0, 0);
			const [right, bottom] = screenToData(W, H);
			for (let col = Math.floor(left * 2); col <= Math.floor(right * 2); col++) {
				for (let row = Math.floor(bottom * 2); row <= Math.floor(top * 2); row++) {
					const bucket = grid.get(col + ':' + row);
					if (!bucket) continue;
					for (const point of bucket) {
						const [x, y] = dataToScreen(point.x!, point.y!);
						if (!onMap(x, y)) continue;
						circle(
							x,
							y,
							Math.min(5, 1.6 + z * 0.07),
							(atlasPalette[point.kind ?? 'other'] ?? atlasPalette.other).core
						);
						hits.push({ x, y, point });
					}
				}
			}
		}
		ctx.font = '500 13px system-ui, sans-serif';
		ctx.textBaseline = 'middle';
		function caption(hit: Hit, text: string, color: string) {
			const label = text.length > 32 ? text.slice(0, 30) + '…' : text;
			const box = labels(hit.x, hit.y, ctx!.measureText(label).width + 16);
			if (!box) return;
			hit.box = box;
			ctx!.fillStyle = '#080b10ed';
			ctx!.beginPath();
			ctx!.roundRect(box.x, box.y, box.w, 24, 6);
			ctx!.fill();
			ctx!.fillStyle = color;
			ctx!.fillText(label, box.x + 8, box.y + 12);
		}
		if (!detail) {
			for (const group of overview ? regions : topics) {
				if (!placed(group)) continue;
				const [x, y] = dataToScreen(group.x, group.y);
				if (!onMap(x, y)) continue;
				const color = tint(overview ? group.id : group.parent_coarse);
				if (overview) {
					const r = Math.min(85, 12 + Math.sqrt(group.count ?? 1) * 0.9);
					const light = ctx.createRadialGradient(x, y, 0, x, y, r);
					light.addColorStop(0, color + '50');
					light.addColorStop(1, color + '00');
					ctx.fillStyle = light;
					ctx.fillRect(x - r, y - r, r * 2, r * 2);
					circle(x, y, 5, color);
				}
				const hit = { x, y, group, coarse: overview };
				hits.push(hit);
				if (group.label) caption(hit, group.label, color);
			}
		} else if (z > 18) {
			for (const h of hits.slice(0, 40)) if (h.point?.label) caption(h, h.point.label, '#e5e8ec');
		}
		const active = selected ?? topic ?? region;
		if (active && placed(active)) {
			const [x, y] = dataToScreen(active.x, active.y);
			ctx.beginPath();
			ctx.arc(x, y, 10, 0, Math.PI * 2);
			ctx.strokeStyle = '#fff';
			ctx.lineWidth = 1.5;
			ctx.stroke();
		}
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
		panel.scrollTop = 0;
		void tick().then(() => panel?.querySelector('h2')?.focus({ preventScroll: true }));
	}
	function home() {
		selected = null;
		region = topic = undefined;
		view = { zoom: 1, panX: 0, panY: 0 };
		resetPanel();
		scheduleFrame();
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
		position(p, Math.max(14, view.zoom));
		resetPanel();
	}
	function back() {
		if (selected && topic) chooseTopic(topic);
		else if ((selected || topic) && region) chooseRegion(region);
		else home();
	}
	function chooseAt(x: number, y: number) {
		let best: Hit | undefined;
		let d = W < 700 ? 24 : 14;
		for (const hit of hits) {
			const b = hit.box;
			if (b && x >= b.x && x <= b.x + b.w && y >= b.y && y <= b.y + 24) {
				best = hit;
				break;
			}
			const distance = Math.hypot(x - hit.x, y - hit.y);
			if (distance < d) {
				best = hit;
				d = distance;
			}
		}
		if (best?.point) choosePoint(best.point);
		else if (best?.group) best.coarse ? chooseRegion(best.group) : chooseTopic(best.group);
	}
	function onWheel(e: WheelEvent) {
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
		updateScale();
		scheduleFrame();
	}

	function handleKey(e: KeyboardEvent) {
		if (e.target instanceof HTMLInputElement || e.ctrlKey || e.metaKey || e.altKey) return;
		if (e.key === '0') home();
		if (e.key === '+' || e.key === '=') zoom(2);
		if (e.key === '-') zoom(0.5);
		if (e.key === 'Escape' && (selected || region || topic)) {
			e.preventDefault();
			back();
		}
	}

	onMount(() => {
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
			if (loaded && active && placed(active)) focusDataAtScreen(active.x, active.y, W / 2, H / 2);
			scheduleFrame();
		});
	});
	onDestroy(() => {
		ro?.disconnect();
		cancelAnimationFrame(frame);
		window.removeEventListener('keydown', handleKey);
	});
</script>

<div class="atlas-shell">
	<header>
		<button aria-label="reset atlas" onclick={home}>memory atlas</button>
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
		></canvas>
	</div>
	<section bind:this={panel} class="panel" aria-label="atlas details">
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
			{#if selected}<button onclick={home}>all regions</button>{:else if !full}
				<button disabled={loading} onclick={loadRecords}
					>{loading ? 'loading…' : failed ? 'retry' : 'load records'}</button
				>
			{:else}<span>{atlas.points.length.toLocaleString()} records</span>{/if}
		</div>
		{#if failed}<p role="alert">records unavailable. the topic map is still available.</p>{/if}
		{#if selected}
			{@const p = selected}
			{@const links = pointLinks(p)}
			{@const neighbors =
				(p.neighbor_ids as string[] | undefined)?.filter((id) => atlasById.has(id)).slice(0, 5) ?? []}
			<div class="readout">
				<h2 tabindex="-1" style:color={atlasPalette[p.kind ?? 'other']?.core}>{pointKind(p.kind)}</h2>
				<p class="title">{p.label || p.id || 'untitled record'}</p>
				{#each links as link}
					<a href={link.href} target="_blank" rel="noreferrer"
						>{link.label} ↗ <small>{link.note}</small></a
					>
				{:else}
					<p>private memory · no public link</p>
				{/each}
				{#key p.id}<details>
						<summary>record details</summary>
						<p>recorded {dated(p.created_at)}</p>
						{#if p.updated_at && p.updated_at !== p.created_at}<p>updated {dated(p.updated_at)}</p>{/if}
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
			{#if !topic}
				{#each region ? children : regions as group}
					<button class="item" onclick={() => (region ? chooseTopic(group) : chooseRegion(group))}>
						<i style:background={tint(region?.id ?? group.id)}></i>
						<span>{group.label || 'unnamed group'}</span><small>{group.count?.toLocaleString()}</small>
					</button>
				{/each}
			{/if}
			{#if full}
				<h3>records</h3>
				<input
					type="search"
					placeholder="find a record"
					aria-label="find a record"
					bind:value={query}
					oninput={() => (limit = 20)}
				/>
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
	</section>
</div>

<style>
	.atlas-shell {
		position: absolute;
		inset: 0;
		display: grid;
		grid-template-columns: minmax(0, 1fr) clamp(320px, 31vw, 460px);
		grid-template-rows: auto minmax(0, 1fr);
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
		border-bottom: 1px solid #22252a;
	}
	header button:first-child {
		margin-right: auto;
		color: var(--text);
	}
	header button:not(:first-child, :last-child) {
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
	@media (max-width: 760px) and (orientation: portrait) {
		.atlas-shell {
			grid-template-columns: minmax(0, 1fr);
			grid-template-rows: auto minmax(0, 1fr) 43%;
		}
		.panel {
			border-radius: 18px 18px 0 0;
			padding-inline: 16px;
		}
	}
	@media (max-width: 760px) and (orientation: landscape) {
		.atlas-shell {
			grid-template-columns: minmax(0, 1fr) 46%;
		}
		.panel {
			padding-inline: 12px;
		}
	}
</style>
