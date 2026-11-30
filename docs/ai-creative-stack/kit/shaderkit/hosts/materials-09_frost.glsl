// Host for materials/09_frost: one stellar dendrite lying on dark velvet. frostDendriteSolid() is the plate
// with its roof facets; the view ray is bent through it with frostDendriteThrough().
#define STEPS 150
#define STEP .8
#define EPS .0003
#define OWN_SHADE
#define SHADOW_AMOUNT .35
#define AO_AMOUNT .5
#define KEY_EL 30.
#define KEY_AZ -70.
#define EXPOSURE 1.3
#define FLOOR_ALB vec3(.006, .008, .020)
#define FLOOR_SPEC .04
const vec3 BMIN = vec3(-1.06, 0., -1.06), BMAX = vec3(1.06, .05, 1.06);
View view() { return View(vec3(0., .0, .02), 8., 62., 4.3, 29.); }

FrostDendriteSpec hostSpec() {
    FrostDendriteSpec s = frostDendriteSpec();
    s.branchCount = 7.; s.branchReach = .33; s.tertiary = 1.; s.ridgeSlope = .34; s.plateHeight = .007; s.bevelSlope = .9; s.rimHeight = .007; s.seed = 3.;
    return s;
}
float map(vec3 p) { FrostDendrite r; return frostDendriteSolid(p - vec3(0., .004, 0.), 1., 1., hostSpec(), r); }
vec3 hostShade(vec3 ro, vec3 rd, float t) {
    vec3 p = ro + rd * t, n = st_normal(p, t), L = st_keyDir();
    FrostDendrite r;
    frostDendriteSolid(p - vec3(0., .004, 0.), 1., 1., hostSpec(), r);
    float F = frostDendriteFresnel(max(-dot(n, rd), 0.), 1.31);
    vec3 c = st_env(reflect(rd, n), .05) * (F + .02) * 1.6;
    vec4 th = frostDendriteThrough(rd, n, max(r.height, .003), 1.31);
    vec3 under = th.w < 0. ? st_env(vec3(th.x, abs(th.y), th.z), .1) : st_back(th.xyz) * .6 + vec3(.004, .006, .014);
    c += under * (1. - F) * exp(-abs(th.w) * vec3(1.4, .6, .4));
    float facing = max(dot(n, L), 0.), side = pow(1. - abs(dot(n, normalize(L + vec3(0., 1., 0.)))), 1.);
    float rime = frostDendriteRime(p.xz, 1., r, .35);
    vec3 ice = vec3(.62, .74, .88);
    c += ice * ST_KEY * (.05 * r.ridge + .20 * r.bevel * (.3 + facing) + .10 * side * r.facet + .22 * rime * (.25 + facing)) ;
    vec3 h = normalize(L - rd);
    c += ST_KEY * F * min(st_ggx(max(dot(n, h), 0.), .02) * .10, 8.);
    return c;
}
