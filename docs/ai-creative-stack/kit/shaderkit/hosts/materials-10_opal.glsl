// Host for materials/10_opal: a black opal cabochon. opalDomains() returns the play of color at the polished
// surface for this view and light; only the gloss is added here.
#define STEPS 90
#define OWN_SHADE
#define KEY_EL 50.
#define KEY_AZ -35.
#define AO_SIZE .3
const vec3 BMIN = vec3(-1.04, 0., -.78), BMAX = vec3(1.04, .62, .78);
View view() { return View(vec3(0., .24, 0.), 22., 48., 3.7, 29.); }

float map(vec3 p) {
    vec3 r = vec3(1.0, .52, .74), q = (p - vec3(0., .06, 0.)) / r;
    float k = length(q), g = length(q / r);
    float dome = k * (k - 1.) / max(g, 1e-4) * .9;
    float base = max(length(p.xz / vec2(1., .74)) - 1., p.y - .10) * .74;
    return max(smax(dome, -p.y, .05), -p.y);
}
vec3 hostShade(vec3 ro, vec3 rd, float t) {
    vec3 p = ro + rd * t, n = st_normal(p, t), L = st_keyDir(), v = -rd;
    OpalSpec s = opalSpec();
    s.scale = 1.; s.depth = .18; s.layers = 6; s.fire = 1.25; s.width = .16; s.spread = .50; s.coverage = .86; s.broad = .18; s.hueBias = .0; s.seed = 4.;
    s.sun = ST_KEY * st_shadow(p + n * .004, L, 9.); s.sky = vec3(.42, .44, .50);
    vec3 rv = opalRefractView(n, v, s.ior);
    float path = 0.;
    vec3 er = vec3(1.0, .52, .74), o0 = (p - n * .003 - vec3(0., .06, 0.)) / er, d0 = rv / er;        // exit through the dome or the flat base
    float qa = dot(d0, d0), qb = dot(o0, d0), qc = dot(o0, o0) - 1.;
    path = (-qb + sqrt(max(qb * qb - qa * qc, 0.))) / qa;
    if (rv.y < -1e-3) path = min(path, p.y / -rv.y);
    s.path = max(path, .02);
    OpalDomain o = opalDomains(p, n, v, .15, L, s);
    float F = opalFresnel(max(dot(n, v), 0.), s.ior);
    vec3 c = o.color + o.transmit * vec3(.02) + F * st_env(reflect(rd, n), .04);
    vec3 h = normalize(L + v);
    return c + s.sun * F * min(st_ggx(max(dot(n, h), 0.), .008) * .03, 16.);
}
