precision highp float;
uniform vec2 size;
uniform float time, charge;
uniform vec2 touchPoint;

float hash(vec2 p) {
	vec3 q = fract(p.xyx * vec3(.1031,.1030,.0973));
	q += dot(q, q.yzx + 33.33);
	return fract((q.x + q.y) * q.z);
}

float noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f*f*(3.-2.*f);
	return mix(mix(hash(i), hash(i+vec2(1,0)), f.x),
	           mix(hash(i+vec2(0,1)), hash(i+1.), f.x), f.y);
}

vec3 spectrum(float a) {
	vec3 c = .5 + .5*cos(a + vec3(0., 2.1, 4.2));
	return .045 + c*c;
}

float bell(float x) { return exp(-x*x); }

vec3 glass(vec2 p, float r, float t) {
	float z = sqrt(max(0.,1.-r*r));
	vec3 normal = vec3(p,z);
	vec3 ray = refract(vec3(0,0,-1),normal,.76);
	vec3 light = vec3(.015,.042,.085);
	// Integrate luminous folds along the chord inside the glass.
	float chord = -2.*dot(normal,ray);
	for (int i=0; i<24; i++) {
		vec3 q = normal + ray * chord * ((float(i)+.5)/24.);
		float phase = 3.1*q.x + 2.4*q.z + t;
		float fold = q.y + .32*sin(phase)*cos(3.*q.y-t*.7)
			+ .21*sin(4.*q.z-2.*q.x+t*.63) + .12*sin(5.*q.x+q.y-t);
		float energy = .035*bell(fold*3.) + .28*bell(fold*18.);
		light += spectrum(phase + 3.*q.y + 1.8*q.z + .8*sin(t))
			* energy * (1.25-dot(q,q));
	}
	float angle = atan(p.y,p.x);
	vec3 hue = spectrum(angle+t*.6);
	float filament = p.y + .28*sin(3.1*p.x+t+z) + .18*cos(4.*z-t);
	light += spectrum(4.*p.x-t+1.4)*z*(.72*bell(55.*filament) + .3*bell(12.*filament));
	light += (.32+charge*.75)*hue*bell(r*1.9);
	light += vec3(1.,.94,.82)*(1.65+charge)*bell(r*4.3);
	light += hue * (.18*bell((r-.88)*13.) + .45*bell((r-.97)*70.));
	light += vec3(.6,.87,1.)*(.14*pow(r,4.) + 1.25*pow(r,28.));
	// Reflected skylight and a narrower secondary reflection at the waterline.
	vec3 v = reflect(vec3(0.,0.,-1.),normal);
	float arc = v.y + .25*v.x;
	light += vec3(.78,.92,1.) * (1.6*bell((arc-.99)*21.) + .32*bell((arc-.89)*6.))
		* smoothstep(-.25,.45,v.z);
	light += vec3(.45,.61,.89)*bell((v.y-.43*v.x+.97)*34.)*smoothstep(.0,.7,-v.z);
	light += 2.3*bell(length(p-vec2(-.37,.46))*25.);
	return 1.-exp(-light*(1.35+charge*.7));
}

void main() {
	float t = time*.43;
	float radius = min(size.x*.323,size.y*.226);
	vec2 p = (gl_FragCoord.xy-size*vec2(.5,.56))/radius;
	float depth = -p.y-1.32;
	float x = p.x;
	vec3 sky = vec3(.011,.027,.062);
	float mist = noise(p*1.3)+.45*noise(p*3.6)+.21*noise(p*9.);
	sky += vec3(.035,.13,.17)*mist*bell(p.y*.65+.55)*bell(x*.36);
	sky += vec3(.024,.068,.084)*noise(vec2(x*5.-p.y*1.8,p.y*.2))*bell(x*.6);
	vec3 color = sky;
	if (depth > 0.) {
		vec2 uv = vec2(x*6.,depth*125.)/(depth+.65);
		float wave = noise(uv+vec2(0.,time*.56))+.46*noise(uv*2.7-time*.38);
		float ripple = wave-.72;
		float reflection = bell((x+ripple*.55)*2.)*(.15+pow(max(wave,0.),6.)*.29);
		color = (sky*(.48+wave*.4) + reflection*(1.+charge)*(.29+spectrum(x*3.+t)*.67)
			+ vec3(.08,.26,.29)*bell(x*.84)*pow(wave,4.)*.27)*exp(-depth*2.3);
	} else {
		for(int i=0;i<3;i++) {
			vec2 cell = p*(5.+float(i)*3.) + vec2(4.1*float(i),-time*.045);
			float seed = hash(floor(cell));
			vec2 delta = fract(cell)-.12-.76*vec2(seed,hash(floor(cell)+7.));
			color += vec3(.52,.86,.95)*smoothstep(.79,1.,seed)*.74*bell(length(delta)*28.);
		}
	}
	p.y -= .032*sin(time*.77);
	p -= touchPoint*.065;
	float a = atan(p.y,p.x);
	p /= 1.+(.02+.028*charge)*sin(a*3.+t*1.6)+.014*cos(a*4.-t)+charge*.09;
	float r = length(p);
	vec3 aura = spectrum(a+t*.6);
	color += (.07+.18*charge)*aura*bell((r-1.)*2.3) + vec3(.06,.12,.19)*bell(r*.83);
	if (r<1.02) color = mix(color,glass(p,min(r,1.),t),1.-smoothstep(.994,1.006,r));
	color += vec3(.7,.86,1.)*(.45*bell((r-1.)*135.)+.1*bell((r-1.)*20.));
	gl_FragColor = vec4(color + (hash(gl_FragCoord.xy)-.5)*.016,1.);
}
