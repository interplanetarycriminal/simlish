// Host for sculpt/18_peellayer: an old steel drum. The exposure mask follows rims and hoops; peelLayer()
// lifts, crazes and drops the two coats, and peelLayerStain() runs rust below the bare areas.
#define STEPS 130
#define STEP .85
#define AO_SIZE .18
const vec3 BMIN = vec3(-.78, 0., -.78), BMAX = vec3(.78, 1.98, .78);
View view() { return View(vec3(0., .95, 0.), 24., 14., 5.4, 27.); }

PeelLayerSpec hostSpec() {
    PeelLayerSpec s = peelLayerSpec();
    s.scale = 3.0; s.amount = .44; s.exposure = .42; s.band = .10; s.primer = .006; s.topcoat = .005; s.curl = .012; s.curlWidth = .06; s.blisterSize = .04; s.crack = .06; s.pit = .005;
    s.seed = 2.;
    return s;
}
float hostHoop(float y) { return exp(-pow((y - .66) / .05, 2.)) + exp(-pow((y - 1.26) / .05, 2.)); }
float hostDrum(vec3 p) {
    float r = length(p.xz);
    float side = r - .66 - .035 * hostHoop(p.y);
    float d = smax(side * .93, abs(p.y - .94) - .93, .02);
    float rim = length(vec2(r - .66, abs(p.y - .94) - .93)) - .032;
    d = max(d, -max(r - .60, 1.83 - p.y));
    return min(d, rim);
}
float hostExpo(vec3 p) {
    float rim = exp(-pow((abs(p.y - .94) - .93) / .13, 2.));
    return clamp(.95 * rim + .55 * hostHoop(p.y), 0., 1.);
}
PeelLayer hostPeel(vec3 p) { return peelLayer(hostDrum(p), p, hostExpo(p), hostSpec()); }
float map(vec3 p) {
    float d = hostDrum(p);
    if (d > .07) return d - .025;
    return max(hostPeel(p).d, d - .025);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    PeelLayer r = hostPeel(p);
    float f = vnoise(p * 60.), g = fbm(p * 6.);
    vec3 rust = mix(st_rgb(74., 34., 20.), st_rgb(152., 78., 38.), g) * (.75 + .5 * f);
    rust = mix(rust, st_rgb(48., 26., 18.), .6 * r.pit);
    vec3 primer = mix(st_rgb(152., 88., 60.), st_rgb(170., 108., 80.), f);
    vec3 top = mix(st_rgb(8., 98., 100.), st_rgb(26., 130., 124.), fbm(p * 2.)) * (.92 + .10 * f);
    vec3 c = r.coat < .5 ? rust : r.coat < 1.5 ? primer : top;
    vec3 hi = vec3(hostExpo(p + vec3(0, .07, 0)), hostExpo(p + vec3(0, .14, 0)), hostExpo(p + vec3(0, .22, 0)));
    float stain = peelLayerStain(p, vec3(0, 1, 0), .22, hi, hostSpec());
    c = mix(c, st_rgb(128., 64., 30.), .75 * stain * step(.5, r.coat));
    c = mix(c, st_rgb(146., 84., 44.), .45 * r.creep * step(1.5, r.coat));
    c *= 1. - .6 * r.crack;
    Surf s = surf(c, r.coat < .5 ? .92 : r.coat < 1.5 ? .7 : .38, n);
    s.coat = r.coat > 1.5 ? .5 * (1. - stain) : 0.; s.coatRough = .25;
    s.occ = 1. - .3 * r.crack - .25 * r.pit;
    return s;
}
