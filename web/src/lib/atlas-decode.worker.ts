import type { Atlas } from './types';

self.onmessage = ({ data }: MessageEvent<ArrayBuffer>) => {
	const { points, ...header }: Atlas = JSON.parse(new TextDecoder().decode(data));
	// A single structured clone of the full array also stalls the receiving thread.
	for (let i = 0; i < points.length; i += 256) {
		self.postMessage({ points: points.slice(i, i + 256) });
	}
	self.postMessage({ header });
};
