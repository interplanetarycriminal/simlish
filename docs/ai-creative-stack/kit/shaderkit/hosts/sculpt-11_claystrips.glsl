// Host for sculpt/11_claystrips: a head study built up in strips. The flow follows the form (down the face,
// around the neck); clayStrips() is the only relief on a plain armature of ellipsoids.
#define FIELD_GAIN 1.4
#define STEPS 110
#define STEP .85
#define AO_SIZE .24
const vec3 BMIN = vec3(-1.12, 0., -.72), BMAX = vec3(1.12, 2.06, .78);
View view() { return View(vec3(0., 1.10, 0.), 28., 8., 5.0, 27.); }
const float HF = 5.0, HA = .0135;

float hostEll(vec3 p, vec3 c, vec3 r) { vec3 q = (p - c) / r; float k = length(q); return (k - 1.) * min(r.x, min(r.y, r.z)); }
float hostForm(vec3 p) {
    vec3 m = vec3(abs(p.x), p.yz);
    float d = hostEll(p, vec3(0., 1.56, -.02), vec3(.35, .46, .43));              // skull
    d = smin(d, hostEll(p, vec3(0., 1.36, .14), vec3(.25, .34, .30)), .16);       // face and jaw
    d = smin(d, hostEll(p, vec3(0., 1.46, .44), vec3(.070, .16, .10)), .10);      // nose
    d = smin(d, hostEll(p, vec3(0., 1.60, .38), vec3(.22, .055, .07)), .08);      // brow
    d = smax(d, -hostEll(m, vec3(.145, 1.49, .48), vec3(.095, .07, .10)), .07);   // sockets
    d = smin(d, hostEll(p, vec3(0., 1.255, .37), vec3(.12, .045, .08)), .06);     // lips
    d = smin(d, hostEll(p, vec3(0., 1.10, .34), vec3(.11, .08, .09)), .08);       // chin
    d = smin(d, hostEll(m, vec3(.335, 1.44, -.04), vec3(.05, .11, .08)), .05);     // ears
    float neck = length((p.xz - vec2(0., -.05 - .12 * (1.2 - p.y)))) - .20 - .10 * smoothstep(1.0, .55, p.y);
    neck = max(neck, abs(p.y - .85) - .45);
    d = smin(d, neck, .14);
    d = smin(d, hostEll(m, vec3(.34, .42, -.06), vec3(.52, .34, .34)), .22);      // shoulders
    d = smin(d, hostEll(p, vec3(0., .34, .02), vec3(.56, .50, .40)), .15);
    return smax(smax(d, .06 - p.y, .06), length(p.xz) - .78, .10);
}
vec3 hostN(vec3 p) {
    const vec2 k = vec2(1, -1); const float e = .02;
    return normalize(k.xyy * hostForm(p + k.xyy * e) + k.yyx * hostForm(p + k.yyx * e) + k.yxy * hostForm(p + k.yxy * e) + k.xxx * hostForm(p + k.xxx * e));
}
ClayStripsSpec hostSpec() { ClayStripsSpec s = clayStripsSpec(); s.perCell = 5; s.width = .5; s.rake = .05; s.crumbs = .05; s.bead = .12; return s; }
ClayStrips hostClay(vec3 p) {
    vec3 n = hostN(p);
    vec3 f = cross(n, vec3(.30, 1., .12)) + vec3(.04, 0., .06);               // around the form, slightly rising
    f = normalize(f - n * dot(f, n) + vec3(1e-4));
    return clayStrips(p * HF, f, n, hostSpec());
}
float map(vec3 p) {
    float d = hostForm(p);
    if (d > .16) return d - HA * 2.8;
    ClayStrips r = hostClay(p);
    return max((d - HA * r.h) / 1.5, d - HA * 2.8);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    ClayStrips r = hostClay(p);
    vec3 c = mix(st_rgb(158., 112., 88.), st_rgb(190., 144., 116.), .35 + .45 * r.id + .2 * vnoise(p * 30.));
    c *= 1. - .28 * r.edge * r.cover;
    Surf s = surf(c, .68, n);
    s.wrap = .25; s.sss = vec3(.30, .12, .07); s.occ = 1. - .22 * r.edge; s.coat = .12; s.coatRough = .42;
    return s;
}
