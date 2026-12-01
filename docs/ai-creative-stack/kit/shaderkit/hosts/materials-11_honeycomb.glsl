// Host for materials/11_honeycomb: a kraft-paper honeycomb pulled open between its end strips. paperCell()
// is the whole block; paperCellTransmit() lets the key light glow through single walls.
#define STEPS 230
#define STEP .9
#define EPS .0002
#define AO_SIZE .10
#define KEY_EL 38.
#define KEY_AZ -70.
#define SHADOW_STEPS 60
#define SHADOW_MAX .05
#define SHADOW_K 18.
const vec3 BMIN = vec3(-.98, 0., -.82), BMAX = vec3(.98, .40, .82);
View view() { return View(vec3(0., .12, .03), -26., 40., 3.3, 29.); }
const float HK = .62;                             // module units per unit

PaperCellSpec hostSpec() { PaperCellSpec s = paperCellSpec(); s.strips = 10.; s.periods = 6.; s.pull = .6; s.ends = vec2(.9, .1); s.thick = .0038; return s; }
vec3 hostQ(vec3 p) { float xc; paperCellFrame(hostSpec(), xc); p.xz = rot2(.06) * p.xz; return p * HK + vec3(xc, 0., 0.); }
float map(vec3 p) { return paperCell(hostQ(p), hostSpec()).d / HK; }
Surf look(vec3 p, vec3 n, vec3 v) {
    PaperCell c = paperCell(hostQ(p), hostSpec());
    vec3 kraft = mix(st_rgb(168., 122., 78.), st_rgb(196., 152., 104.), c.fibre) * (.94 + .10 * hash11(c.strip + 3.));
    kraft = mix(kraft, st_rgb(214., 176., 130.), .55 * c.edge);
    kraft *= 1. - .18 * c.glue * (1. - c.edge);
    kraft = mix(kraft, st_rgb(120., 84., 46.), .6 * c.glueLine);
    Surf s = surf(kraft, .85, n);
    vec3 L = st_keyDir();
    s.emit = paperCellTransmit(c, kraft, 1.) * ST_KEY / 3.14159 * max(-dot(n, L), 0.) * st_shadow(p - n * .012, L, 14.);
    s.spec = .6;
    return s;
}
