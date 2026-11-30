// Host for sculpt/20_wrinkle: satin pulled into a gather. wrinkle() is the height; its fold direction turns
// the highlight and satinFloat() breaks it into floats.
#define BAKE
#define FIELD_GAIN 2.2
#define STEPS 150
#define STEP .85
#define AO_SIZE .22
#define KEY_EL 36.
#define KEY_AZ -70.
const vec3 BMIN = vec3(-1.5, 0., -1.15), BMAX = vec3(1.5, .62, 1.15);
View view() { return View(vec3(-.02, .06, .02), 18., 40., 3.5, 30.); }
const float HF = 1.15;

WrinkleSpec hostSpec() {
    WrinkleSpec s = wrinkleSpec();
    s.compression = .0; s.gather[0] = vec4(-.10, -.12, 1., 11.); s.reach = 2.2; s.ridge = .54; s.sharp = .65; s.meander = .28; s.knot = .16; s.crease = .22;
    return s;
}
float hostHem(vec2 x) { return st_box2(x + .03 * vec2(sin(x.y * 3.1), sin(x.x * 2.7 + 1.)), vec2(1.40, 1.04)); }
Wrinkle hostW(vec2 x) { return wrinkle(x * HF, hostSpec()); }
float bakeHeight(vec2 x) { return hostW(x).h / HF; }
vec3 bakeColor(vec2 x) { Wrinkle r = hostW(x); return st_rgb(118., 14., 36.) * (1. - .35 * r.crease); }
float map(vec3 p) {
    float edge = hostHem(p.xz) * .8;
    if (p.y > .62) return max(p.y - .58, edge);
    Wrinkle r = hostW(p.xz);
    float L = wrinkleSlope(hostSpec());
    float e = p.y - r.h / HF - .012;
    float d = e / sqrt(1. + min(L * L, 5.));
    return max(max(d, -(e + .05) / sqrt(1. + min(L * L, 5.))), edge);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    Wrinkle r = hostW(p.xz);
    vec4 fl = satinFloat(p.xz * 150., 5., 2.);
    vec3 warpDir = vec3(0., dot(r.grad, vec2(0., 1.)), 1.);
    vec3 t = normalize(warpDir - n * dot(warpDir, n));
    vec3 c = mix(st_rgb(84., 5., 22.), st_rgb(98., 9., 28.), fl.w) * (.95 + .07 * fl.x);
    Surf s = surf(c * (1. - .35 * r.crease), .30, n);
    s.aniso = t; s.anisoAmt = .55; s.spec = .8; s.metal = .30;
    s.alb = mix(s.alb, s.alb * 1.06, fl.x);
    s.sheen = vec3(.22, .03, .07); s.wrap = .2; s.sss = vec3(.35, .05, .08);
    s.occ = 1. - .45 * r.crease;
    return s;
}
