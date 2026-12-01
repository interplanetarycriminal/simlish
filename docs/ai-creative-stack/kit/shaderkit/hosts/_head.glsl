// shaderkit hosts, part 1 of 2: what a host file may use. Original code for this kit.
// Order in the assembled shader: header, upstream module(s), this file, one host file, _studio.glsl.
//
// A host supplies:
//   const vec3 BMIN, BMAX;              bounds of everything map() can return as solid
//   View  view();                       the camera
//   float map(vec3 p);                  a distance bound built from the module
//   Surf  look(vec3 p, vec3 n, vec3 v)  the finish at a hit
// and may define: FLOOR (height, or FLOOR_OFF), STEPS, STEP, EPS, SHADOW_STEPS, SHADOW_K, AO_SIZE, KEY_AZ,
// KEY_EL, EXPOSURE, FLOOR_ALB, OWN_NORMAL (then vec3 hostNormal(vec3 p, float t)), OWN_SHADE (then
// vec3 hostShade(vec3 ro, vec3 rd, float t)).
// A bakeable height field also supplies BAKE: float bakeHeight(vec2 uv); vec3 bakeColor(vec2 uv) (linear).
uniform vec2 uResolution;      // drawing buffer, pixels
uniform float uLightAzimuth;   // radians added to the key light
uniform float uOrbit;          // radians added to the camera
uniform int uDebug;            // 0 beauty, 1 normal, 2 object mask and hit distance
out vec4 fragColor;

struct View { vec3 target; float az, el, dist, fov; };       // degrees, units
struct Surf {
    vec3 alb; float rough, metal;   // base
    float spec;                     // dielectric strength (1 = 4 percent at normal incidence)
    float coat, coatRough;          // clear layer on top
    vec3 sheen;                     // grazing scatter color
    float wrap; vec3 sss;           // soft terminator: reach, and the color light takes there
    float occ;                      // small-scale occlusion known to the host
    vec3 emit, n;                   // n: shading normal
    vec3 aniso; float anisoAmt;     // unit tangent along threads or brush marks, 0 = off
};
Surf surf(vec3 alb, float rough, vec3 n) {
    return Surf(alb, rough, 0., 1., 0., .1, vec3(0), 0., vec3(0), 1., vec3(0), n, vec3(1, 0, 0), 0.);
}
vec3 st_lin(vec3 c) { return mix(c / 12.92, pow((c + .055) / 1.055, vec3(2.4)), step(.04045, c)); }   // sRGB to linear
vec3 st_rgb(float r, float g, float b) { return st_lin(vec3(r, g, b) / 255.); }
float st_box2(vec2 p, vec2 b) { vec2 q = abs(p) - b; return length(max(q, 0.)) + min(max(q.x, q.y), 0.); }
vec3 st_sph(float az, float el) { return vec3(cos(el) * sin(az), sin(el), cos(el) * cos(az)); }

// Services the studio implements.
vec3 st_env(vec3 d, float rough);
float st_map(vec3 p);
float st_march(vec3 ro, vec3 rd, float tmax);
vec3 st_normal(vec3 p, float t);
float st_shadow(vec3 p, vec3 l, float k);
float st_ao(vec3 p, vec3 n, float size);
vec3 st_light(vec3 p, vec3 v, Surf s, float ao);
vec3 st_world(vec3 ro, vec3 rd);                 // floor and backdrop only
vec3 st_keyDir();
vec3 st_back(vec3 rd);
float st_ggx(float nh, float a);
const vec3 ST_KEY = vec3(3.1, 2.95, 2.72);
