// Host for materials/16_rosette: an echeveria in a clay pot. succulentRosette() places and supports every
// leaf; succulentRosetteLook() gives bloom and pigment, succulentRosetteTransmit() the lit margins.
#define STEPS 120
#define STEP .85
#define AO_SIZE .18
#define KEY_EL 48.
const vec3 BMIN = vec3(-1.02, 0., -1.02), BMAX = vec3(1.02, 1.16, 1.02);
View view() { return View(vec3(0., .52, 0.), 20., 40., 4.5, 27.); }
const float HY = .56;

SucculentRosetteSpec hostSpec() { return succulentRosetteSpec(); }
float hostPot(vec3 p) {
    float r = length(p.xz);
    float out_ = r - (.74 + .22 * smoothstep(0., .62, p.y)), in_ = r - (.66 + .22 * smoothstep(0., .62, p.y));
    float wall = max(max(out_, -in_) * .92, abs(p.y - .30) - .30);
    float rim = max(abs(r - .93) - .075, abs(p.y - .56) - .075);
    return smin(wall, rim, .04) - .012;
}
vec2 hostGravel(vec3 p) {
    vec3 v = voronoi2(p.xz * 22., .9);
    float r = length(p.xz);
    float h = .030 * smoothstep(.0, .22, v.x) * (.6 + .6 * v.z);
    return vec2(max((p.y - (HY - .050) - h) * .55, max(r - .84, HY - .12 - p.y)), v.z);
}
float map(vec3 p) {
    float d = min(hostPot(p), hostGravel(p).x);
    vec3 q = p - vec3(0., HY - .012, 0.);
    return min(d, succulentRosette(q, 1.15, .69, 34, hostSpec()).d);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    vec3 q = p - vec3(0., HY - .012, 0.);
    Rosette r = succulentRosette(q, 1.15, .69, 34, hostSpec());
    float dp = hostPot(p);
    vec2 dg = hostGravel(p);
    if (r.d < min(dp, dg.x)) {
        SucculentRosetteLook k = succulentRosetteLook(r, q, hostSpec());
        Surf s = surf(st_lin(clamp(k.albedo, 0., 1.)), k.rough, n);
        vec3 L = st_keyDir();
        s.emit = succulentRosetteTransmit(r, n, L, v, hostSpec()) * ST_KEY * .35 * st_shadow(p + L * .05, L, 8.);
        s.sheen = vec3(.16, .19, .21) * k.bloom; s.wrap = .2; s.sss = vec3(.20, .26, .14);
        return s;
    }
    if (dp < dg.x) {
        vec3 c = mix(st_rgb(168., 92., 62.), st_rgb(198., 122., 88.), fbm(p * 4.)) * (.9 + .14 * vnoise(p * 50.));
        return surf(mix(c, st_rgb(214., 196., 176.), .3 * smoothstep(.55, .75, fbm(p * 2.3 + 4.))), .85, n);
    }
    vec3 g = mix(st_rgb(96., 88., 80.), st_rgb(176., 162., 146.), dg.y);
    return surf(mix(g, st_rgb(96., 62., 46.), step(.8, fract(dg.y * 7.))), .85, n);
}
