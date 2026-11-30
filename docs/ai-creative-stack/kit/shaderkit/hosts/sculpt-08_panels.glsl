// Host for sculpt/08_panels: 2.4 m of fuselage skin on a 2.2 m radius. panelsDist() gives real seams,
// fasteners and recesses; panels() gives the paint its masks. One unit is one metre.
#define BAKE
#define STEPS 190
#define AO_SIZE .05
#define KEY_EL 30.
#define KEY_AZ -68.
#define SHADOW_K 40.
#define SHADOW_STEPS 40
const vec3 BMIN = vec3(-1.15, 0., -.78), BMAX = vec3(1.15, .42, .78);
View view() { return View(vec3(-.05, .24, .10), -34., 36., 2.9, 34.); }
const float HR = 2.2;

PanelsSpec hostSpec() {
    PanelsSpec s = panelsSpec();
    s.cellSize = .95; s.maxDepth = 4; s.minSize = .17; s.gapWidth = .006; s.gapDepth = .006; s.edgeWidth = .002;
    s.fastenerRadius = .0046; s.fastenerPitch = .052; s.fastenerInset = .017; s.raiseHeight = .006; s.trayDepth = .012; s.ribHeight = .007; s.ribPitch = .055;
    s.seed = 3.; s.ventPitch = .024; s.ventMax = .26;
    return s;
}
vec3 hostUVY(vec3 p) {
    vec2 q = vec2(p.z, p.y - .36 + HR);
    return vec3(p.x, atan(q.x, q.y) * HR, length(q) - HR);
}
float bakeHeight(vec2 uv) { return panels(uv, hostSpec()).h; }
vec3 hostPaint(Panels r, vec2 uv) {
    vec3 c = st_rgb(158., 164., 170.) * (.93 + .12 * fract(r.id * 7.13));
    if (r.type == PANEL_RAISED) c *= .95;
    if (r.type == PANEL_HATCH) c = mix(c, st_rgb(186., 150., 70.), .55 * r.hatchBand * step(.5, fract((uv.x + uv.y) * 18.)));
    c = mix(c, st_rgb(30., 31., 33.), max(r.gap, .75 * r.cavity * float(r.type == PANEL_VENT)));
    c *= 1. - .30 * fbm(uv * vec2(3., 22.)) * smoothstep(.06, .0, abs(r.seam));
    c = mix(c, vec3(.50, .51, .52), .8 * smoothstep(.45, .95, r.wear * (.55 + .7 * vnoise(uv * 60.))));
    return mix(c, c * .8, r.fastener * (1. - r.rivet) * .6);
}
vec3 bakeColor(vec2 uv) { return hostPaint(panels(uv, hostSpec()), uv); }
float map(vec3 p) {
    vec3 u = hostUVY(p);
    float ends = max(abs(p.x) - 1.12, abs(p.z) - .75);
    float skin = u.z > .03 ? u.z - .012 : panelsDist(u.xy, u.z, hostSpec());
    return max(max(skin, -(u.z + .10)), ends);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    vec3 u = hostUVY(p);
    if (max(abs(p.x) - 1.118, abs(p.z) - .748) > 0.) {
        Surf s = surf(u.z > -.012 ? vec3(.60, .61, .62) : st_rgb(96., 118., 60.) * (.8 + .3 * fbm(p * 20.)), .5, n);
        s.metal = u.z > -.012 ? 1. : 0.;
        return s;
    }
    Panels r = panels(u.xy, hostSpec());
    Surf s = surf(hostPaint(r, u.xy), .36, n);
    float bare = smoothstep(.45, .95, r.wear * (.55 + .7 * vnoise(u.xy * 60.)));
    s.metal = .8 * bare; s.rough = mix(.36, .28, bare); s.coat = .3 * (1. - bare); s.coatRough = .2;
    s.occ = 1. - .6 * r.gap - .4 * r.cavity;
    return s;
}
