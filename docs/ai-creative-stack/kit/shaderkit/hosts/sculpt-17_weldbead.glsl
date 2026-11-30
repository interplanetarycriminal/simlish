// Host for sculpt/17_weldbead: a tee joint. weldBead() receives the two plate distances and the seam
// coordinate, and returns the bead, its toes, spatter and the heat tint across both plates.
#define STEPS 150
#define STEP .8
#define AO_SIZE .16
#define KEY_EL 40.
const vec3 BMIN = vec3(-1.20, 0., -.62), BMAX = vec3(1.20, .92, .80);
View view() { return View(vec3(0., .26, .06), -30., 27., 3.7, 29.); }

WeldBeadSpec hostSpec() {
    WeldBeadSpec s = weldBeadSpec();
    s.legA = .135; s.legB = .125; s.toeRadius = .012; s.ripplePitch = .040; s.rippleRelief = .0042; s.rippleLag = .085; s.rippleShape = 1.6;
    s.start = -.90; s.end = .84; s.craterDepth = .016; s.craterLength = .16; s.restartInterval = .86; s.restartHump = .06;
    s.spatterCell = .055; s.spatterSize = .011; s.spatterReach = .10; s.hazWidth = .10; s.undercutDepth = .0012; s.undercutWidth = .006;
    return s;
}
float hostPlate(vec3 p, vec3 c, vec3 b) { return sdBox(p - c, b - .008) - .008; }
vec2 hostParts(vec3 p) { return vec2(hostPlate(p, vec3(0., .08, .10), vec3(1.15, .08, .66)), hostPlate(p, vec3(0., .50, -.10), vec3(1.10, .40, .075))); }
WeldBead hostWeld(vec3 p, out vec2 ab) {
    ab = hostParts(p);
    vec2 q = vec2(p.y - .16, p.z + .025);                     // the faces that meet at the seam
    WeldBead w = weldBead(q.y, q.x, p.x, hostSpec());
    return w;
}
float map(vec3 p) {
    vec2 ab = hostParts(p);
    float d = min(ab.x, ab.y);
    float near = max(max(abs(p.x) - 1.02, abs(p.y - .25) - .26), abs(p.z - .11) - .30);
    if (near > .10) return d;
    vec2 t;
    WeldBead w = hostWeld(p, t);
    float inside = max(max(abs(p.x) - 1.02, p.y - .45), p.z - .38);       // keep the seam terms on the front side
    float bead = max(w.d, inside);
    if (p.z < -.02 || p.y < .155) return d;
    return min(d, bead);
}
vec3 hostTemper(float t) {                                                // oxide color against peak temperature
    vec3 straw = st_rgb(196., 158., 74.), purple = st_rgb(104., 62., 112.), blue = st_rgb(60., 92., 150.), gray = st_rgb(96., 98., 102.);
    vec3 c = mix(vec3(1), straw, smoothstep(.10, .30, t));
    c = mix(c, purple, smoothstep(.30, .46, t));
    c = mix(c, blue, smoothstep(.46, .62, t));
    return mix(c, gray, smoothstep(.66, .86, t));
}
Surf look(vec3 p, vec3 n, vec3 v) {
    vec2 ab;
    WeldBead w = hostWeld(p, ab);
    float front = step(-.03, p.z) * step(.15, p.y);
    float bead = w.bead * front;
    float grain = fbm(p * vec3(6., 60., 60.)), mill = fbm(p * 3.5);
    vec3 steel = mix(vec3(.20, .205, .215), vec3(.30, .305, .31), mill) * (.88 + .2 * grain);
    vec3 c = mix(steel, steel * hostTemper(w.haz) * 1.5, front * smoothstep(.06, .2, w.haz));
    c = mix(c, vec3(.62, .60, .56) * mix(.72, 1., smoothstep(0., .35, min(w.ripple, 1. - w.ripple))) * (.95 + .08 * w.run), bead);
    c = mix(c, vec3(.35, .34, .33), w.spatter * front * (1. - bead));
    Surf s = surf(c, mix(.55, .36, bead), n);
    s.metal = mix(.75, 1., bead);
    s.occ = 1. - .35 * bead * (1. - smoothstep(0., .3, min(w.ripple, 1. - w.ripple)));
    return s;
}
