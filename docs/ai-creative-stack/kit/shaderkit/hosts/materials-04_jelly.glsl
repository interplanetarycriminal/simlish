// Host for materials/04_jelly: a turned-out fluted jelly on a white plate. gelatinMould() is the solid,
// gelatinTrace() the refracted view path, gelatinLight() the colored light on the plate.
#define STEPS 110
#define STEP .86
#define OWN_SHADE
#define OWN_FLOOR
#define KEY_EL 48.
#define KEY_AZ -62.
const vec3 BMIN = vec3(-.86, 0., -.86), BMAX = vec3(.86, 1.0, .86);
View view() { return View(vec3(.06, .36, 0.), 22., 24., 4.4, 27.); }
const vec3 HS = vec3(.66, .80, .06);              // base radius, height, edge radius

GelatinSpec hostSpec() { GelatinSpec s = gelatinSpec(); s.fluteDepth = .13; s.absorb = vec3(.22, 4.2, 6.4); s.scatter = .9; s.filmReach = .02; s.filmThick = .003; return s; }
float map(vec3 p) { return gelatinMould(p + vec3(0., .001, 0.), HS, 12., .13, hostSpec()).d; }
vec3 hostPlate(vec3 p, out float rim) {
    float r = length(p.xz);
    rim = 1. - smoothstep(.012, .018, abs(r - 1.30));
    return mix(vec3(.74, .73, .70), st_rgb(176., 128., 52.), rim);
}
vec3 hostFloor(vec3 ro, vec3 rd, float t) {
    vec3 p = ro + rd * t;
    float r = length(p.xz);
    if (r > 1.46) {
        Surf s = surf(vec3(.10, .066, .045) * (.75 + .5 * fbm(vec2(p.x * 2., p.z * 26.))), .5, vec3(0, 1, 0));
        float sh = smoothstep(1.44, 1.62, length(p.xz + st_keyDir().xz * .05));
        return mix(st_light(p, -rd, s, .55 + .45 * sh), vec3(.02), smoothstep(2., 8., r));
    }
    float rim;
    vec3 alb = hostPlate(p, rim), L = st_keyDir();
    vec3 n = normalize(vec3(p.x, 1., p.z) * vec3(-1., 1., -1.) * vec3(.16 * smoothstep(.95, 1.4, r), 1., .16 * smoothstep(.95, 1.4, r)));
    vec3 lit = gelatinLight(p + vec3(0., .002, 0.), L, .55, HS, 12., .13, hostSpec());
    vec3 c = alb * (ST_KEY / 3.14159265 * max(dot(n, L), 0.) * lit + vec3(.36, .37, .40) * st_ao(p, n, .5));
    vec3 h = reflect(rd, n);
    return c + (.04 + .96 * pow(1. - max(dot(n, -rd), 0.), 5.)) * st_env(h, .12) * .8;
}
vec3 hostShade(vec3 ro, vec3 rd, float t) {
    GelatinSpec s = hostSpec();
    vec3 p = ro + rd * t, n = gelatinNormal(p, HS, 12., .13, s), L = st_keyDir();
    if (dot(n, rd) > 0.) n = normalize(n - 1.02 * dot(n, rd) * rd);
    float F = gelatinFresnel(max(-dot(n, rd), 0.), 1., s.ior);
    vec3 refl = st_env(reflect(rd, n), .03) * F * 1.35;
    vec3 hv = normalize(L - rd);
    refl += ST_KEY * F * min(st_ggx(max(dot(n, hv), 0.), .012) * .05, 14.);
    vec3 dir = refract(rd, n, 1. / s.ior);
    GelatinPath g = gelatinTrace(p - n * .003, dir, HS, 12., .13, s);
    vec3 back;
    float tf = g.dir.y < -1e-3 ? -g.exitP.y / g.dir.y : -1.;
    if (tf > 0.) back = hostFloor(g.exitP, g.dir, tf); else back = st_env(g.dir, .06);
    vec3 c = back * gelatinBeer(g.len, s) * g.weight;
    c += gelatinGlow(p - n * .003, dir, g.len1, L, HS, 12., .13, s) * ST_KEY * 1.2;
    return mix(c, vec3(0), F) + refl;
}
