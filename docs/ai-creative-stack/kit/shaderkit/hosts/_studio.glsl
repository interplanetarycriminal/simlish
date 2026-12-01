// shaderkit hosts, part 2 of 2: a neutral studio. One key light with a soft shadow, a cool rim, soft boxes
// that reflections can see, and a gray floor that runs into the backdrop. Original code for this kit.
#ifndef FLOOR
#define FLOOR 0.
#endif
#ifndef STEPS
#define STEPS 140
#endif
#ifndef STEP
#define STEP .9
#endif
#ifndef EPS
#define EPS .0006
#endif
#ifndef SHADOW_STEPS
#define SHADOW_STEPS 36
#endif
#ifndef SHADOW_K
#define SHADOW_K 9.
#endif
#ifndef SHADOW_MAX
#define SHADOW_MAX .25
#endif
#ifndef AO_SIZE
#define AO_SIZE .25
#endif
#ifndef FIELD_GAIN                // how much map() under-reports distance; only softens shadow and occlusion
#define FIELD_GAIN 1.
#endif
#ifndef AMBIENT
#define AMBIENT 1.
#endif
#ifndef SHADOW_AMOUNT
#define SHADOW_AMOUNT 1.
#endif
#ifndef AO_AMOUNT
#define AO_AMOUNT 1.
#endif
#ifndef KEY_GAIN
#define KEY_GAIN 1.
#endif
#ifndef KEY_AZ
#define KEY_AZ -48.
#endif
#ifndef KEY_EL
#define KEY_EL 44.
#endif
#ifndef EXPOSURE
#define EXPOSURE 1.
#endif
#ifndef FLOOR_ALB
#define FLOOR_ALB vec3(.062, .065, .070)
#endif
#ifndef FLOOR_SPEC
#define FLOOR_SPEC .5
#endif
#ifndef ENV_GAIN
#define ENV_GAIN 1.
#endif
#ifndef AA
#define AA 1
#endif

vec3 st_keyDir() { return st_sph(radians(KEY_AZ) + uLightAzimuth, radians(KEY_EL)); }
vec3 st_rimDir() { return st_sph(radians(KEY_AZ + 205.) + uLightAzimuth, radians(28.)); }

