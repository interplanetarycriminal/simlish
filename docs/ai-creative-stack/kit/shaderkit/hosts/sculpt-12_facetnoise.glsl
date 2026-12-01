// Host for sculpt/12_facetnoise: a crumpled sheet of gold foil. The sheet is the piecewise-linear field
// itself; its shading normal is the exact gradient the module returns, so every facet is flat.
#define BAKE
#define FIELD_GAIN 1.2
#define STEPS 150
#define AO_SIZE .18
const vec3 BMIN = vec3(-1.45, 0., -1.1), BMAX = vec3(1.45, .85, 1.1);
View view() { return View(vec3(.02, .24, 0.), 30., 36., 5.2, 27.); }
const float HK = .30;

FacetNoiseSpec hostSpec() {
    FacetNoiseSpec s = facetNoiseSpec();
    s.scale = 1.5; s.octaves = 4; s.gain = .33; s.fold = .10; s.slice = vec3(0, 1, 0); s.seed = 4.;
    return s;
}
float bakeHeight(vec2 x) { return HK * facetNoise(vec3(x.x, 0., x.y), hostSpec()).h; }
vec3 bakeColor(vec2 x) { return vec3(1., .60, .14); }
float hostH(vec2 x) { return .015 + HK * facetNoise(vec3(x.x, 0., x.y), hostSpec()).h; }
float map(vec3 p) {
    vec2 w = p.xz + .015 * vec2(sin(p.z * 9.) + .6 * sin(p.z * 23. + 1.), sin(p.x * 8. + 2.) + .6 * sin(p.x * 21.));
    float edge = st_box2(w, vec2(1.28, .95)) * .7;
    float L = HK * facetNoiseLip(hostSpec());
    float d = (abs(p.y - hostH(p.xz)) - .004) / sqrt(1. + L * L * .45);
    return max(d, edge);
}
#define OWN_NORMAL
vec3 hostNormal(vec3 p, float t) {
    vec3 g = facetNoise(vec3(p.x, 0., p.z), hostSpec()).grad;
    return normalize(vec3(-HK * g.x, 1., -HK * g.z)) * (p.y < hostH(p.xz) ? -1. : 1.);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    FacetNoise f = facetNoise(vec3(p.x, 0., p.z), hostSpec());
    float wear = smoothstep(.012, .0, f.crease) * smoothstep(.4, 1.6, f.sharp);
    Surf s = surf(vec3(1., .60, .14), .30 + .08 * fract(f.id * 3.7) + .18 * wear, n);
    s.metal = 1.;
    return s;
}
