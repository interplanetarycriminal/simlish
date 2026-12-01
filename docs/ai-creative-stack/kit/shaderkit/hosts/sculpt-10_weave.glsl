// Host for sculpt/10_weave: a fold of 3/1 twill denim in two-ply yarn, indigo warp over ecru weft. weave()
// is the relief, weaveHelix() turns the highlight along the plies.
#define BAKE
#define FIELD_GAIN 2.
#define STEPS 180
#define STEP .85
#define AO_SIZE .10
#define KEY_EL 38.
const vec3 BMIN = vec3(-1.35, 0., -1.02), BMAX = vec3(1.35, .60, 1.02);
View view() { return View(vec3(0., .16, .04), -24., 35., 4.3, 29.); }
const float HP = .047;                            // yarn pitch

WeaveSpec hostSpec() {
    WeaveSpec s = weaveSpec();
    s.repeat = 4.; s.up = 3.; s.step = 1.; s.balance = .35; s.width = .92; s.fuzz = .07; s.plyDepth = .28; s.twist = 1.3;
    return s;
}
float hostBase(vec2 x) { return .20 + .115 * sin(1.9 * x.x + .7 * x.y + .4) + .035 * sin(3.1 * x.y - 1.1 * x.x); }
Weave hostWeave(vec2 x) { return weave(x / HP, hostSpec()); }
float bakeHeight(vec2 uv) { return weave(uv, hostSpec()).h; }
vec3 hostYarn(Weave r) {
    vec3 warp = mix(st_rgb(28., 40., 78.), st_rgb(62., 80., 128.), smoothstep(.1, .9, r.id));
    vec3 weft = mix(st_rgb(206., 200., 184.), st_rgb(228., 224., 210.), r.id);
    vec3 c = mix(weft, warp, r.warp);
    c *= .80 + .34 * (.5 + .5 * cos(TAU * r.twist));
    c *= .88 + .20 * vnoise(vec2(r.along * 9., r.across * 5. + r.index * 7.));
    return mix(c, vec3(.02, .022, .03), .8 * r.gap) * (1. - .35 * r.occ);
}
vec3 bakeColor(vec2 uv) { return hostYarn(weave(uv, hostSpec())); }
float map(vec3 p) {
    float edge = st_box2(p.xz, vec2(1.28, .95)) ;
    float d0 = p.y - hostBase(p.xz);
    if (d0 > .16) return max(d0 * .9 - .06, edge);
    float L = weaveSlope(hostSpec()) * .62;
    float h = HP * hostWeave(p.xz).h;
    float top = (d0 - h) / sqrt(1.08 + L * L);
    return max(max(max(top, d0 * .9 - .06), -(d0 + .055) * .9), edge);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    Weave r = hostWeave(p.xz);
    vec3 c = hostYarn(r);
    Surf s = surf(c, .86, n);
    vec3 h = weaveHelix(r, hostSpec());
    vec3 t = r.warp > .5 ? vec3(h.y, 0., h.x) : vec3(h.x, 0., h.y);
    s.aniso = normalize(t - n * dot(t, n)); s.anisoAmt = .6;
    s.sheen = mix(vec3(.16, .155, .14), vec3(.06, .08, .14), r.warp); s.occ = 1. - .35 * r.occ; s.spec = .6;
    return s;
}