// A soft box seen along d: center direction c, half size in tangent units, edge softened by roughness.
float st_panel(vec3 d, vec3 c, vec3 up, vec2 hs, float soft) {
    float z = dot(d, c);
    if (z <= .02) return 0.;
    vec3 u = normalize(cross(up, c)), w = cross(c, u);
    vec2 q = abs(vec2(dot(d, u), dot(d, w)) / z) - hs;
    vec2 m = 1. - smoothstep(vec2(-soft), vec2(soft), q);
    return m.x * m.y;
}
vec3 st_env(vec3 d, float rough) {
    float s = .04 + 1.1 * rough;
    vec3 k = st_keyDir();
    float up = d.y * .5 + .5;
    vec3 c = mix(vec3(.060, .062, .068), vec3(.46, .48, .52), smoothstep(.1, 1., up));
    c = mix(c, vec3(.15, .155, .165), exp(-abs(d.y) * 5.) * .6);
    float fade = 1. / (1. + 2.2 * rough * rough);
    c += vec3(2.6, 2.5, 2.35) * fade * st_panel(d, normalize(vec3(k.x * .55, 1.15, k.z * .55)), vec3(0, 0, 1), vec2(.80, .55), s * .6);
    c += vec3(3.4, 3.2, 2.9) * fade * st_panel(d, normalize(vec3(k.x, k.y * .55, k.z)), vec3(0, 1, 0), vec2(.20, .55), s * .4);
    vec3 r = st_rimDir();
    c += vec3(1.3, 1.6, 2.0) * fade * st_panel(d, normalize(vec3(r.x, r.y * .8, r.z)), vec3(0, 1, 0), vec2(.12, .8), s * .4);
    return c * ENV_GAIN;
}
vec2 st_slab(vec3 ro, vec3 rd) {
    vec3 inv = 1. / (rd + vec3(equal(rd, vec3(0))) * 1e-9);
    vec3 a = (BMIN - ro) * inv, b = (BMAX - ro) * inv, lo = min(a, b), hi = max(a, b);
    return vec2(max(max(lo.x, lo.y), lo.z), min(min(hi.x, hi.y), hi.z));
}
// Outside the bounds the distance to the box is a cheap lower bound.
float st_map(vec3 p) {
    vec3 q = max(BMIN - p, p - BMAX);
    float box = length(max(q, 0.));
    return box > .5 ? box : max(map(p), box);
}
float st_march(vec3 ro, vec3 rd, float tmax) {
    vec2 b = st_slab(ro, rd);
    if (b.x > b.y || b.y < 0.) return -1.;
    float t = max(b.x, 0.), end = min(b.y, tmax);
    for (int i = 0; i < STEPS && t < end; i++) {
        float d = map(ro + rd * t);
        if (d < EPS * t) return t;
        t += max(d * STEP, EPS * t * .5);
    }
    return -1.;
}
vec3 st_normal(vec3 p, float t) {
#ifdef OWN_NORMAL
    return hostNormal(p, t);
#else
    float e = max(EPS * t, 2e-4);
    const vec2 k = vec2(1, -1);
    return normalize(k.xyy * map(p + k.xyy * e) + k.yyx * map(p + k.yyx * e) + k.yxy * map(p + k.yxy * e) + k.xxx * map(p + k.xxx * e));
#endif
}
float st_shadow(vec3 p, vec3 l, float k) {
    vec2 b = st_slab(p, l);
    if (b.x > b.y || b.y < 0.) return 1.;
    float t = max(b.x, .004), res = 1.;
    for (int i = 0; i < SHADOW_STEPS && t < b.y; i++) {
        float d = map(p + l * t);
        res = min(res, k * d * FIELD_GAIN / t);
        if (res < .004) return 1. - SHADOW_AMOUNT;
        t += clamp(d, .006, SHADOW_MAX);
    }
    res = clamp(res, 0., 1.);
    return mix(1., res * res * (3. - 2. * res), SHADOW_AMOUNT);
}
float st_ao(vec3 p, vec3 n, float size) {
    float o = 0., w = 1.;
    for (int i = 1; i <= 5; i++) {
        float h = size * float(i) / 5.;
        o += w * max(h - st_map(p + n * h) * FIELD_GAIN, 0.);
        w *= .62;
    }
    return 1. - AO_AMOUNT * (1. - clamp(1. - 1.35 * o / size, 0., 1.));
}
float st_ggx(float nh, float a) { float a2 = a * a, d = nh * nh * (a2 - 1.) + 1.; return a2 / (3.14159265 * d * d); }
float st_vis(float nl, float nv, float a) { float k = a * .5; return .25 / ((nl * (1. - k) + k) * (nv * (1. - k) + k)); }
vec3 st_direct(vec3 l, vec3 rad, float sh, vec3 v, Surf s) {
    vec3 n = s.n, h = normalize(l + v);
    float nl = dot(n, l), nv = max(dot(n, v), .03), nh = max(dot(n, h), 0.), vh = max(dot(v, h), 0.);
    float wrapped = max((nl + s.wrap) / (1. + s.wrap), 0.), ln = max(nl, 0.);
    vec3 f0 = mix(vec3(.04 * s.spec), s.alb, s.metal), F = f0 + (1. - f0) * pow(1. - vh, 5.);
    vec3 dif = s.alb * (1. - s.metal) / 3.14159265 * (ln * sh + s.sss * max(wrapped - ln, 0.) * mix(sh, 1., .35 * s.wrap));
    float a = max(s.rough * s.rough, .004);
    float D = st_ggx(nh, a);
    if (s.anisoAmt > 0.) {                        // highlight stretched across the threads
        float th = dot(s.aniso, h), sn = sqrt(max(1. - th * th, 0.));
        D = mix(D, pow(sn, 2. / a) * (1. / a + 1.) * .12, s.anisoAmt);
    }
    vec3 spec = F * D * st_vis(max(ln, .02), nv, a) * ln * sh;
    if (s.coat > 0.) {
        float ca = max(s.coatRough * s.coatRough, .002), cf = .04 + .96 * pow(1. - vh, 5.);
        dif *= 1. - s.coat * cf;
        spec = spec * (1. - s.coat * cf) + s.coat * cf * st_ggx(nh, ca) * st_vis(max(ln, .02), nv, ca) * ln * sh;
    }
    vec3 sheen = s.sheen * pow(1. - abs(dot(n, v)), 3.) * (.35 + .65 * ln) * sh;
    return rad * (dif + min(spec, vec3(24)) + sheen);
}
vec3 st_light(vec3 p, vec3 v, Surf s, float ao) {
    vec3 n = s.n, k = st_keyDir();
    float occ = ao * s.occ, nv = max(dot(n, v), 0.);
    float sh = (dot(n, k) > -s.wrap) ? st_shadow(p + n * .004, k, SHADOW_K) : 0.;
    vec3 c = st_direct(k, ST_KEY * KEY_GAIN, sh, v, s);
    c += st_direct(st_rimDir(), vec3(.55, .68, .86) * KEY_GAIN, mix(.35, 1., ao), v, s);
    vec3 irr = mix(vec3(.085, .085, .09), vec3(.50, .53, .58), n.y * .5 + .5);
    irr += vec3(.16, .15, .14) * max(dot(n, normalize(k * vec3(1, .3, 1))), 0.);
    c += s.alb * (1. - s.metal) * irr * AMBIENT * occ * (1. + s.sss * s.wrap * .4);
    vec3 f0 = mix(vec3(.04 * s.spec), s.alb, s.metal);
    vec3 F = f0 + (max(vec3(1. - s.rough), f0) - f0) * pow(1. - nv, 5.);
    vec3 r = reflect(-v, n);
    float so = clamp(pow(nv + occ, 1.5) - 1. + occ, 0., 1.);
    c += F * st_env(r, s.rough) * mix(so, occ, s.rough * .5);
    if (s.coat > 0.) c = mix(c, c * .96, s.coat) + s.coat * (.04 + .96 * pow(1. - nv, 5.)) * st_env(r, s.coatRough) * so;
    c += s.sheen * irr * pow(1. - nv, 3.) * occ;
#ifdef HOST_LIGHT
    c += hostLight(p, n, v, s);
#endif
    return c + s.emit;
}
// Floor and backdrop. The floor fades into the backdrop before its horizon shows.
vec3 st_back(vec3 rd) {
    float g = smoothstep(-.25, .75, rd.y);
    return mix(vec3(.048, .050, .055), vec3(.014, .015, .018), g);
}
#ifdef OWN_FLOOR
vec3 st_floor(vec3 ro, vec3 rd, float t) { return hostFloor(ro, rd, t); }
#else
vec3 st_floor(vec3 ro, vec3 rd, float t) {
    vec3 p = ro + rd * t;
    Surf s = surf(FLOOR_ALB, .55, vec3(0, 1, 0));
    s.spec = FLOOR_SPEC;
    s.alb *= .97 + .06 * vnoise(p.xz * 37.) * vnoise(p.xz * 9.);
    float ao = st_ao(p, s.n, AO_SIZE * 1.6);
    vec3 c = st_light(p, -rd, s, ao);
    float far = smoothstep(2., 9., length(p.xz - view().target.xz));
    return mix(c, st_back(rd), far);
}
#endif
vec3 st_world(vec3 ro, vec3 rd) {
#ifndef FLOOR_OFF
    if (rd.y < -1e-4) {
        float t = (FLOOR - ro.y) / rd.y;
        if (t > 0.) return st_floor(ro, rd, t);
    }
#endif
    return st_back(rd);
}
vec3 st_trace(vec3 ro, vec3 rd, out float hitT) {
    float tf = 1e9;
#ifndef FLOOR_OFF
    if (rd.y < -1e-4) tf = (FLOOR - ro.y) / rd.y;
#endif
    hitT = st_march(ro, rd, tf);
    if (hitT < 0.) return uDebug == 1 ? vec3(.5) : uDebug == 2 ? vec3(0) : st_world(ro, rd);
    vec3 p = ro + rd * hitT;
    if (uDebug == 1) return st_normal(p, hitT) * .5 + .5;
    if (uDebug == 2) return vec3(1., hitT, 0.);
#ifdef OWN_SHADE
    return hostShade(ro, rd, hitT);
#else
    vec3 n = st_normal(p, hitT);
    if (dot(n, rd) > 0.) n = normalize(n - 1.02 * dot(n, rd) * rd);
    Surf s = look(p, n, -rd);
    return st_light(p, -rd, s, st_ao(p, n, AO_SIZE));
#endif
}
vec3 st_tone(vec3 c) {
    c = max(c * EXPOSURE, 0.);
    c = 1. - exp(-1.18 * c);
    c = mix(12.92 * c, 1.055 * pow(max(c, 0.), vec3(1. / 2.4)) - .055, step(.0031308, c));
    return clamp(c, 0., 1.);
}
void main() {
    View w = view();
    float az = radians(w.az) + uOrbit, el = radians(w.el);
    vec3 ro = w.target + w.dist * st_sph(az, el), f = normalize(w.target - ro);
    vec3 r = normalize(cross(f, vec3(0, 1, 0))), u = cross(r, f);
    float z = 1. / tan(radians(w.fov) * .5);
    vec3 col = vec3(0);
    float t = -1.;
    for (int j = 0; j < AA; j++) for (int i = 0; i < AA; i++) {
        vec2 q = gl_FragCoord.xy + (vec2(i, j) + .5) / float(AA) - .5;
        vec2 uv = (2. * q - uResolution) / uResolution.y;
        vec3 rd = normalize(uv.x * r + uv.y * u + z * f);
        vec3 c = st_trace(ro, rd, t);
#ifdef OVERLAY
        if (uDebug == 0) c += hostOverlay(ro, rd, t > 0. ? t : 20.);
#endif
        col += uDebug == 0 ? st_tone(c) : c;
    }
    col /= float(AA * AA);
    float d = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))));      // dither
    if (uDebug == 0) col += (d - .5) / 255.;
    fragColor = vec4(col, 1.);
}
