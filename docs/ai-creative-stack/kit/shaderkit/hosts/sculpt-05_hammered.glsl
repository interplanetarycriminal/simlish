// Host for sculpt/05_hammered: a raised copper vessel. hammered() is sampled by direction from the center of
// the body and displaces the wall along its normal; the foot, neck and lip stay smooth.
#define FIELD_GAIN 1.2
#define STEPS 150
#define AO_SIZE .2
const vec3 BMIN = vec3(-.95, 0., -.95), BMAX = vec3(.95, 1.95, .95);
View view() { return View(vec3(0., .88, 0.), 20., 16., 5.6, 26.); }
const vec3 HC = vec3(0., .82, 0.);
const float HA = .016;

HammeredSpec hostSpec() {
    HammeredSpec s = hammeredSpec();
    s.spacing = .13; s.face = .72; s.depthVar = .45; s.latMin = -1.02; s.latMax = .86; s.fade = .12; s.ridge = .12;
    return s;
}
float hostBody(vec3 p) {
    float r = length(p.xz), up = smoothstep(1.50, 1.86, p.y);
    vec3 q = (p - HC) / vec3(1., .94, 1.);
    float body = (length(q) - .80) * .95;
    float foot = max(r - .37, abs(p.y - .06) - .06);
    float neck = max(abs(r - (.335 + .16 * up * up)) - .022, abs(p.y - 1.66) - .2);
    float lip = length(vec2(r - .50, p.y - 1.86)) - .030;
    float d = smin(body, neck, .16);
    d = max(d, -max(r - .31, 1.2 - p.y));
    d = smin(d, foot, .10);
    return smin(d, lip, .03);
}
Hammered hostHam(vec3 p) { return hammered(normalize(p - HC), hostSpec()); }
float map(vec3 p) {
    float d = hostBody(p);
    if (d > .08) return d - HA * .3;
    Hammered r = hostHam(p);
    float m = smoothstep(.10, .24, p.y) * (1. - smoothstep(1.36, 1.50, p.y));
    float L = HA * hammeredSlope(hostSpec()) / .75;
    return max((d - HA * r.h * m) / sqrt(1. + min(L * L, .6)), d - HA * .3);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    Hammered r = hostHam(p);
    float inside = step(length(p.xz), .30) * step(1.2, p.y);
    float pat = fbm(p * 3.2);
    vec3 cu = mix(vec3(.90, .46, .30), vec3(.74, .33, .20), smoothstep(.35, .75, pat));
    cu = mix(cu, vec3(.33, .15, .10), .35 * smoothstep(.45, .8, fbm(p * 5. + 7.)) + .5 * inside);
    Surf s = surf(cu, mix(.20, .30, pat) + .04 * r.id, n);
    s.metal = 1.; s.occ = 1. - .25 * r.edge * r.struck;
    return s;
}
