// Host for materials/18_dew: drops on a leaf. Six drops are placed by hand, a small layer comes from the
// scatter of the module; dewTrace() refracts the view and dewCaustic() lights the leaf under each drop.
#define STEPS 120
#define STEP .85
#define EPS .0004
#define OWN_SHADE
#define SHADOW_AMOUNT .55
#define AO_SIZE .08
#define KEY_EL 40.
#define KEY_AZ -40.
const vec3 BMIN = vec3(-1.5, 0., -1.12), BMAX = vec3(1.5, .46, 1.12);
View view() { return View(vec3(.02, .10, .04), 24., 42., 3.2, 30.); }
const float HY = .09;

float hostLeafEdge(vec2 x) {
    float t = (x.x + 1.4) / 2.85;
    return abs(x.y) - 1.02 * pow(max(4. * t * (1. - t), 0.), .62);
}
float hostVein(vec2 x, out float fine) {
    float mid = abs(x.y) - .010;
    float k = x.x - .55 * abs(x.y) - .10 * x.y * x.y;
    float side = abs(fract(k * 4.2) - .5) / 4.2;
    side = .119 - side;
    vec3 v = voronoi2(x * 17., .8);
    fine = 1. - smoothstep(.0, .09, v.x);
    return min(mid, side * .85);
}
float hostLeafH(vec2 x) {
    float f, v = hostVein(x, f);
    return HY + .035 * x.y * x.y - .012 * exp(-v * v * 3200.) - .003 * f;
}
DewShape hostDrop(int i) {
    vec3 c = i == 0 ? vec3(-.30, .30, .26) : i == 1 ? vec3(.26, -.12, .20) : i == 2 ? vec3(.10, .52, .17) : i == 3 ? vec3(-.62, -.22, .16) : i == 4 ? vec3(.72, .24, .13) : vec3(-.06, -.52, .12);
    DewSpec s = dewSpec();
    s.origin = vec3(c.x, HY + .035 * c.y * c.y, c.y);
    s.normal = normalize(vec3(0., 1., -.07 * c.y)); s.tangent = vec3(0., 0., -sign(c.y)); s.capLength = .22; s.sink = .012; s.seed = float(i) + 1.; s.sag = .05;
    return dewShape(c.z, 1.75, s);
}
DewScatterSpec hostScatter() { DewScatterSpec s = dewScatterSpec(); s.cell = .20; s.rMin = .014; s.rMax = .042; s.density = .55; s.capLength = .22; s.seed = 7.; return s; }
bool hostSmall(vec2 x, out DewShape d) {
    DewScatterSpec s = hostScatter();
    DewCell c = dewScatterCell(x, s);
    DewSeed k = dewScatterSeed(c, s);
    d = hostDrop(0);
    if (!dewScatterMaybe(k, s)) return false;
    dewScatterPlace(k, c, vec2(0., -.07 * k.c.y), .05, s);
    dewScatterAccept(k, hostLeafEdge(k.c), .6, s);
    if (k.keep < .5) return false;
    for (int i = 0; i < 6; i++) { DewShape b = hostDrop(i); if (length(b.o.xz - k.c) < b.a * 1.25 + k.rh) return false; }
    DewSpec q = dewSpec();
    q.origin = vec3(k.c.x, HY + .035 * k.c.y * k.c.y, k.c.y); q.capLength = .22; q.sink = .006; q.seed = k.rnd * 40.;
    d = dewShape(k.a, k.theta, q);
    return true;
}
float hostSlab(vec3 p) { return max(max((p.y - hostLeafH(p.xz)) * .92, hostLeafEdge(p.xz) * .5), hostLeafH(p.xz) - .045 - p.y); }
float map(vec3 p) {
    float d = hostSlab(p);
    if (p.y > .46) return p.y - .44;
    for (int i = 0; i < 6; i++) d = min(d, dewShapeDist(hostDrop(i), p));
    DewShape s;
    DewCell c = dewScatterCell(p.xz, hostScatter());
    if (hostLeafEdge(p.xz) > .03) return d;
    if (p.y < .22) { d = hostSmall(p.xz, s) ? min(d, min(dewShapeDist(s, p), max(c.wall, .004) + 1e-3)) : min(d, max(c.wall, .012)); }
    else d = min(d, p.y - .20);
    return d;
}
vec3 hostLeafColor(vec2 x) {
    float f, v = hostVein(x, f);
    vec3 c = mix(st_rgb(44., 104., 34.), st_rgb(74., 140., 48.), fbm(x * 4.));
    c = mix(c, st_rgb(112., 168., 78.), .55 * f);
    c = mix(c, st_rgb(128., 176., 86.), .7 * exp(-max(v, 0.) * max(v, 0.) * 5200.));
    return c * (.92 + .14 * vnoise(x * 80.));
}
vec3 hostLeaf(vec3 p, vec3 v, float gain) {
    const float e = .003;
    vec3 n = normalize(vec3(hostLeafH(p.xz - vec2(e, 0.)) - hostLeafH(p.xz + vec2(e, 0.)), 2. * e, hostLeafH(p.xz - vec2(0., e)) - hostLeafH(p.xz + vec2(0., e))));
    vec3 L = st_keyDir();
    float sun = gain;
    if (gain < 0.) {
        sun = 1.;
        for (int i = 0; i < 6; i++) sun *= dewCaustic(hostDrop(i), p, L);
        DewShape s;
        if (hostSmall(p.xz, s)) sun *= dewCaustic(s, p, L);
    }
    vec3 c = hostLeafColor(p.xz);
    vec3 col = c * (ST_KEY / 3.14159 * max(dot(n, L), 0.) * sun + vec3(.34, .37, .40));
    vec3 h = normalize(L + v);
    col += ST_KEY * .04 * min(st_ggx(max(dot(n, h), 0.), .16), 4.) * max(dot(n, L), 0.) * min(sun, 1.);
    return col + .03 * st_env(reflect(-v, n), .35);
}
vec3 hostShade(vec3 ro, vec3 rd, float t) {
    vec3 p = ro + rd * t, n = st_normal(p, t), L = st_keyDir();
    DewShape best = hostDrop(0);
    float bd = 1e3;
    for (int i = 0; i < 6; i++) { DewShape s = hostDrop(i); float d = dewShapeDist(s, p); if (d < bd) { bd = d; best = s; } }
    DewShape sm;
    if (hostSmall(p.xz, sm)) { float d = dewShapeDist(sm, p); if (d < bd) { bd = d; best = sm; } }
    if (hostSlab(p) < bd) return hostLeaf(p, -rd, -1.);
    DewOptics o = dewTrace(best, p, n, rd);
    vec3 nd = dewShapeNormal(best, p);
    vec3 c = o.entryF * st_env(reflect(rd, nd), .02) * 2.4;
    vec3 under = o.onLeaf > .5 ? hostLeaf(vec3(o.foot.x, hostLeafH(o.foot.xz), o.foot.z), -o.dir, dewCaustic(best, o.foot, L)) : st_env(o.dir, .05);
    c += under * o.throughput;
    vec3 h = normalize(L - rd);
    return c + ST_KEY * o.entryF * min(st_ggx(max(dot(nd, h), 0.), .006) * .04, 20.);
}
