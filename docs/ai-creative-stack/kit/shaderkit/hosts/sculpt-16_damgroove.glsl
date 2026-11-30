// Host for sculpt/16_damgroove: a leather-hard clay roundel. Ring, spiral, star and one long diagonal are
// folded in drawing order through damGroove(), so later lips cut or meet earlier ones.
#define FIELD_GAIN 4.
#define STEPS 150
#define STEP .95
#define AO_SIZE .10
#define KEY_EL 32.
const vec3 BMIN = vec3(-1.24, 0., -1.24), BMAX = vec3(1.24, .36, 1.24);
View view() { return View(vec3(0., .13, .05), 20., 42., 4.6, 29.); }
const float HT = .24;

DamGrooveSpec hostSpec(float seed) { DamGrooveSpec s = damGrooveSpec(); s.seed = seed; s.lip = .28; s.width = .034; s.chatterLen = .0045; return s; }
float hostDisc(vec3 p) {
    float r = length(p.xz);
    float d = smax(r - 1.18, abs(p.y - .12) - .12, .07);
    return smin(d, length(vec2(r - 1.10, p.y - .235)) - .045, .05);
}
DamGroove hostCarve(vec3 p) {
    vec2 x = p.xz;
    DamGroove g = damSurface(hostDisc(p));
    DamGrooveSpec s = hostSpec(1.);
    DamGrooveSpec ring = s; ring.taperIn = .25; ring.taperOut = .25;
    g = damGroove(g, damArc(x, vec2(0), .96, 1.2, TAU * .985), ring);
    DamStroke star = damSegment(x, vec2(0., -.80), vec2(.24, -.36), 0.);
    float al = star.len;
    vec2 a = vec2(.24, -.36);
    for (int i = 1; i < 16; i++) {
        float an = float(i + 1) * TAU / 16. - .25 * TAU;
        vec2 b = (i % 2 == 1 ? .80 : .43) * vec2(cos(an), sin(an));
        DamStroke k = damSegment(x, a, b, al);
        star = damJoin(star, k, .02); al = k.len; a = b;
    }
    DamGrooveSpec st = s; st.seed = 3.; st.taperIn = .06; st.taperOut = .06;
    g = damGroove(g, star, st);
    DamGrooveSpec sp = s; sp.seed = 7.; sp.width = .028; sp.taperOut = .5;
    g = damGroove(g, damSpiral(x, vec2(0), .05, .14, 2.2), sp);
    DamGrooveSpec lo = s; lo.seed = 9.; lo.width = .030; lo.tilt = -.6; lo.taperOut = .7; lo.dips = .5;
    g = damGroove(g, damSegment(x, vec2(-.62, -.66), vec2(.70, .62), 0.), lo);
    return g;
}
float map(vec3 p) {
    float b = hostDisc(p);
    if (b > .16 || p.y < .16) return b > .16 ? b - .03 : b;
    float top = smoothstep(.16, .20, p.y) * smoothstep(1.10, 1.02, length(p.xz));
    return mix(b, hostCarve(p).d, top);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    DamGroove g = hostCarve(p);
    float top = smoothstep(.16, .20, p.y) * smoothstep(1.10, 1.02, length(p.xz));
    float f = vnoise(p * 90.), m = fbm(p * 4.);
    vec3 c = mix(st_rgb(150., 98., 74.), st_rgb(178., 124., 96.), m) * (.92 + .12 * f);
    c = mix(c, st_rgb(112., 66., 48.), .55 * g.groove * top);
    c = mix(c, st_rgb(198., 148., 118.), .4 * g.lip * top);
    Surf s = surf(c, mix(.78, .52, .6 * g.groove * top), n);
    s.occ = 1. - .3 * g.groove * top; s.wrap = .12; s.sss = vec3(.25, .10, .06);
    return s;
}
