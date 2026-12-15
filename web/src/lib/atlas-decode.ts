import type { Atlas } from './types';

export async function decodeAtlas(response: Response, signal?: AbortSignal): Promise<Atlas> {
	if (typeof Worker === 'undefined') return response.json();
	const buffer = await response.arrayBuffer();
	signal?.throwIfAborted();
	const worker = new Worker(new URL('./atlas-decode.worker.ts', import.meta.url), { type: 'module' });
	const points: Atlas['points'] = [];
	let abort: () => void = () => {};
	try {
		return await new Promise<Atlas>((resolve, reject) => {
			abort = () => reject(signal?.reason);
			signal?.addEventListener('abort', abort, { once: true });
			worker.onmessage = ({ data }) => {
				if (data.header) resolve({ ...data.header, points });
				else points.push(...data.points);
			};
			worker.onmessageerror = worker.onerror = () => reject(new Error('Could not decode atlas'));
			worker.postMessage(buffer, [buffer]);
		});
	} finally {
		signal?.removeEventListener('abort', abort);
		worker.terminate();
	}
}
