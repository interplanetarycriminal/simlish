// Host for materials/01_feather: one jay-like covert on pale paper. featherVane() is the raymarched vane,
// shaft and quill (no fiber pass); featherVaneSheen() gives the satin highlights.
#define STEPS 200
#define STEP .8
#define EPS .00025
#define AO_SIZE .06
#define FIELD_GAIN 1.6
#define KEY_EL 46.
#define FLOOR_ALB vec3(.62, .60, .56)
#define EXPOSURE .85
const vec3 BMIN = vec3(-.52, 0., -1.14), BMAX = vec3(.52, .13, 1.0);
View view() { return View(vec3(.02, .03, -.06), 118., 66., 3.3, 30.); }
const vec2 HSPAN = vec2(.30, .86);
const float HPITCH = .0155;

FeatherVaneSpec hostSpec() { FeatherVaneSpec s = featherVaneSpec(); s.bow = .16; s.barbHeight = .0018; s.footprint = .004; s.seed = 2.; s.splitVary = 1.; return s; }
vec3 hostQ(vec3 p) { return vec3(p.x, p.y - .052, p.z); }
float map(vec3 p) { return featherVane(hostQ(p), HSPAN, HPITCH, .9, hostSpec()).d; }
Surf look(vec3 p, vec3 n, vec3 v) {
    FeatherVane f = featherVane(hostQ(p), HSPAN, HPITCH, .9, hostSpec());
    float t = f.along, bar = .5 + .5 * sin(62. * t + 2.2 * f.across), trail = step(0., f.side);
    vec3 blue = mix(st_rgb(52., 96., 176.), st_rgb(150., 186., 222.), smoothstep(.2, .9, bar));
    blue = mix(blue, st_rgb(16., 20., 32.), smoothstep(.45, .1, bar) * .85);
    vec3 dark = mix(st_rgb(22., 23., 28.), st_rgb(42., 43., 48.), f.ridge);
    vec3 c = mix(blue, dark, trail * smoothstep(.0, .08, f.across));
    c = mix(c, st_rgb(34., 34., 40.), smoothstep(.80, .95, t));
    c = mix(c, st_rgb(120., 116., 112.), (1. - f.zip) * .8);
    c *= mix(.72, 1.06, f.ridge) * (.94 + .10 * hash11(f.barbId * .37));
    c = mix(c, mix(st_rgb(36., 30., 28.), st_rgb(196., 178., 150.), max(f.calamus, smoothstep(.35, .0, t))), f.rachis);
    c = mix(c, st_rgb(206., 190., 166.), f.calamus);
    Surf s = surf(c, .55, n);
    vec2 sh = featherVaneSheen(f, n, st_keyDir(), v);
    s.emit = ST_KEY * (sh.x * vec3(.016, .018, .022) + sh.y * vec3(.008, .010, .013)) * (1. - f.rachis);
    s.aniso = normalize(f.tangent - n * dot(f.tangent, n) + 1e-4); s.anisoAmt = .3; s.spec = .35;
    s.occ = 1. - .35 * f.valley * f.lod;
    return s;
}
