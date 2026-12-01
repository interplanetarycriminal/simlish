// Host for sculpt/04_mudcrack: a slab of dried lake bed, marched with mudCrackDist() (curled plates and
// peeling skin included) and colored from the masks of mudCrack(). One module unit is one primary plate.
#define BAKE
#define STEPS 190
#define KEY_EL 30.
#define SHADOW_K 16.
#define SHADOW_STEPS 50
#define SHADOW_MAX .06
#define AO_SIZE .10
#define EXPOSURE 1.1
const vec3 BMIN = vec3(-1.5, 0., -1.15), BMAX = vec3(1.5, .30, 1.15);
View view() { return View(vec3(0., .10, .08), 18., 36., 4.9, 31.); }
const float HF = 1.6;                             // plates per unit

MudCrackSpec hostSpec() {
    MudCrackSpec s = mudCrackSpec();
    s.thickness = .13; s.width = .03; s.curl = .022; s.flakeCover = .62; s.ripple = .0006; s.wallSlope = 5.;
    return s;
}
MudCrack hostMud(vec2 x) { return mudCrack(x * HF + 2.4, hostSpec()); }
float bakeHeight(vec2 x) { return hostMud(x).h / HF; }
vec3 hostClay(vec2 x, MudCrack r) {
    float g = fbm(x * 7.), f = vnoise(x * 120.);
    vec3 c = mix(st_rgb(176., 152., 120.), st_rgb(206., 188., 156.), .55 * g + .45 * r.plate);
    c = mix(c, st_rgb(224., 208., 180.), .55 * r.flake);
    c = mix(c, st_rgb(104., 82., 62.), .8 * clamp(r.crack * 1.3, 0., 1.));
    return c * (.88 + .2 * f) * (1. - .25 * r.pit);
}
vec3 bakeColor(vec2 x) { return hostClay(x, hostMud(x)); }
float map(vec3 p) {
    float sides = st_box2(p.xz, vec2(1.47, 1.12));
    if (p.y > .32) return max(p.y - .28, sides);
    vec3 q = vec3(p.x, p.y - .20, p.z) * HF; q.xz += 2.4;
    return max(mudCrackDist(q, hostSpec()) / HF, sides);
}
Surf look(vec3 p, vec3 n, vec3 v) {
    if (max(abs(p.x) - 1.467, abs(p.z) - 1.117) > 0. && p.y < .199) {
        float b = fbm(vec2(p.y * 40. + vnoise(p * 4.) * 2., 3.));
        return surf(mix(st_rgb(92., 72., 56.), st_rgb(140., 114., 88.), b) * (.85 + .3 * vnoise(p * 70.)), .96, n);
    }
    MudCrack r = hostMud(p.xz);
    Surf s = surf(hostClay(p.xz, r), .94, n);
    s.occ = 1. - .35 * r.floor; s.spec = .6;
    return s;
}
