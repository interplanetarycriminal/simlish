// Host for materials/17_coiling: a rope of syrup laying itself down on a white plate. ropeCoil() is the
// squashed, filleted stack with its heel and falling strand.
#define STEPS 130
#define STEP .8
#define AO_SIZE .2
#define KEY_EL 42.
#define KEY_AZ -60.
const vec3 BMIN = vec3(-1.36, 0., -1.36), BMAX = vec3(1.36, 1.76, 1.36);
View view() { return View(vec3(0., .52, 0.), 24., 24., 4.9, 27.); }

RopeCoilSpec hostSpec() { RopeCoilSpec s = ropeCoilSpec(); s.turns = 5.2; s.softness = .9; s.wobble = .2; s.stagger = .28; s.lift = 1.; s.strandHeight = 1.4; return s; }
float hostPlate(vec3 p) {
    float r = length(p.xz);
    float d = max(r - 1.28, abs(p.y - .055 - .05 * smoothstep(.85, 1.28, r)) - .030);
    return d * .85;
}
RopeCoil hostRope(vec3 p) { return ropeCoil(p - vec3(0., .085, 0.), .54, .150, .088, hostSpec()); }
float map(vec3 p) { return min(hostPlate(p), hostRope(p).d); }
Surf look(vec3 p, vec3 n, vec3 v) {
    RopeCoil r = hostRope(p);
    if (hostPlate(p) < r.d) {
        Surf s = surf(vec3(.74, .73, .70), .22, n);
        s.coat = .7; s.coatRough = .07;
        return s;
    }
    vec3 L = st_keyDir();
    float th = 0.;                                                 // path to the light inside the rope
    for (int i = 0; i < 6; i++) { float d = hostRope(p - n * .01 + L * th).d; if (d > 0.) break; th += max(-d, .012); }
    vec3 deep = ropeCoilTransmit(.16, .088), lit = ropeCoilTransmit(min(th, .4), .088);
    vec3 c = mix(st_rgb(104., 36., 4.), st_rgb(160., 66., 8.), .5 + .4 * (r.stripe - .5));
    Surf s = surf(c * .55, .10, n);
    float sh = st_shadow(p + L * .06, L, 5.);
    s.emit = (lit * vec3(1., .78, .42) * .34 * mix(.35, 1., sh) + deep * .10) * ST_KEY * .20;
    s.emit += vec3(.9, .42, .06) * pow(1. - abs(dot(n, v)), 2.) * .22;
    s.coat = 1.; s.coatRough = .05; s.wrap = .4; s.sss = vec3(.8, .34, .05);
    s.occ = 1. - .35 * r.rope;
    return s;
}
