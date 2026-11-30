// Host for materials/19_damascus: a twist-forged blade and an off-cut of its billet. damascusEtchVolume()
// is cut by the ground faces, damascusEtchFinish() gives both steels their finish.
#define STEPS 120
#define STEP .8
#define EPS .0004
#define AO_SIZE .10
#define KEY_EL 52.
#define ENV_GAIN 1.5
#define FLOOR_ALB vec3(.045, .046, .05)
const vec3 BMIN = vec3(-1.52, 0., -.86), BMAX = vec3(1.52, .30, .74);
View view() { return View(vec3(.02, .05, -.04), 10., 54., 3.9, 30.); }
const float HK = .34;                                              // module units per unit

DamascusEtchSpec hostSpec() {
    DamascusEtchSpec s = damascusEtchSpec();
    s.layer = .006; s.twist = 4.2; s.bars = 4.; s.barWidth = .062; s.flatten = .6; s.etch = .0005; s.seed = 3.; s.polish = .8;
    return s;
}
float hostBladeOutline(vec2 x) {
    float back = x.y - .30 + .16 * smoothstep(-.9, -1.5, x.x) * (-.9 - x.x) * 1.6;
    float edge = -x.y - .26 + .44 * pow(clamp((-.55 - x.x) / .92, 0., 1.), 2.2);
    float d = max(max(back, edge), x.x - .74);
    float tang = max(abs(x.y - .05) - .10, max(.70 - x.x, x.x - 1.36));
    return min(d, tang) * .8;
}
float hostBlade(vec3 p) {
    vec2 x = p.xz;
    float th = x.x > .74 ? .030 : mix(.008, .042, smoothstep(-.30, .10, x.y));
    float d = max(hostBladeOutline(x), abs(p.y - .062) - th);
    d = max(d, -(length(x - vec2(1.06, .05)) - .035));
    return d;
}
vec3 hostBilletQ(vec3 p) { p -= vec3(.78, .075, -.56); p.xz = rot2(-.16) * p.xz; return p; }
float hostBillet(vec3 p) { vec3 q = hostBilletQ(p); return max(sdBox(q, vec3(.58, .065, .20) - .01) - .01, -(length(q.xz - vec2(.42, .0)) - .05)); }
float map(vec3 p) { return min(hostBlade(p), hostBillet(p)) * .96; }
Surf look(vec3 p, vec3 n, vec3 v) {
    bool billet = hostBillet(p) < hostBlade(p);
    vec3 q = billet ? hostBilletQ(p) : p - vec3(0., .062, .04);
    DamascusEtchSpec sp = hostSpec();
    vec3 u = vec3(q.x, q.y, q.z) * HK + (billet ? vec3(.5, 0., .06) : vec3(0.));
    DamascusEtch e = damascusEtchVolume(u, n, v, .0012, sp);
    DamascusEtchFinish f = damascusEtchFinish(e, sp);
    Surf s = surf(f.albedo, f.rough, n);
    s.metal = f.metal;
    s.aniso = vec3(1, 0, 0); s.anisoAmt = .35;
    return s;
}
