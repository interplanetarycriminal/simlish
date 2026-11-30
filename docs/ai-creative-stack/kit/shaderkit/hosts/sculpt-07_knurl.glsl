// Host for sculpt/07_knurl: a turned control knob. The pitch closes on the circumference, so the diamond
// band has no seam; the lands carry the module feed marks.
#define BAKE
#define FIELD_GAIN 1.6
#define STEPS 170
#define AO_SIZE .14
#define STEP .85
const vec3 BMIN = vec3(-.86, 0., -.86), BMAX = vec3(.86, 1.40, .86);
View view() { return View(vec3(0., .64, 0.), 14., 26., 4.6, 25.); }
const float HR = .74, HN = 46.;

KnurlSpec hostSpec() {
    KnurlSpec s = knurlSpec();
    s.pitch = TAU * HR * cos(s.helix) / HN; s.circumference = TAU * HR;
    s.truncation = .18; s.rootRadius = .004; s.edgeRadius = .0022;
    s.bandStart = .16; s.bandEnd = .98; s.runIn = .05; s.reliefWidth = .03; s.reliefDepth = .012; s.feed = .012; s.noseRadius = .03;
    return s;
}
Knurl hostKnurl(vec3 p) { return knurl(vec2(atan(p.z, p.x) * HR, p.y), hostSpec()); }
float bakeHeight(vec2 uv) { KnurlSpec s = hostSpec(); s.bandStart = -9.; s.bandEnd = 9.; s.reliefWidth = 0.; return knurl(uv, s).h; }
vec3 bakeColor(vec2 uv) { return vec3(.56, .57, .58); }
float map(vec3 p) {
    float r = length(p.xz);
    float far = max(r - HR - .06, abs(p.y - .69) - .70);
    if (far > .12) return far;
    float h = 0., L = 1.;
    KnurlSpec s = hostSpec();
    float side = r - HR;
    if (p.y > .06 && p.y < 1.08 && abs(side) < .14) { h = hostKnurl(p).h; L = sqrt(1. + knurlSlope(s) * knurlSlope(s)); }
    float body = max(max((side - h) / L, side - .05), max(.05 - p.y, p.y - 1.06));
    float cap = max(r - .80, abs(p.y - 1.19) - .13);
    cap = max(cap, (r - .80 + p.y - 1.32 + .05) * .7071);
    cap = max(cap, (r - .80 + 1.06 - p.y + .03) * .7071);
    cap = max(cap, -max(r - .60, 1.305 - p.y));
    float base = max(r - .78, abs(p.y - .05) - .05);
    base = max(base, (r - .78 + p.y - .1 + .02) * .7071);
    return min(min(body, cap), base);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    Knurl k = hostKnurl(p);
    float r = length(p.xz), band = step(.14, p.y) * step(p.y, 1.04) * step(r, .79);
    float ring = knurlTurning(n.y > .5 ? r : p.y, .006, .02);
    Surf s = surf(vec3(.58, .59, .60), .23, n);
    s.metal = 1.;
    s.rough = mix(.20, .30, band * k.flank);
    s.alb = mix(s.alb, vec3(.34, .345, .35), band * k.root * .6);
    s.alb *= .94 + .10 * hash11(floor((n.y > .5 ? r : p.y) * 210.));
    s.aniso = normalize(vec3(-p.z, 1e-4, p.x)); s.anisoAmt = band > .5 ? 0. : .75;
    s.occ = 1. - band * .4 * k.root;
    return s;
}
