// Host for sculpt/02_polish: a terrazzo slab, rough as cast at the back and ground toward the front by
// polish(). The lap plane is tilted, so one slab shows every stage; pinholes are cut with polishPoreSd().
#define BAKE
#define FIELD_GAIN 1.2
#define STEPS 170
#define AO_SIZE .12
const vec3 BMIN = vec3(-1.3, 0., -.85), BMAX = vec3(1.3, .36, .85);
View view() { return View(vec3(0., .17, .06), -27., 34., 4.3, 30.); }

float hostRaw(vec2 x) { return .285 + .10 * (fbm(x * 3.1 + 4.) - .5) + .035 * (vnoise(x * 13.) - .5); }
PolishSpec hostSpec(vec2 x) {
    PolishSpec s = polishSpec();
    s.normal = normalize(vec3(.02, 1., .06)); s.offset = .262;
    s.stage = smoothstep(-.7, .85, x.x) * .85; s.grit = .0035; s.scratchDepth = .0007; s.scratchLength = .12;
    s.knee = .02; s.chamfer = .004; s.pores = .22; s.poreSize = .055;
    return s;
}
Polish hostPolish(vec2 x) { return polish(vec3(x.x, hostRaw(x), x.y), hostSpec(x)); }
float bakeHeight(vec2 x) { return hostPolish(x).h; }
vec3 hostStone(vec3 p) {
    vec3 a = voronoi3(p * 7.5 + 3., .95), b = voronoi3(p * 21., .95);
    vec3 cement = st_rgb(196., 190., 180.) * (.9 + .16 * vnoise(p * 45.));
    vec3 chip = a.z < .22 ? st_rgb(178., 92., 70.) : a.z < .42 ? st_rgb(62., 72., 74.) : a.z < .6 ? st_rgb(132., 142., 120.) : a.z < .8 ? st_rgb(226., 220., 208.) : st_rgb(176., 150., 112.);
    vec3 grit = b.z < .3 ? st_rgb(90., 84., 80.) : b.z < .6 ? st_rgb(214., 206., 196.) : st_rgb(168., 128., 98.);
    cement = mix(cement, grit, step(.18, b.x) * step(.45, fract(b.z * 13.)));
    chip *= .82 + .3 * vnoise(p * 60. + a.z * 9.);
    return mix(cement, chip, smoothstep(.075, .095, a.x) * step(.42, fract(a.z * 7.7)));
}
vec3 hostSkin(vec3 p) {                                     // cast skin: cement paste over the aggregate
    vec3 a = voronoi3(p * 7.5 + 3., .95);
    return st_rgb(138., 134., 126.) * (.72 + .4 * fbm(p * 14.)) * mix(1., .86, smoothstep(.2, .3, a.x));
}
vec3 bakeColor(vec2 x) {
    Polish r = hostPolish(x);
    vec3 c = hostStone(vec3(x.x, r.h, x.y));
    return mix(hostSkin(vec3(x.x, r.h, x.y)), c, r.land);
}
float map(vec3 p) {
    float sides = st_box2(p.xz, vec2(1.28, .83));
    if (p.y > .40) return max(p.y - .36, sides);
    Polish r = hostPolish(p.xz);
    float d = (p.y - r.hs) / 1.22;
    if (r.land > .01) d = max(d, -polishPoreSd(p, hostSpec(p.xz)));
    vec2 c = vec2(d, sides) + .012;
    return min(max(c.x, c.y), 0.) + length(max(c, 0.)) - .012;
}
Surf look(vec3 p, vec3 n, vec3 v) {
    Polish r = hostPolish(p.xz);
    PolishSpec sp = hostSpec(p.xz);
    float top = smoothstep(.3, .8, n.y), hole = polishPoreSd(p, sp) < .002 ? 1. : 0., land = r.land * top * (1. - hole);
    vec3 c = hostStone(p);
    Surf s = surf(mix(hostSkin(p), c, max(land, 1. - top)), mix(.9, mix(.42, .10, sp.stage), land), n);
    s.rough = mix(s.rough, .55, 1. - top);
    s.occ = 1. - .3 * r.scratch - .35 * hole;
    s.coat = land * sp.stage * .8; s.coatRough = .06;
    return s;
}
