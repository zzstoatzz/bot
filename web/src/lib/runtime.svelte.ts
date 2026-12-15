import { getHealth } from './api';
import type { HealthInfo } from './types';

export const runtime = $state<{ health: HealthInfo | null; checked: string; failed: boolean }>({
	health: null,
	checked: '',
	failed: false
});
export async function pollHealth() {
	try {
		const next = await getHealth();
		if (
			typeof next.status !== 'string' ||
			typeof next.paused !== 'boolean' ||
			typeof next.polling_active !== 'boolean'
		)
			throw new Error('Invalid health response');
		runtime.health = next;
		runtime.checked = new Date().toISOString();
		runtime.failed = false;
	} catch {
		runtime.health = null;
		runtime.failed = true;
	}
}
