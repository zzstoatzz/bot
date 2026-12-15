import { PHI_DID } from './api';
import type { ActivityItem } from './types';

export function latestPost(items: ActivityItem[]) {
	const prefix = `at://${PHI_DID}/app.bsky.feed.post/`;
	return items
		.filter(item => item.type === 'post' && item.uri.startsWith(prefix) &&
			item.text.trim() && Number.isFinite(Date.parse(item.time)))
		.sort((a, b) => Date.parse(b.time) - Date.parse(a.time))
		.at(0);
}
