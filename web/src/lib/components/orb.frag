precision highp float;
uniform vec2 size;
uniform float time, charge;
uniform vec2 touchPoint;

float hash(vec2 p) {
	vec3 q = fract(p.xyx * vec3(.1031,.1030,.0973));
	q += dot(q, q.yzx + 33.33);
	return fract((q.x + q.y) * q.z);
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
	vec2 p = (gl_FragCoord.xy - size*.5) / (size.x/3.);
	vec3 color = vec3(0.);
	p.y -= .032*sin(time*.77);
	p -= touchPoint*.065;
	float a = atan(p.y,p.x);
	p /= 1.+(.02+.028*charge)*sin(a*3.+t*1.6)+.014*cos(a*4.-t)+charge*.09;
	float r = length(p);
	vec3 aura = spectrum(a+t*.6);
	color += (.07+.18*charge)*aura*bell((r-1.)*2.3) + vec3(.06,.12,.19)*bell(r*.83);
	if (r<1.02) color = mix(color,glass(p,min(r,1.),t),1.-smoothstep(.994,1.006,r));
	color += vec3(.7,.86,1.)*(.45*bell((r-1.)*135.)+.1*bell((r-1.)*20.));
	color += (hash(gl_FragCoord.xy)-.5)*.012;
	gl_FragColor = vec4(color * (1.-smoothstep(1.14,1.42,r)),1.);
}
