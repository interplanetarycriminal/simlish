// Host for sculpt/03_crater: a sample tray of regolith. One large complex crater is stamped with crater()
// and craterStamp() over a craterField() of smaller ones. Bound: steep only inside crater discs (zone).
#define BAKE
#define FIELD_GAIN 1.4
#define STEPS 200
#define KEY_EL 22.
#define KEY_AZ -62.
#define SHADOW_K 22.
#define SHADOW_STEPS 60
#define SHADOW_MAX .08
#define AO_SIZE .16
#define EXPOSURE 1.35
#define AMBIENT .4
const vec3 BMIN = vec3(-1.32, 0., -1.06), BMAX = vec3(1.32, .62, 1.06);
View view() { return View(vec3(-.02, .30, .06), 16., 37., 4.5, 30.); }

const vec2 HC = vec2(-.12, -.10);
Crater hostField(vec2 x) {
    CraterFieldSpec s = craterFieldSpec();
    s.cell = 1.1; s.octaves = 5; s.density = .55; s.radius = vec2(.10, .27);
    s.crater.transition = .9; s.crater.hummock = .35;
    Crater f = craterField(x + vec2(3.7, 1.9), s);
    CraterSpec b = craterSpec();
    b.transition = .34; b.depth = .34; b.complexDepth = .27; b.terraces = 4.; b.peak = .5; b.floorFrac = .40; b.hummock = .4; b.scallop = .07;
    Crater c = crater(x - HC, .70, .10, 4.2, b), r = f;
    r.zone = min(f.zone, length(x - HC) - 1.5 * .70 * 1.07);
    r.h = craterStamp(f.h * .8, c);
    r.rays = max(f.rays * (1. - c.cover), c.rays); r.ejecta = max(f.ejecta * (1. - c.cover), c.ejecta);
    r.fresh = mix(f.fresh, c.fresh, c.cover); r.interior = mix(f.interior, c.interior, c.cover); r.rim = max(f.rim * (1. - c.cover), c.rim);
    return r;
}
float hostH(vec2 x, out Crater r) { r = hostField(x); return .34 + r.h + .010 * (fbm(x * 7.) - .5); }
float bakeHeight(vec2 x) { Crater r; return hostH(x, r); }
vec3 hostDust(vec2 x, Crater r) {
    float g = fbm(x * 5.), f = vnoise(x * 70.);
    vec3 c = mix(st_rgb(92., 89., 85.), st_rgb(128., 123., 116.), g);
    c = mix(c, st_rgb(176., 171., 163.), clamp(.75 * r.rays + .28 * r.ejecta * r.fresh + .25 * r.rim, 0., 1.));
    return c * (.86 + .24 * f);
}
vec3 bakeColor(vec2 x) { Crater r; hostH(x, r); return hostDust(x, r); }
float map(vec3 p) {
    float sides = st_box2(p.xz, vec2(1.30, 1.04));
    if (p.y > .66) return max(p.y - .6, sides);
    Crater r;
    float h = hostH(p.xz, r), e = p.y - h;
    float d = e > 0. ? max(min(e / 1.08, max(r.zone, 0.)), e / 1.75) : e / 1.75;
    return max(d, sides);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    if (max(abs(p.x) - 1.297, abs(p.z) - 1.037) > 0.) {
        float b = vnoise(p * vec3(9., 30., 9.)), g = voronoi3(p * 16., .9).x;
        return surf(st_rgb(84., 81., 78.) * (.55 + .35 * b + .5 * smoothstep(0., .2, g)), .95, n);
    }
    Crater r; hostH(p.xz, r);
    Surf s = surf(hostDust(p.xz, r), .97, n);
    s.spec = .3;
    return s;
}
