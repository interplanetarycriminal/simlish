// Host for sculpt/09_strata: a weathered butte. The core is a lobed column; strataSurface() gives the
// ledges, scours, joints and partings; strata() gives each bed its color.
#define STEPS 170
#define STEP .68
#define AO_SIZE .26
#define KEY_EL 34.
#define FLOOR_ALB vec3(.16, .10, .065)
const vec3 BMIN = vec3(-1.0, 0., -1.0), BMAX = vec3(1.0, 2.12, 1.0);
View view() { return View(vec3(0., .98, 0.), 26., 12., 6.0, 27.); }

StrataSpec hostSpec() {
    StrataSpec s = strataSpec();
    s.thickness = .135; s.relief = .15; s.overhang = .85; s.hardFrac = .46; s.recess = .5; s.jointSpacing = .34; s.chamfer = .016; s.fold = .03;
    return s;
}
float hostCore(vec3 p) {
    float a = atan(p.z, p.x);
    float r = .55 + .26 * exp(-p.y * 2.6) - .13 * smoothstep(.35, 1.1, p.y) + .08 * smoothstep(1.25, 1.75, p.y);
    r += .045 * sin(3. * a + p.y * 1.3) + .03 * sin(5. * a - p.y * 2.1 + 1.);
    r += .05 * (vnoise(p * 2.4) - .5);
    float side = (length(p.xz * vec2(1., 1.12)) - r) * .80;
    float top = p.y - 1.93 - .05 * sin(p.x * 3. + 1.) * cos(p.z * 2.6);
    return smax(side, top, .08);
}
float map(vec3 p) {
    float u = hostCore(p);
    if (u > .45) return u - .16;
    Strata r;
    return max(strataSurface(p, u, hostSpec(), r), u - .16);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    Strata r = strata(p, hostSpec());
    float f = vnoise(p * 55.), g = fbm(p * 4.);
    vec3 soft = mix(st_rgb(142., 82., 58.), st_rgb(184., 130., 92.), fract(r.bed * 5.3));
    vec3 hard = mix(st_rgb(206., 172., 126.), st_rgb(226., 204., 164.), fract(r.bed * 9.7));
    vec3 c = mix(soft, hard, step(.5, r.hard));
    float lam = .5 + .5 * cos(TAU * r.lamina * 7.);
    c *= .86 + .16 * lam * (.5 + .5 * g) + .08 * f;
    c = mix(c, c * .55, .7 * max(r.joint, r.parting));
    c = mix(c, hard * 1.08, .35 * r.spalled);
    Surf s = surf(c, .93, n);
    s.occ = 1. - .3 * max(r.joint, r.parting); s.spec = .6;
    return s;
}
