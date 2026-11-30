// Host for sculpt/15_fracture: a glazed stoneware ball hit on its near side. fractureShard() finds the moved
// piece, fractureCut() (five arguments) cuts it, fractureDebris() adds the splinters.
#define STEPS 120
#define STEP .75
#define AO_SIZE .12
const vec3 BMIN = vec3(-1.28, .0, -1.28), BMAX = vec3(1.28, 2.38, 1.42);
View view() { return View(vec3(0., 1.06, 0.), 26., 14., 5.6, 27.); }
const vec3 HC = vec3(0., 1.08, 0.);

FractureSpec hostSpec() {
    FractureSpec s = fractureSpec();
    s.size = .52; s.impact = normalize(vec3(.30, .34, .90)); s.refineRadius = .85; s.explode = .20; s.falloff = .62; s.spin = .30; s.gap = .012;
    s.debris = .45; s.chip = .022; s.levels = 2;
    return s;
}
float hostBase(vec3 q) { return max(length(q) - 1., .86 - length(q)); }        // a thick shell
float map(vec3 p) {
    p -= HC;
    float far = length(p) - 1.27;
    if (far > .06) return far;
    FractureSpec s = hostSpec();
    FractureShard sh = fractureShard(p, s);
    vec3 q = fractureLocal(p, sh);
    Fracture f = fractureCut(hostBase(q), hostBase(fractureLocalNext(sh)), q, sh, s);
    float core = length(p) - .70;
    return min(min(f.d, core), min(fractureDebris(p, s).x, .05));
}
Surf look(vec3 p0, vec3 n, vec3 v) {
    vec3 p = p0 - HC;
    FractureSpec s = hostSpec();
    if (length(p) < .715) {                                                    // glowing core seen through the cracks
        Surf c = surf(vec3(.02), .6, n);
        c.emit = vec3(1.9, .62, .12) * (.55 + .6 * fbm(p * 6.));
        return c;
    }
    FractureShard sh = fractureShard(p, s);
    vec3 q = fractureLocal(p, sh);
    Fracture f = fractureCut(hostBase(q), hostBase(fractureLocalNext(sh)), q, sh, s);
    bool bit = fractureDebris(p, s).x < f.d;
    float skin = bit ? 0. : (1. - f.interior) * smoothstep(.972, .990, length(q));
    vec3 glaze = mix(st_rgb(14., 52., 58.), st_rgb(34., 92., 92.), fbm(q * 3. + sh.id * 2.));
    glaze = mix(glaze, st_rgb(120., 150., 130.), .25 * smoothstep(.62, .8, fbm(q * 9.)));
    vec3 clay = mix(st_rgb(186., 164., 136.), st_rgb(214., 196., 168.), vnoise(q * 22.)) * (.92 + .12 * f.id);
    Surf r = surf(mix(clay, glaze, skin), mix(.85, .22, skin), n);
    r.coat = skin; r.coatRough = .06;
    float glow = smoothstep(1.02, .74, length(p)) * (1. - skin);
    r.emit = vec3(.95, .30, .06) * glow * glow * .55;
    return r;
}
