// Host for materials/02_brocade: a length of silk brocade in soft folds. silkBrocade() is the relief and the
// figure, silkBrocadeLobes() the highlights, with thread directions taken from the folded cloth.
#define BAKE
#define STEPS 150
#define STEP .85
#define EPS .0004
#define AO_SIZE .18
#define KEY_EL 42.
#define KEY_AZ -38.
const vec3 BMIN = vec3(-1.45, 0., -1.08), BMAX = vec3(1.45, .70, 1.08);
View view() { return View(vec3(0., .17, .06), -22., 40., 4.1, 30.); }
const float HREP = .52;

SilkBrocadeSpec hostSpec(float px) { SilkBrocadeSpec s = silkBrocadeSpec(); s.warps = 110.; s.footprint = px; return s; }
float hostBase(vec2 x) {
    float a = .15 * sin(2.1 * x.x + .6 * x.y + .5), b = .05 * sin(4.3 * x.x - 1.3 * x.y + 1.);
    return .30 + a + b + .05 * sin(1.7 * x.y);
}
vec2 hostSlope(vec2 x) {
    const float e = .002;
    return vec2(hostBase(x + vec2(e, 0.)) - hostBase(x - vec2(e, 0.)), hostBase(x + vec2(0., e)) - hostBase(x - vec2(0., e))) / (2. * e);
}
Brocade hostCloth(vec2 x, float px) { return silkBrocade(x, HREP, .0042, hostSpec(px)); }
float bakeHeight(vec2 x) { return hostCloth(x, 0.).h; }
vec3 bakeColor(vec2 x) { Brocade b = hostCloth(x, 0.); return st_lin(silkBrocadeAlbedo(b, hostSpec(0.))); }
float map(vec3 p) {
    float edge = st_box2(p.xz + .012 * vec2(sin(p.z * 31.), sin(p.x * 27.)), vec2(1.38, 1.0));
    float d0 = p.y - hostBase(p.xz);
    if (d0 > .05) return max(d0 * .80 - .02, edge);
    Brocade b = hostCloth(p.xz, .003);
    float top = (d0 - b.h) / sqrt(1.25 + b.lip * b.lip);
    return max(max(max(top, d0 * .80 - .02), -(d0 + .012) * .8), edge);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    SilkBrocadeSpec sp = hostSpec(.003);
    Brocade b = hostCloth(p.xz, .003);
    vec2 g = hostSlope(p.xz);
    vec3 Tu = normalize(vec3(1., g.x, 0.)), Tv = normalize(vec3(0., g.y, 1.)), L = st_keyDir();
    vec3 c = st_lin(silkBrocadeAlbedo(b, sp));
    Surf s = surf(c, .6, n);
    s.spec = .5;
    float sh = st_shadow(p + n * .006, L, 9.);
    s.emit = silkBrocadeLobes(b, sp, Tu, Tv, n, L, v) * ST_KEY * sh * .9;
    s.emit += silkBrocadeLobes(b, sp, Tu, Tv, n, normalize(vec3(-L.x, .9, -L.z)), v) * vec3(.5, .55, .62);
    s.sheen = c * .3; s.occ = .75 + .25 * b.thread;
    return s;
}
