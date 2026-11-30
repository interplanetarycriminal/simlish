// Host for sculpt/06_scales: a coiled body. The tube is closed with whole scales (`columns`), the tail end
// thins with the conformal size gradient of scales(), and the banding is drawn per scale from its anchor.
#define BAKE
#define FIELD_GAIN 3.
#define STEPS 130
#define AO_SIZE .22
const vec3 BMIN = vec3(-1.35, 0., -1.35), BMAX = vec3(1.35, .62, 1.35);
View view() { return View(vec3(0., .17, .05), 28., 33., 4.5, 30.); }
const float HR = 1.02, HT = .27, HN = 34., HROW = 1.7 * 1.24 * .55;          // ring radius, tube radius, scales around

ScalesSpec hostSpec() {
    ScalesSpec s = scalesSpec();
    s.columns = HN; s.rise = .085; s.dome = .05; s.keel = .05; s.aspect = 1.7; s.raised = .2;
    return s;
}
vec2 hostUV(vec3 p, out float a, out float b) {
    a = atan(p.x, -p.z);
    vec2 q = vec2(length(p.xz) - HR, p.y - HT);
    b = atan(q.y, q.x);
    return vec2(HN * b / TAU, a / TAU * 110. * HROW);                  // whole rows around the ring
}
float bakeHeight(vec2 uv) { return scales(uv * 8., hostSpec()).h / 8.; }
vec3 hostHide(vec2 cell, vec2 local, float ov) {
    vec2 u = cell / vec2(HN, 22.);
    float zig = abs(fract(u.x * 2. + .25) - .5) * 2., band = fract(u.y + .22 * zig);
    float k = smoothstep(.30, .36, band) - smoothstep(.62, .68, band);
    float e = smoothstep(.24, .30, band) - smoothstep(.68, .74, band);
    vec3 c = st_rgb(198., 178., 136.);
    c = mix(c, st_rgb(44., 34., 26.), e);
    c = mix(c, st_rgb(128., 92., 56.), k);
    c *= .86 + .28 * hash12(cell);
    return c * mix(1., .78, smoothstep(.5, 1., local.y)) * (1. - .45 * ov);
}
vec3 bakeColor(vec2 uv) { Scales r = scales(uv * 8., hostSpec()); return hostHide(r.cell, r.local, r.overlap); }
float map(vec3 p) {
    vec2 q = vec2(length(p.xz) - HR, p.y - HT);
    float d = length(q) - HT;
    float a, b, A = TAU * HT / HN, hi = A * .20;
    if (d > .10) return d - hi;
    Scales r = scales(hostUV(p, a, b), hostSpec());
    vec2 bd = scalesBound(hostSpec());
    float m = smoothstep(-1.35, -.7, sin(b));
    return max((d + A * .06 - A * r.h * m) / sqrt(1. + bd.y * bd.y * 1.7), d - hi);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    float a, b;
    Scales r = scales(hostUV(p, a, b), hostSpec());
    vec3 c = mix(st_rgb(214., 200., 166.), hostHide(r.cell, r.local, r.overlap), smoothstep(-.95, -.45, sin(b)));
    Surf s = surf(c, .42 + .12 * hash12(r.cell + 3.), n);
    s.occ = 1. - .5 * r.overlap; s.coat = .35; s.coatRough = .22;
    return s;
}
