export function sharedRead<T>(load: () => Promise<T>, lifetime: number) {
	let pending: Promise<T> | undefined;
	let recent: { value: T; until: number } | undefined;
	return (force = false): Promise<T> => {
		if (pending) return pending;
		if (!force && recent && recent.until > Date.now()) return Promise.resolve(recent.value);
		recent = undefined;
		pending = load().then(value => {
			if (value != null && lifetime) recent = { value, until: Date.now() + lifetime };
			return value;
		}).finally(() => { pending = undefined; });
		return pending;
	};
}

export function whileVisible(node: HTMLElement, { read, interval = 60_000, margin = 120 }: {
	read: () => Promise<void>;
	interval?: number;
	margin?: number;
}) {
	let nearby = false;
	let running = false;
	let next = 0;
	let timer: ReturnType<typeof setTimeout>;
	async function check() {
		clearTimeout(timer);
		if (!nearby || running || document.hidden || document.querySelector('dialog[open]')) return;
		if (Date.now() >= next) {
			running = true;
			try {
				await read();
			} finally {
				next = Date.now() + interval;
				running = false;
			}
		}
		if (nearby && !document.hidden) timer = setTimeout(check, Math.max(0, next - Date.now()));
	}
	const observer = new IntersectionObserver(entries => {
		nearby = entries[entries.length - 1].isIntersecting;
		void check();
	}, { rootMargin: margin + 'px' });
	observer.observe(node);
	document.addEventListener('visibilitychange', check);
	document.addEventListener('close', check, true);
	return {
		destroy() {
			nearby = false;
			clearTimeout(timer);
			observer.disconnect();
			document.removeEventListener('visibilitychange', check);
			document.removeEventListener('close', check, true);
		}
	};
}
