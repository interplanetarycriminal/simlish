// Host for materials/07_endgrain: a sawn oak block. One 3D function colors all faces: end grain on top,
// plain-sawn and quarter-sawn sides. The relief of the open vessels is in the field.
#define BAKE
#define STEPS 110
#define STEP .85
#define AO_SIZE .2
#define EPS .0004
const vec3 BMIN = vec3(-.88, 0., -.72), BMAX = vec3(.88, 1.06, .72);
View view() { return View(vec3(0., .46, 0.), 36., 30., 4.5, 25.); }
const float HK = .42;                             // wood units per unit

WoodEndgrainSpec hostSpec() {
    WoodEndgrainSpec s = woodEndgrainSpec();
    s.ringPitch = .062; s.ringVar = .55; s.vesselRadius = .0034; s.earlyWidth = .015; s.broadWidth = .007; s.broadSpacing = .022; s.broadHeight = .11; s.poreDepth = .0016; s.flameSpacing = .014; s.lateVessel = .0010; s.raySpacing = .006; s.rayWidth = .0006;
    return s;
}
vec3 hostWood(vec3 p) { return vec3(p.x * HK + .23, p.z * HK + .31, p.y * HK); }      // stem axis is world y
vec3 hostDir(vec3 d) { return vec3(d.x, d.z, d.y); }
float bakeHeight(vec2 x) { return woodEndgrainHeight(hostWood(vec3(x.x, .98, x.y)), .0006, hostSpec()) / HK; }
vec3 bakeColor(vec2 x) { return st_lin(woodEndgrainLook(woodEndgrainVolume(hostWood(vec3(x.x, .98, x.y)), .0006, hostSpec()), vec3(0, 0, 1)).albedo); }
float map(vec3 p) {
    float d = sdBox(p - vec3(0., .50, 0.), vec3(.82, .48, .66) - .014) - .014;
    WoodEndgrainSpec s = hostSpec();
    float m = woodEndgrainReliefMax(s) / HK;
    if (d > .03) return d - m;
    float L = woodEndgrainReliefLip(s);
    return max((d - woodEndgrainHeight(hostWood(p), .0008, s) / HK) / sqrt(1. + min(L * L, 4.)), d - m);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    vec3 w = hostWood(p), flat_ = normalize(sign(p - vec3(0., .5, 0.)) * step(abs(abs(p - vec3(0., .5, 0.)) - vec3(.82, .48, .66)), vec3(.02)) + 1e-4);
    Endgrain e = woodEndgrainVolume(w, .0009, hostSpec());
    WoodEndgrainLook k = woodEndgrainLook(e, hostDir(flat_));
    Surf s = surf(st_lin(k.albedo), k.rough, n);
    s.emit = st_lin(k.albedo) * ST_KEY * .20 * woodEndgrainSheen(e, hostDir(n), hostDir(st_keyDir()), hostDir(v));
    s.occ = 1. - .2 * e.pore; s.coat = .12; s.coatRough = .45;
    return s;
}
