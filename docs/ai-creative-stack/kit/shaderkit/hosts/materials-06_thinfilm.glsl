// Host for materials/06_thinfilm: three bubbles that share walls on a dark wet tray, and one alone. The
// crossings of soapFilmCrossings() are composited front to back with the film colors of the module.
#define STEPS 70
#define OWN_SHADE
#define SHADOW_AMOUNT .06
#define AO_AMOUNT .25
#define KEY_EL 52.
#define FLOOR_ALB vec3(.022, .023, .026)
#define FLOOR_SPEC .25
#define EXPOSURE 1.25
const vec3 BMIN = vec3(-1.35, 0., -.95), BMAX = vec3(1.55, 1.18, 1.05);
View view() { return View(vec3(.08, .40, 0.), 18., 19., 4.7, 27.); }

void hostBubbles(out vec4 b[SOAPFILM_MAX]) {
    for (int i = 0; i < SOAPFILM_MAX; i++) b[i] = vec4(0., -9., 0., .01);
    b[0] = vec4(-.22, 0., 0., .84);
    b[1] = vec4(soapFilmPlateauPlace(b[0], .56, vec3(1., 0., .34)), .56);
    b[2] = vec4(soapFilmPlateauThird(b[0], b[1], .40, vec3(.1, 0., 1.)), .40);
    b[3] = vec4(-1.02, 0., .62, .26);
}
SoapFilmSpec hostSpec() { SoapFilmSpec s = soapFilmSpec(); s.swirl = 1.3; s.striation = .35; s.seed = 2.; s.blackCap = .06; return s; }
float map(vec3 p) {
    vec4 b[SOAPFILM_MAX]; hostBubbles(b);
    float d = 1e3;
    for (int i = 0; i < 4; i++) d = min(d, length(p - b[i].xyz) - b[i].w);
    return d;
}
vec3 hostShade(vec3 ro, vec3 rd, float t) {
    vec4 b[SOAPFILM_MAX]; hostBubbles(b);
    SoapFilmSpec s = hostSpec();
    float ht[SOAPFILM_HITS]; ivec2 id[SOAPFILM_HITS];
    float tf = rd.y < -1e-4 ? -ro.y / rd.y : 1e3;
    int n = soapFilmCrossings(ro, rd, 0., tf, b, 4, s, ht, id);
    vec3 col = vec3(0), tr = vec3(1);
    for (int i = 0; i < SOAPFILM_HITS; i++) {
        if (i >= n) break;
        vec3 x = ro + rd * ht[i];
        SoapFilm f = soapFilmClusterFilm(x, id[i], b, 4, 640., s);
        vec3 m = f.normal * -sign(dot(f.normal, rd));
        float ci = clamp(-dot(m, rd), 1e-3, 1.);
        vec3 R, T;
        soapFilmInterface(f, ci, s, R, T);
        vec3 r = reflect(rd, m);
        vec3 env = st_env(r, .02) * 1.9 + vec3(.05);
        vec3 h = normalize(st_keyDir() - rd);
        env += ST_KEY * min(st_ggx(max(dot(m, h), 0.), .006) * .02, 18.);
        col += tr * R * env;
        tr *= T;
    }
    vec3 back = st_world(ro, rd);
    if (tf < 1e2) {
        vec3 x = ro + rd * tf;
        back += vec3(.05) * soapFilmClusterCaustic(x, st_keyDir(), b, 4, 640., s) * max(st_keyDir().y, 0.);
    }
    return col + tr * back;
}
