// Host for materials/13_coral: a staghorn colony. coralForkOn() grows it from the floor with its crust,
// coralForkLook() gives tissue, pale tips and calices, coralForkFuzz() the velvet rim.
#define STEPS 120
#define STEP .7
#define AO_SIZE .05
#define KEY_EL 50.
#define FLOOR_ALB (vec3(.42, .40, .34) * (.85 + .3 * vnoise(p.xz * 60.)))
#define SHADOW_STEPS 24
const vec3 BMIN = vec3(-.98, 0., -.98), BMAX = vec3(.98, 1.72, .98);
View view() { return View(vec3(0., .80, 0.), 28., 13., 5.1, 25.); }

CoralForkSpec hostSpec() { CoralForkSpec s = coralForkSpec(); s.seed = 2.; s.density = 9.; s.coralliteRadius = .12; s.protrude = .20; return s; }
float map(vec3 p) {
    vec3 a = abs(p) - vec3(.95, 1.70, .95);
    float far = max(a.x, max(a.y, a.z));
    if (far > .03) return far;
    return coralForkOn(p, 1., 1., hostSpec(), p.y + .03).d;
}
Surf look(vec3 p, vec3 n, vec3 v) {
    CoralForkSpec sp = hostSpec();
    CoralFork c = coralForkOn(p, 1., 1., sp, p.y + .03);
    CoralForkLook k = coralForkLook(c, sp, p * 10.);
    Surf s = surf(st_lin(clamp(k.albedo, 0., 1.)), k.rough, n);
    s.sheen = vec3(.30, .26, .20) * k.fuzz * coralForkFuzz(n, v);
    s.occ = 1. - .55 * c.pit; s.wrap = .15; s.sss = vec3(.25, .15, .07); s.spec = .6;
    return s;
}
