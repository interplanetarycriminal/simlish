// Host for materials/08_ferrofluid: a pool in a glazed dish over a disc magnet. ferrofluidDist() is the
// surface, lean and meniscus included; the magnet stands under the dish.
#define STEPS 200
#define STEP .9
#define AO_SIZE .2
#define KEY_EL 40.
#define ENV_GAIN 2.6
const vec3 BMIN = vec3(-1.02, 0., -1.02), BMAX = vec3(1.02, .90, 1.02);
View view() { return View(vec3(0., .33, 0.), 18., 21., 3.5, 29.); }
const float HY = .22;

FerrofluidSpec hostSpec() { FerrofluidSpec s = ferrofluidSpec(); s.pitch = .165; s.drive = 1.8; s.amp = 1.7; s.sharp = .8; return s; }
float hostDish(vec3 p) {
    float r = length(p.xz);
    float wall = max(abs(r - .865) - .085, abs(p.y - (HY + .10)) - .115);
    vec2 q = vec2(abs(r - .865) - .055, abs(p.y - (HY + .10)) - .085);
    wall = length(max(q, 0.)) + min(max(q.x, q.y), 0.) - .030;
    float base = max(r - .88, abs(p.y - (HY - .005)) - .030);
    return min(wall, base);
}
float hostMagnet(vec3 p) { return sdCylinder(p - vec3(0., .10, 0.), .60, .09) - .010; }
float map(vec3 p) {
    float d = min(hostDish(p), hostMagnet(p));
    float r = length(p.xz);
    if (r < .9) {
        FerroPeaks o;
        vec3 q = p - vec3(0., HY, 0.);
        d = min(d, max(ferrofluidDist(q, hostSpec(), o), max(r - .80, .02 - q.y)));
    }
    return d;
}
Surf look(vec3 p, vec3 n, vec3 v) {
    float dd = hostDish(p), dm = hostMagnet(p);
    FerroPeaks o;
    float df = length(p.xz) < .9 ? max(ferrofluidDist(p - vec3(0., HY, 0.), hostSpec(), o), length(p.xz) - .80) : 1.;
    if (df < min(dd, dm)) {
        Surf s = surf(vec3(.012, .011, .010), .10, n);
        s.spec = 1.6; s.coat = 1.; s.coatRough = .05;
        s.alb += vec3(.02, .010, .004) * o.tip;
        return s;
    }
    if (dm < dd) { Surf s = surf(vec3(.46, .46, .47), .30, n); s.metal = 1.; return s; }
    Surf s = surf(st_rgb(226., 224., 218.), .32, n);
    s.coat = .8; s.coatRough = .08;
    return s;
}
