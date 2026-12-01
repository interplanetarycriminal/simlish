// Host for materials/20_gills: a field mushroom tipped up to show its underside. mushroomGills() returns cap,
// lamellae, stem and ring; mushroomGillsTranslucency() lets light through the plates.
#define STEPS 170
#define STEP .8
#define EPS .0004
#define AO_SIZE .05
#define KEY_EL 30.
#define KEY_AZ -30.
const vec3 BMIN = vec3(-1.05, 0., -.95), BMAX = vec3(1.05, 1.86, 1.15);
View view() { return View(vec3(.02, .84, .05), 16., 4., 5.2, 25.); }

MushroomGillsSpec hostSpec() { MushroomGillsSpec s = mushroomGillsSpec(); s.stemBend = -.10; s.stemLength = 1.40; s.arch = .22; s.ringPos = .34; s.freeGap = .04; s.depth = .20; return s; }
vec3 hostQ(vec3 p) {
    p -= vec3(.06, 1.08, .10);
    p.xy = rot2(-.16) * p.xy;
    p.yz = rot2(.62) * p.yz;
    return p;
}
MushroomGills hostM(vec3 p) { return mushroomGills(hostQ(p), vec2(.82, .22), 84., 1., hostSpec()); }
float map(vec3 p) { return max(hostM(p).d, -p.y); }
Surf look(vec3 p, vec3 n, vec3 v) {
    MushroomGills m = hostM(p);
    float f = vnoise(p * 40.), g = fbm(p * 5.);
    vec3 cap = mix(st_rgb(206., 188., 160.), st_rgb(232., 220., 200.), g) * (.95 + .06 * f);
    vec3 gill = mix(st_rgb(150., 96., 84.), st_rgb(188., 132., 116.), m.id) * mix(.72, 1.05, m.edge);
    vec3 stem = mix(st_rgb(214., 202., 180.), st_rgb(238., 230., 214.), fbm(vec3(m.stemP.xz * 22., m.stemP.y * 2.)));
    vec3 c = m.part < .5 ? mix(mix(gill, st_rgb(214., 186., 168.), .35), cap, m.cuticle) : m.part < 1.5 ? gill : stem;
    Surf s = surf(c, .74, n);
    vec3 L = st_keyDir();
    vec3 tn = hostQ(p + L) - hostQ(p);
    s.emit = m.part > .5 && m.part < 1.5 ? mushroomGillsTranslucency(m.thickness, abs(dot(tn, m.tangent)), .010, vec3(.80, .46, .34)) * ST_KEY * .20 : vec3(0);
    s.wrap = .25; s.sss = vec3(.35, .24, .18); s.spec = .7;
    return s;
}
