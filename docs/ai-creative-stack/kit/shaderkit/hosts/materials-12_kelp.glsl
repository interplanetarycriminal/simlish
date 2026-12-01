// Host for materials/12_kelp: a wet bladder-wrack frond on sand, seen from above. kelpRibbon() is the whole
// frond with its forks, ruffled margins, bladders, fertile tips and tears.
#define STEPS 170
#define STEP .9
#define EPS .0003
#define AO_SIZE .08
#define FIELD_GAIN 1.8
#define KEY_EL 38.
#define FLOOR_ALB (vec3(.36, .32, .255) * (.82 + .36 * vnoise(p.xz * 90.) * vnoise(p.xz * 37.)))
#define FLOOR_SPEC .9
const vec3 BMIN = vec3(-1.15, 0., -1.12), BMAX = vec3(1.15, .22, 1.12);
View view() { return View(vec3(.02, .02, -.02), 64., 50., 3.4, 30.); }
const vec2 HSPAN = vec2(.125, 1.0);

KelpSpec hostSpec() { KelpSpec s = kelpSpec(); s.mmPerUnit = 55.; s.forkAngle = 1.0; s.bladderSize = vec3(.60, .34, .40); s.seed = 4.; s.ruffleMM = 1.6; s.receptacles = .7; return s; }
vec3 hostQ(vec3 p) { return p - vec3(0., .010, 0.); }
float map(vec3 p) { return kelpRibbon(hostQ(p), HSPAN, .9, .30, hostSpec()).d; }
Surf look(vec3 p, vec3 n, vec3 v) {
    KelpSpec sp = hostSpec();
    KelpRibbon k = kelpRibbon(hostQ(p), HSPAN, .9, .30, sp);
    vec3 c = st_lin(kelpTissueAlbedo(k, sp));
    vec3 tr = kelpTransmittance(k, n, -v, sp);
    c = mix(c, c + vec3(.30, .24, .10) * tr, .6 * (1. - k.bladder));
    c = mix(c, c * vec3(1.25, 1.12, .85), .6 * k.bladder + .4 * k.receptacle);
    c *= 1. - .25 * k.tear;
    Surf s = surf(c, .34, n);
    s.coat = .9; s.coatRough = .14;
    s.wrap = .25; s.sss = vec3(.34, .24, .06);
    return s;
}
