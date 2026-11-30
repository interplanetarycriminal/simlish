// Host for sculpt/14_trimfacet: a water-worn boulder planed by trimFacet(). Cut faces show fresh granite,
// the rest keeps its weathered skin.
#define STEPS 90
#define STEP .95
#define AO_SIZE .28
const vec3 BMIN = vec3(-1.12, 0., -.86), BMAX = vec3(1.12, 1.32, .86);
View view() { return View(vec3(0., .58, 0.), 22., 20., 4.5, 27.); }

TrimFacetSpec hostSpec() {
    TrimFacetSpec s = trimFacetSpec();
    s.center0 = vec3(-.16, .62, 0.); s.radii0 = vec3(.82, .62, .74);
    s.center1 = vec3(.30, .57, .03); s.radii1 = vec3(.74, .54, .66);
    s.angle = .50; s.coverage = .86; s.stretch = .35; s.burr = .010; s.rasp = .0007; s.raspPitch = .022; s.seed = 5.;
    return s;
}
float hostEll(vec3 p, vec3 c, vec3 r) { return (length((p - c) / r) - 1.) * min(r.x, min(r.y, r.z)); }
float hostBase(vec3 p) {
    TrimFacetSpec s = hostSpec();
    float d = smin(hostEll(p, s.center0, s.radii0), hostEll(p, s.center1, s.radii1), .22);
    return d + .022 * (vnoise(p * 4.2) - .5) + .010 * (vnoise(p * 11.) - .5);
}
vec3 hostN(vec3 p) { return normalize((p - vec3(.05, .6, 0.)) / vec3(1., .6, .75)); }
float map(vec3 p) {
    float d = hostBase(p) * .92;
    if (d > .3) return d;
    return trimFacet(d, p, hostN(p), hostSpec()).d;
}
Surf look(vec3 p, vec3 n, vec3 v) {
    TrimFacet r = trimFacet(hostBase(p) * .92, p, hostN(p), hostSpec());
    vec3 a = voronoi3(p * 64., .95);
    float g = fbm(p * 60.), salt = smoothstep(.0, .12, a.x);
    vec3 fresh = a.z < .18 ? st_rgb(44., 44., 48.) : a.z < .55 ? st_rgb(150., 148., 146.) : a.z < .85 ? st_rgb(196., 192., 188.) : st_rgb(176., 150., 138.);
    fresh = mix(st_rgb(130., 128., 126.), fresh, .35 + .5 * salt) * (.82 + .34 * g);
    vec3 skin = mix(st_rgb(84., 78., 66.), st_rgb(130., 122., 104.), fbm(p * 5.)) * (.8 + .4 * g);
    skin = mix(skin, st_rgb(94., 104., 62.), .5 * smoothstep(.55, .75, fbm(p * 3. + 9.)) * smoothstep(0., .8, n.y));
    vec3 c = mix(skin, fresh * (.92 + .14 * r.id), r.cut);
    c = mix(c, c * 1.22, smoothstep(.016, 0., r.crease) * r.cut);
    Surf s = surf(c, mix(.92, .62, r.cut), n);
    return s;
}
