// Host for materials/14_wax: a burning pillar candle. waxRunoff() is the candle, waxRunoffThickness() and
// waxRunoffTransmit() carry the flame through the rim, waxRunoffFlameGlow() is the flame itself.
#define STEPS 130
#define STEP .8
#define AO_SIZE .2
#define KEY_GAIN .16
#define AMBIENT .30
#define ENV_GAIN .35
#define HOST_LIGHT
#define OVERLAY
#define FLOOR_ALB (vec3(.11, .070, .045) * (.7 + .6 * fbm(vec2(p.x * 1.6 + 2., p.z * 22.))))
#define FLOOR_SPEC .9
const vec3 BMIN = vec3(-1.02, 0., -1.02), BMAX = vec3(1.02, 1.52, 1.02);
View view() { return View(vec3(0., .72, 0.), 24., 25., 4.9, 27.); }
const float HR = .44, HH = 1.22, HRUN = .84;

WaxRunoffSpec hostSpec() { WaxRunoffSpec s = waxRunoffSpec(); s.seed = 3.; s.flame = .95; s.rise = .42; s.width = .11; s.thick = .10; s.bead = .17; return s; }
WaxRunoffFlame hostFlame() { return waxRunoffFlameOf(HR, HH, HRUN, hostSpec()); }
float map(vec3 p) { return waxRunoff(p, HR, HH, HRUN, hostSpec()).d; }
vec3 hostLight(vec3 p, vec3 n, vec3 v, Surf s) {
    WaxRunoffFlame f = hostFlame();
    vec3 d = f.light - p;
    float r2 = dot(d, d), r = sqrt(r2);
    vec3 l = d / r;
    float sh = 1., t = .02;
    for (int i = 0; i < 14 && t < r - .05; i++) {
        float h = waxRunoffSolid(p + n * .01 + l * t, HR, HH, HRUN, hostSpec());
        sh = min(sh, 7. * h / t); if (sh < .01) break;
        t += clamp(h, .03, .25);
    }
    sh = clamp(sh, 0., 1.);
    vec3 e = vec3(1., .56, .20) * .95 / (r2 + .05);
    vec3 c = s.alb / 3.14159 * max(dot(n, l), 0.) * sh * e;
    vec3 h = normalize(l + v);
    return c + e * sh * max(dot(n, l), 0.) * .04 * min(st_ggx(max(dot(n, h), 0.), max(s.rough * s.rough, .02)), 12.);
}
vec3 hostOverlay(vec3 ro, vec3 rd, float t) {
    WaxRunoffFlame f = hostFlame();
    vec3 c = waxRunoffFlameGlow(ro, rd, t, f);
    vec3 m = f.light - ro;
    float b = length(m - rd * dot(m, rd));
    return c + vec3(1., .50, .18) * .020 / (.02 + b * b) * step(dot(m, rd), t + .4);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    WaxRunoffSpec sp = hostSpec();
    WaxRunoff w = waxRunoff(p, HR, HH, HRUN, sp);
    WaxRunoffFlame f = hostFlame();
    if (w.wick > .5) { Surf s = surf(vec3(.02, .018, .016), .9, n); s.emit = vec3(1.2, .25, .04) * smoothstep(.75, 1., w.wickT); return s; }
    vec3 wax = mix(vec3(.86, .77, .60), vec3(.92, .85, .70), w.age);
    Surf s = surf(wax, mix(.42, .06, w.pool), n);
    vec3 d = f.light - p;
    float r = length(d);
    float len = waxRunoffThickness(p - n * .006, d / r, r, HR, HH, HRUN, sp);
    s.emit = vec3(1., .55, .20) * waxRunoffTransmit(len, HR, sp) * (.30 / (r * r + .06));
    float below = max(f.light.y - p.y, 0.);
    s.emit += vec3(1., .38, .12) * .26 * exp(-below * 4.6) * (1. - w.pool);
    s.coat = mix(.35, 1., w.pool); s.coatRough = mix(.22, .04, w.pool);
    s.wrap = .4; s.sss = vec3(.7, .45, .25);
    return s;
}
