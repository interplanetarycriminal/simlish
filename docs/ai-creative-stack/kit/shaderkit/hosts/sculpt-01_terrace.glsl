// Host for sculpt/01_terrace: a cut block of hillside, terraced by terrace() and marched with
// terraceDistance(). Crop, bank, wet foot and paddy water come from the module masks.
#define BAKE
#define AO_SIZE .18
#define SHADOW_K 14.
#define KEY_EL 34.
#define FIELD_GAIN 1.6
#define STEPS 190
const vec3 BMIN = vec3(-1.6, 0., -1.2), BMAX = vec3(1.6, 1.22, 1.2);
View view() { return View(vec3(0., .36, .12), 22., 35., 5.5, 31.); }

float hostHill(vec2 p) {
    return .50 - .27 * p.y + .13 * sin(1.35 * p.x + .5) + .07 * sin(2.1 * p.x - 1.7 * p.y);
}
TerraceSpec hostSpec() {
    TerraceSpec s = terraceSpec();
    s.steps = 10.; s.breakupScale = 1.5; s.breakup = .55; s.batter = .2; s.rowDepth = .012; s.rows = 12.; s.gullyScale = .8; s.water = .07;
    return s;
}
Terrace hostTerrace(vec2 p) { return terrace(hostHill(p), p, hostSpec()); }
float hostTop(Terrace r) { return r.id > .42 ? max(r.h, r.water) : r.h; }           // some paddies are drained
float bakeHeight(vec2 p) { return hostTop(hostTerrace(p)); }
vec3 hostCrop(Terrace r, vec2 p) {
    float g = fbm(p * 6.), f = vnoise(p * 90.);
    vec3 soil = mix(st_rgb(96., 66., 42.), st_rgb(122., 92., 58.), g);
    vec3 rice = mix(st_rgb(82., 116., 36.), st_rgb(196., 168., 64.), smoothstep(.15, .5, fract(r.id * 5.7)));
    vec3 bank = mix(st_rgb(58., 84., 30.), st_rgb(92., 108., 44.), f);
    vec3 c = mix(soil, rice * (.75 + .5 * f), r.tread * (.45 + .55 * r.rows));
    c = mix(c, bank * (.7 + .5 * g), max(r.riser, r.bund));
    return mix(c, soil * .5, .7 * r.foot * (1. - r.riser));
}
vec3 bakeColor(vec2 p) {
    Terrace r = hostTerrace(p);
    return hostTop(r) > r.h ? st_rgb(104., 124., 130.) : hostCrop(r, p);
}
float map(vec3 p) {
    Terrace r = hostTerrace(p.xz);
    float d = terraceDistance(p.y, hostTop(r), r, .62, hostSpec());
    return max(d, st_box2(p.xz, vec2(1.6, 1.2)));
}
Surf look(vec3 p, vec3 n, vec3 v) {
    if (max(abs(p.x) - 1.597, abs(p.z) - 1.197) > 0.) {              // cut face: bedded soil
        float b = fbm(vec2(p.y * 24. + fbm(p * 2.) * 3., 1.)), g = vnoise(p * 60.);
        return surf(mix(st_rgb(84., 60., 42.), st_rgb(128., 98., 70.), b) * (.8 + .3 * g), .95, n);
    }
    Terrace r = hostTerrace(p.xz);
    if (hostTop(r) > r.h) {
        Surf s = surf(mix(st_rgb(88., 106., 104.), st_rgb(128., 146., 150.), r.id), .06, vec3(0, 1, 0));
        s.spec = 1.; s.coat = 1.; s.coatRough = .04;
        return s;
    }
    Surf s = surf(hostCrop(r, p.xz), .9, n);
    s.occ = 1. - .45 * r.foot; s.sheen = vec3(.05, .07, .03);
    return s;
}
