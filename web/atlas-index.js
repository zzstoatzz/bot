// The published JSON places the cluster tables before the records. Stop at that
// boundary and fail closed if a future publisher changes the shape or order.
export async function atlasIndex(stream) {
	const reader = stream.getReader();
	const decoder = new TextDecoder();
	let prefix = '';
	try {
		while (prefix.length < 512 * 1024) {
			const { value, done } = await reader.read();
			if (done) break;
			prefix += decoder.decode(value, { stream: true });
			const end = prefix.search(/,\s*"points"\s*:\s*\[/);
			if (end < 0) continue;
			const { generated_at, point_count, clusters_coarse, clusters_fine } = JSON.parse(
				prefix.slice(0, end) + '}'
			);
			const fields = ({ id, x, y, label, count, parent_coarse }) => ({
				id,
				x: +x.toFixed(4),
				y: +y.toFixed(4),
				label,
				count,
				parent_coarse
			});
			return {
				generated_at,
				point_count,
				clusters_coarse: clusters_coarse.map((c) => ({ ...fields(c), kind_counts: c.kind_counts })),
				clusters_fine: clusters_fine.map(fields)
			};
		}
		throw new Error('No atlas index');
	} finally {
		void reader.cancel().catch(() => {});
	}
}

// The preview normalizes each axis independently. Matching topic centers
// recover the original scale and orientation without reading the records.
export function projectSample(topics, centers, dots) {
	if (!centers || !dots?.length) return [];
	const common = topics.filter((t) => centers[t.id]);
	function axis(key, i) {
		const sorted = [...common].sort((a, b) => a[key] - b[key]);
		const lo = sorted[0],
			hi = sorted.at(-1);
		if (!lo || lo[key] === hi[key]) return;
		const start = centers[lo.id][i];
		const span = centers[hi.id][i] - start;
		if (span <= 0) return;
		return (v) => +(lo[key] + ((v - start) * (hi[key] - lo[key])) / span).toFixed(3);
	}
	const x = axis('x', 0),
		y = axis('y', 1);
	return x && y ? dots.map(([u, v, kind]) => [x(u), y(v), kind]) : [];
}

export async function publishedIndex(origin, cache, ctx) {
	const key = new Request(new URL('/memory-index?v=2', origin));
	const cached = await cache.match(key);
	if (cached) return cached;
	const preview = await fetch(new URL('/api/atlas/preview', origin));
	if (!preview.ok) return new Response(null, { status: preview.status });
	const { record_cid, generated_at, centers, dots } = await preview.json();
	if (!record_cid) return new Response(null, { status: 503 });
	const edition = new Request(key.url + '&edition=' + encodeURIComponent(record_cid));
	let summary = await cache.match(edition);
	if (!summary) {
		const res = await fetch(new URL('/api/atlas', origin));
		if (!res.ok || !res.body) return new Response(null, { status: 503 });
		const index = await atlasIndex(res.body);
		if (index.generated_at !== generated_at) return new Response(null, { status: 503 });
		summary = Response.json(
			{ ...index, record_cid, sample: projectSample(index.clusters_fine, centers, dots) },
			{ headers: { 'Cache-Control': 'public, max-age=86400' } }
		);
		ctx.waitUntil(cache.put(edition, summary.clone()));
	}
	const response = new Response(summary.body, {
		headers: {
			'Content-Type': 'application/json',
			'Cache-Control': 'public, max-age=300'
		}
	});
	ctx.waitUntil(cache.put(key, response.clone()));
	return response;
}
