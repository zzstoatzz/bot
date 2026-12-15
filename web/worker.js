const page = /^\/(?:diagnostic|research|capabilities|architecture|market|operator)?\/?$/;

export default {
	async fetch(request, env) {
		const url = new URL(request.url);
		if (/^\/docket\/?$/.test(url.pathname) && ['GET', 'HEAD'].includes(request.method)) {
			url.pathname = '/research';
			return Response.redirect(url, 308);
		}
		// Older tabs can still request chunks from the build bundled with FastAPI.
		if (!page.test(url.pathname) || !['GET', 'HEAD'].includes(request.method)) {
			return fetch(request);
		}
		const shell = await env.ASSETS.fetch(new URL('/index.html', url), { method: request.method });
		if (!shell.ok) return fetch(request);
		return new HTMLRewriter()
			.on('noscript', {
				element(node) {
					node.setInnerContent('<p id="boot-note"><a href="/api/context/map">Phi’s source directory</a></p>', { html: true });
				},
			})
			.transform(shell);
	},
};
