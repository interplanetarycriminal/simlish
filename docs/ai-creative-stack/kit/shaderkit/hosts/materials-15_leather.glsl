// Host for materials/15_leather: a tooled strap panel. leatherTool() takes a flower cut, seeder stamps and
// a border crease; leatherGrain() lays the hide under them; leatherSurface() builds the cut wall.
#define STEPS 170
#define STEP .9
#define EPS .0003
#define AO_SIZE .06
#define FIELD_GAIN 1.5
#define KEY_EL 30.
#define KEY_AZ -58.
const vec3 BMIN = vec3(-1.32, 0., -.90), BMAX = vec3(1.32, .30, .90);
View view() { return View(vec3(0., .14, .05), 26., 40., 3.7, 29.); }
const float HTOP = .20, HG = .030;

LeatherSpec hostHide() { LeatherSpec s = leatherSpec(); s.grain = 1.4; s.footprint = .004; s.wrinkle = .5; return s; }
LeatherToolSpec hostTools() { LeatherToolSpec t = leatherToolSpec(); t.depth = .022; t.bevelWidth = .085; t.stampDepth = .013; t.cutDepth = .040; t.cutWidth = .007; t.creaseWidth = .012; t.burnish = .9; return t; }
float hostPetals(vec2 x) {
    float a = atan(x.y, x.x), r = length(x);
    return (r - (.34 + .10 * cos(5. * a) + .02 * cos(10. * a))) * .82;
}
LeatherTool hostTool(vec2 x) {
    const float e = .002;
    float d = hostPetals(x);
    vec2 g = vec2(hostPetals(x + vec2(e, 0.)) - hostPetals(x - vec2(e, 0.)), hostPetals(x + vec2(0., e)) - hostPetals(x - vec2(0., e))) / (2. * e);
    vec3 stamp = leatherStampSeeder(x, vec2(0.), .055);
    vec2 c = vec2(0.);
    for (int i = 0; i < 10; i++) {                                 // ring of seeder dots, then one per petal
        float an = float(i) * TAU / 10. + .3;
        vec2 q = (i % 2 == 0 ? .155 : .150) * vec2(cos(an), sin(an));
        vec3 s = leatherStampSeeder(x, q, .030);
        if (s.x < stamp.x) { stamp = s; c = q; }
    }
    float r = c == vec2(0.) ? .055 : .030;
    float rim = abs(st_box2(x, vec2(1.06, .64) - .14) - .14);
    return leatherTool(vec3(d, g), vec3(stamp.x, stamp.yz * 0.), leatherSeederTex(x, c, r), rim, hostTools());
}
float hostThread(vec3 p, out float id) {                           // saddle stitches in the outer groove
    vec2 x = p.xz;
    float ring = st_box2(x, vec2(1.16, .74) - .14) - .14;
    float s = abs(x.x) > abs(x.y) * 1.56 ? x.y : x.x;
    if (length(max(abs(x) - (vec2(1.16, .74) - .14), 0.)) > 0. && all(greaterThan(abs(x), vec2(1.16, .74) - .14))) s = atan(abs(x.y) - .60, abs(x.x) - 1.02) * .14;
    float u = s / .105; id = floor(u); u = (fract(u) - .5) * .105;
    float arch = (1. - smoothstep(.0, .045, abs(u))) * .014;
    vec3 q = vec3(max(abs(u) - .034, 0.), p.y - HTOP + .006 - arch, ring + u * .18);
    return length(q) - .0125;
}
float map(vec3 p) {
    float slab = st_box2(p.xz, vec2(1.26, .84) - .20) - .20;
    float base = p.y - HTOP;
    if (max(base, slab) > .10) return max(max(base, slab) - .03, -p.y);
    LeatherGrain g = leatherGrain(p.xz, HG, 1.15, hostHide(), hostTool(p.xz));
    vec3 b = leatherBound(HG, 1.15, hostHide(), hostTools());
    vec2 e = vec2(leatherSurface(base, g, b.y, .003), slab) + .035;
    float d = min(max(e.x, e.y), 0.) + length(max(e, 0.)) - .035;
    d = max(d, -leatherCutV(abs(hostPetals(p.xz)), base, hostTools().cutDepth, hostTools().cutWidth));
    float gr = abs(st_box2(p.xz, vec2(1.16, .74) - .14) - .14), bd = abs(st_box2(p.xz, vec2(1.06, .64) - .14) - .14);
    d = max(d, -leatherCrease(gr, base, .016, .020));
    d = max(d, -leatherCrease(bd, base, .012, .012));
    float id;
    return min(max(d, -p.y), hostThread(p, id));
}
Surf look(vec3 p, vec3 n, vec3 v) {
    float id;
    if (hostThread(p, id) < .002) { Surf s = surf(st_rgb(226., 210., 172.) * (.8 + .25 * sin(p.x * 400. + p.z * 400.)), .7, n); s.sheen = vec3(.1); return s; }
    LeatherGrain g = leatherGrain(p.xz, HG, 1.15, hostHide(), hostTool(p.xz));
    vec3 c = mix(st_rgb(150., 88., 54.), st_rgb(178., 112., 72.), .4 + .4 * g.cellId * .3 + .4 * fbm(p.xz * 3.));
    c *= 1. - .35 * g.valley - .30 * g.follicle - .25 * g.wrinkle;
    c = mix(c, st_rgb(74., 36., 22.), .72 * g.burnish);
    if (n.y < .55 && p.y < HTOP - .03) c = mix(st_rgb(112., 66., 42.), st_rgb(138., 86., 56.), vnoise(p * 80.));
    Surf s = surf(c, mix(.52, .34, g.burnish) + g.lodRough, n);
    vec3 t = vec3(g.tangent.x, 0., g.tangent.y);
    s.emit = c * ST_KEY * .10 * leatherSheen(n, v, st_keyDir(), t, s.rough);
    s.coat = .25; s.coatRough = .32; s.occ = 1. - .25 * g.valley - .25 * g.press;
    return s;
}
