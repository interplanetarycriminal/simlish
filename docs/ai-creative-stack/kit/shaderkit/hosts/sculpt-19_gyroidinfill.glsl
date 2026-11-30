// Host for sculpt/19_gyroidinfill: a printed drum with a quarter cut away. gyroidInfillSliced() gets the
// exact in-layer distance and the depths below and above, so walls, skins and infill are real beads.
#define STEPS 220
#define STEP .8
#define AO_SIZE .14
#define SHADOW_STEPS 60
const vec3 BMIN = vec3(-1.06, 0., -1.06), BMAX = vec3(1.06, 1.06, 1.06);
View view() { return View(vec3(0., .46, 0.), 45., 30., 4.9, 27.); }

GyroidInfillSpec hostSpec() {
    GyroidInfillSpec s = gyroidInfillSpec();
    s.layerHeight = .024; s.lineWidth = .048; s.density = .18; s.perimeters = 3; s.skinLayers = 3; s.seamAngle = 2.6; s.relief = .9; s.elephantFoot = .01;
    return s;
}
float hostOutline(vec2 x) { float r = length(x); return max(r - 1., .26 - r); }
GyroidInfill hostPrint(vec3 p) { return gyroidInfillSliced(hostOutline(p.xz), max(.96 - p.y, 0.), max(p.y, 0.), p, hostSpec()); }
float hostCut(vec3 p) { return max(-p.x, -p.z); }                          // negative inside the removed wedge
float map(vec3 p) {
    float hull = max(hostOutline(p.xz), abs(p.y - .48) - .48);
    float wedge = min(p.x, p.z);                                           // positive inside the wedge
    float far = max(hull - .03, wedge);
    if (far > .10) return far;
    return max(max(hostPrint(p).d, wedge), hull - .03);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    GyroidInfill r = hostPrint(p);
    vec3 c = r.part == PRINT_PERIMETER ? st_rgb(232., 116., 34.) : r.part == PRINT_SKIN ? st_rgb(236., 132., 48.) : st_rgb(226., 104., 30.);
    c *= .92 + .14 * r.id;
    bool face = min(p.x, p.z) > -.002;
    if (face) { c *= mix(.55, 1.06, smoothstep(0., .010, r.joint)); c = mix(c, st_rgb(246., 160., 84.), .25); }
    c *= 1. - .18 * r.seam;
    Surf s = surf(c, face ? .55 : .36, n);
    s.wrap = .15; s.sss = vec3(.35, .12, .03);
    s.occ = face ? 1. : mix(.72, 1., sin(3.14159 * clamp(r.phase, 0., 1.)));
    return s;
}
