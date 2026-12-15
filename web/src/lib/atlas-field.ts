import type { Atlas } from './types';

type Point = Atlas['points'][number];
type Paint = (
	ctx: CanvasRenderingContext2D,
	point: Point,
	x: number,
	y: number,
	overview: boolean
) => void;

// Keep both sizes of Phi's original glyphs on one texture. The camera changes
// every frame, but neither the coordinates nor the marks need uploading again.
export function createField(canvas: HTMLCanvasElement, paint: Paint) {
	const gl = canvas.getContext('webgl', { alpha: true, antialias: false, depth: false });
	if (!gl) return;
	const program = gl.createProgram();
	if (!program) return;
	function attach(type: number, source: string) {
		if (!gl || !program) return;
		const shader = gl.createShader(type);
		if (!shader) return;
		gl.shaderSource(shader, source);
		gl.compileShader(shader);
		gl.attachShader(program, shader);
		gl.deleteShader(shader);
	}
	attach(
		gl.VERTEX_SHADER,
		`
		attribute vec3 mark;
		uniform vec4 camera;
		uniform vec2 style;
		varying mediump vec2 cell;
		void main() {
			gl_Position = vec4(mark.xy * camera.xy + camera.zw, 0., 1.);
			gl_PointSize = style.x;
			cell = vec2(mark.z,style.y);
		}
	`
	);
	attach(
		gl.FRAGMENT_SHADER,
		`
		precision mediump float;
		uniform sampler2D symbols;
		varying mediump vec2 cell;
		void main() {
			gl_FragColor = texture2D(symbols, (cell + gl_PointCoord) / vec2(32.,2.), -0.65);
		}
	`
	);
	gl.linkProgram(program);
	if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
		gl.deleteProgram(program);
		return;
	}
	gl.useProgram(program);
	const camera = gl.getUniformLocation(program, 'camera');
	const style = gl.getUniformLocation(program, 'style');
	const buffer = gl.createBuffer();
	const texture = gl.createTexture();
	gl.bindTexture(gl.TEXTURE_2D, texture);
	gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
	gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
	gl.enable(gl.BLEND);
	gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
	gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
	const attr = gl.getAttribLocation(program, 'mark');
	gl.enableVertexAttribArray(attr);
	gl.vertexAttribPointer(attr, 3, gl.FLOAT, false, 0, 0);
	let last: Point[] | undefined;
	return {
		draw(
			points: Point[],
			w: number,
			h: number,
			ox: number,
			oy: number,
			k: number,
			size: number,
			overview: boolean
		) {
			if (gl.isContextLost()) return false;
			if (last !== points) {
				const sheet = document.createElement('canvas');
				sheet.width = 32 * 64;
				sheet.height = 2 * 64;
				const ctx = sheet.getContext('2d')!;
				ctx.scale(2, 2);
				const slots = new Map<string, number>();
				const data = new Float32Array(points.length * 3);
				for (let i = 0; i < points.length; i++) {
					const p = points[i];
					const key = p.kind + ':' + (p.promotion_status === 'promoted');
					let slot = slots.get(key);
					if (slot == null) {
						slot = slots.size;
						if (slot >= 32) return false;
						slots.set(key, slot);
						paint(ctx, p, 32 * slot + 16, 16, true);
						paint(ctx, p, 32 * slot + 16, 48, false);
					}
					data[i * 3] = p.x!;
					data[i * 3 + 1] = p.y!;
					data[i * 3 + 2] = slot;
				}
				gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, sheet);
				gl.generateMipmap(gl.TEXTURE_2D);
				gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
				last = points;
			}
			gl.viewport(0, 0, canvas.width, canvas.height);
			gl.clear(gl.COLOR_BUFFER_BIT);
			gl.uniform4f(camera, (2 * k) / w, (2 * k) / h, (2 * ox) / w - 1, 1 - (2 * oy) / h);
			gl.uniform2f(style, (32 * size) / 4.6, overview ? 0 : 1);
			gl.drawArrays(gl.POINTS, 0, points.length);
			return true;
		},
		destroy() {
			gl.deleteTexture(texture);
			gl.deleteBuffer(buffer);
			gl.deleteProgram(program);
		}
	};
}
