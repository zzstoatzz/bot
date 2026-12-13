import type { LogbookEntry } from './types';

function cell<T>(initial: T) {
	let v = $state(initial);
	return {
		get value(): T {
			return v;
		},
		set(next: T) {
			v = next;
		}
	};
}

export const logbook = cell<LogbookEntry | null>(null);
