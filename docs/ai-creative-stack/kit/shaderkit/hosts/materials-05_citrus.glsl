// Host for materials/05_citrus: half a grapefruit, cut face up, and a whole one behind it. citrusCut() and
// citrusLook() make the face, citrusPeel() the skin of both.
#define BAKE
#define STEPS 130
#define STEP .8
#define AO_SIZE .25
#define FIELD_GAIN 1.4
const vec3 BMIN = vec3(-1.02, 0., -2.32), BMAX = vec3(2.48, 1.74, 1.02);
View view() { return View(vec3(.22, .44, -.06), -8., 40., 4.4, 29.); }
const vec3 HC = vec3(0., .60, 0.), HB = vec3(1.52, .80, -1.36);
const float HR = .92;

CitrusSpec hostSpec() { CitrusSpec s = citrusSpec(); s.seeds = .3; s.vesicleRelief = .003; s.albedo = .062; s.poreDepth = .0022; return s; }
CitrusCut hostCut(vec2 x) { return citrusCut(x, HR, 11., 3., hostSpec()); }
float bakeHeight(vec2 x) { return hostCut(x).h; }
vec3 bakeColor(vec2 x) { return st_lin(citrusLook(hostCut(x), vec3(.90, .26, .20), vec3(.95, .68, .28)).albedo); }
float hostPeelD(vec3 q, float seed) {
    float l = length(q);
    float R = HR * mix(1., citrusOutline(q.xz / max(l, 1e-3), seed, hostSpec()), .9);
    float d = l - R;
    if (d < .05) d -= citrusPeel(q, HR, seed, hostSpec()).x;
    return d * .88;
}
float map(vec3 p) {
    vec3 q = p - HC;
    float L = sqrt(1. + citrusReliefLip(hostSpec()) * citrusReliefLip(hostSpec()));
    float cut = q.y > .06 ? q.y - .02 : (q.y - hostCut(q.xz).h) / L;
    float a = max(hostPeelD(q, 3.), cut);
    return min(a, hostPeelD(p - HB, 8.));
}
Surf look(vec3 p, vec3 n, vec3 v) {
    vec3 q = p - HC;
    vec3 peelC = vec3(.94, .66, .26);
    bool back = length(p - HB) < length(q);
    if (back || q.y < -.02) {
        vec3 c = back ? p - HB : q;
        vec3 k = citrusPeel(c, HR, back ? 8. : 3., hostSpec());
        Surf s = surf(st_lin(mix(peelC, vec3(.93, .46, .26), .55 * k.z)) * (1. - .22 * k.y), .40, n);
        s.coat = .35; s.coatRough = .25; s.wrap = .2; s.sss = vec3(.4, .22, .06);
        return s;
    }
    CitrusCut c = hostCut(q.xz);
    CitrusLook k = citrusLook(c, vec3(.90, .26, .20), peelC);
    Surf s = surf(st_lin(k.albedo), k.rough, n);
    s.wrap = .3; s.sss = st_lin(k.albedo) * .8;
    s.emit = k.glow * .35 + citrusTranslucency(c, vec3(.90, .26, .20), max(dot(n, st_keyDir()), 0.), 1.) * ST_KEY * .22;
    s.coat = .55 * c.vesMask; s.coatRough = .10;
    s.occ = 1. - .4 * c.hole;
    return s;
}
