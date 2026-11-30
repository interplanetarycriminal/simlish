// Host for sculpt/13_chiseledge: three dressed ashlar blocks from chiselBox(), spalled arrises, drafted
// margins and claw tooling included. Fresh breaks are paler than the dressed faces.
#define STEPS 170
#define STEP .85
#define AO_SIZE .22
const vec3 BMIN = vec3(-1.52, 0., -.72), BMAX = vec3(1.52, 1.34, .82);
View view() { return View(vec3(.03, .52, .04), -30., 21., 5.3, 28.); }

ChiselEdgeSpec hostEdge(float seed) {
    ChiselEdgeSpec e = chiselEdgeSpec();
    e.flake = .075; e.flakeLen = .26; e.flakeCover = .5; e.chip = .03; e.chipSize = .14; e.corner = .07; e.seed = seed; e.bed = .25; e.arris = .006;
    return e;
}
ChiselFaceSpec hostFace(float seed) {
    ChiselFaceSpec f = chiselFaceSpec();
    f.draft = .075; f.recess = .010; f.pitch = .017; f.tooth = .0026; f.stroke = .13; f.pock = .006; f.claw = .7; f.seed = seed; f.flaw = .1;
    return f;
}
vec3 hostPlace(int i, vec3 p, out vec3 b) {
    if (i == 0) { b = vec3(.74, .33, .56); p -= vec3(-.76, .33, .06); p.xz = rot2(.02) * p.xz; return p; }
    if (i == 1) { b = vec3(.70, .33, .58); p -= vec3(.75, .33, .05); p.xz = rot2(-.03) * p.xz; return p; }
    b = vec3(.66, .31, .54); p -= vec3(-.05, .975, -.02); p.xz = rot2(.09) * p.xz; return p;
}
float hostOne(vec3 q, vec3 b, float seed) {
    vec3 o = abs(q) - b;
    float box = length(max(o, 0.));
    if (box > .12) return box;
    return max(chiselBox(q, b, hostEdge(seed), hostFace(seed)).d, box);
}
float map(vec3 p) {
    float d = 1e3;
    for (int i = 0; i < 3; i++) { vec3 b, q = hostPlace(i, p, b); d = min(d, hostOne(q, b, float(i) * 3.1 + 1.)); }
    return d;
}
Surf look(vec3 p, vec3 n, vec3 v) {
    Chisel r = Chisel(1e3, 0., 0., 0., 0., 0., 0., 0., 0.);
    vec3 Q = p; float id = 0.;
    for (int i = 0; i < 3; i++) {
        vec3 b, q = hostPlace(i, p, b);
        Chisel c = chiselBox(q, b, hostEdge(float(i) * 3.1 + 1.), hostFace(float(i) * 3.1 + 1.));
        if (c.d < r.d) { r = c; Q = q; id = float(i); }
    }
    float g = fbm(Q * 3. + id * 5.), f = vnoise(Q * 80.);
    vec3 c = mix(st_rgb(158., 148., 126.), st_rgb(188., 180., 158.), g) * (.95 + .06 * id);
    c *= .90 + .16 * f;
    c = mix(c, st_rgb(120., 108., 88.), .40 * smoothstep(.45, .8, fbm(Q * vec3(5., 1.4, 5.))) * (1. - r.chip));
    c = mix(c, st_rgb(220., 213., 194.) * (.9 + .16 * r.id), r.chip * (.35 + .55 * r.fresh));
    c *= 1. - .40 * r.cavity;
    Surf s = surf(c, .92, n);
    s.occ = 1. - .35 * r.cavity; s.spec = .6;
    return s;
}
