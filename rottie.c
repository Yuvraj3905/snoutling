// Desktop pets: a skinned 3D animal in a small transparent window that wanders the screen.
// Everything specific to one animal lives in pets/NAME.pet, written by bake.py.
// This file is the shared part; the window, input and menus are in x11.c and win.c.
#define _GNU_SOURCE
#include <assert.h>
#include <math.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

// What each platform file provides
static const char *read_file(const char *path, const unsigned char **data, size_t *size);  // 0, or what went wrong
static void free_file(const void *data, size_t size);
static void program_dir(char *out, size_t n);
static int list_pets(char out[][64], int max);
static double now(void);
static void read_areas(void);
static const char *platform_start(int shot);  // window and OpenGL; 0, or what went wrong
static int platform_run(void);
static void platform_args(int *argc, char **argv);
static float screen_scale(void);
static void complain(const char *what);
static char petname[64]; static int join, feed;  // join: run next to other pets instead of replacing them

#ifdef _WIN32
#include "win_gl.h"
#else
#include <GLES3/gl3.h>
#endif

#define NB 28
#define LEGS_END 27
#define VERSION 1
#define GROUND (-.864f)
#define RAD(d) ((d) * .0174532925f)
enum { ROOT, SPINE, CHEST, NECK1, NECK2, HEAD, EARL, EARR, TAIL1, TAIL2, TAIL3, FL, FR = FL + 4, RL = FR + 4, RR = RL + 4, TAIL4 = LEGS_END };

// ---------------------------------------------------------------- math
typedef struct { float x, y, z; } V3;
typedef struct { float x, y, z, w; } Q;
static V3 v3(float x, float y, float z) { return (V3){x, y, z}; }
static V3 add(V3 a, V3 b) { return v3(a.x + b.x, a.y + b.y, a.z + b.z); }
static V3 sub(V3 a, V3 b) { return v3(a.x - b.x, a.y - b.y, a.z - b.z); }
static V3 mul(V3 a, float s) { return v3(a.x * s, a.y * s, a.z * s); }
static float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static V3 cross(V3 a, V3 b) { return v3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
static float len(V3 a) { return sqrtf(dot(a, a)); }
static V3 norm(V3 a) { return mul(a, 1 / (len(a) + 1e-9f)); }
static float clampf(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static float smooth(float a, float b, float x) { x = clampf((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); }
static float frand(float a, float b) { return a + (b - a) * (rand() / (float)RAND_MAX); }
static Q qmul(Q a, Q b) {
    return (Q){a.w * b.x + a.x * b.w + a.y * b.z - a.z * b.y, a.w * b.y - a.x * b.z + a.y * b.w + a.z * b.x,
               a.w * b.z + a.x * b.y - a.y * b.x + a.z * b.w, a.w * b.w - a.x * b.x - a.y * b.y - a.z * b.z};
}
static Q qinv(Q a) { return (Q){-a.x, -a.y, -a.z, a.w}; }
static Q qnorm(Q a) { float l = 1 / sqrtf(a.x * a.x + a.y * a.y + a.z * a.z + a.w * a.w); return (Q){a.x * l, a.y * l, a.z * l, a.w * l}; }
static V3 rot(Q q, V3 v) { V3 u = v3(q.x, q.y, q.z), t = mul(cross(u, v), 2); return add(add(v, mul(t, q.w)), cross(u, t)); }
static Q rx(float d) { d = RAD(d) / 2; return (Q){sinf(d), 0, 0, cosf(d)}; }
static Q ry(float d) { d = RAD(d) / 2; return (Q){0, sinf(d), 0, cosf(d)}; }
static Q rz(float d) { d = RAD(d) / 2; return (Q){0, 0, sinf(d), cosf(d)}; }
static Q arc(V3 a, V3 b) { a = norm(a); b = norm(b); V3 c = cross(a, b); return qnorm((Q){c.x, c.y, c.z, 1.0001f + dot(a, b)}); }
static Q nlerp(Q a, Q b, float t) {
    if (a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w < 0) b = (Q){-b.x, -b.y, -b.z, -b.w};
    return qnorm((Q){a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t, a.w + (b.w - a.w) * t});
}

// ---------------------------------------------------------------- pet file (order mirrors the lists in bake.py)
enum { IDLE, WALK, RUN, SIT, LIE, SLEEP, BOW, PAW, SHAKE, SNIFF, JUMP, SPIN, BELLY, PET, HELD, GROOM, CUTE, NSTATE, GAG = NSTATE };
static const char *names[] = {"idle", "walk", "run", "sit", "lie", "sleep", "bow", "paw", "shake", "sniff", "jump", "spin", "belly", "pet", "held", "groom", "cute", "gag"};
// Posture: a few numbers, solved with leg IK. Per leg: toe up, toe forward, foot pitch, toe curl. Model units and degrees.
enum { RY, RZ, PITCH, SPN, CHS, NK1, NK2, HD, TILT, NYAW, ROLL, SINK, TAILP, LFL, LFR = LFL + 4, LRL = LFR + 4, LRR = LRL + 4, EYE = LRR + 4, NP };
typedef float Post[NP];
enum { P_SIT, P_LIE, P_SLEEP, P_BOW, P_SNIFF, P_CROUCH, P_AIR, P_HELD, P_BELLY, P_GROOM, NPOST };
enum { C_WALK, C_RUN, C_SLEEP, C_CUTE, NCLIP };
typedef struct {
    float walkv, runv, jumpv, headh, headr, capr, breath[2], lazy, eyes[4], eyer[3], nose[2], lid[3], plain, strand, sheen, maxmip;
    float sit_lie, lie_sleep, napmin, napmax, dbl;
    float wander[NSTATE], tricks[NSTATE];
    Post post[NPOST];
} Traits;
#define NTRAIT 30
_Static_assert(sizeof(Traits) == 4 * (NTRAIT + 2 * NSTATE + NPOST * NP), "Traits layout");
typedef struct { char magic[4]; int version, size, nvert, nidx, nb, ntrait, nstate, npost, nnum, ncol, nnrm; } Header;
typedef struct { int nf; float dur, speed; const Q *q; const V3 *root; float *lift; } Clip;

// Optional last block: a two-legged pet brings a clip for everything it does. The first ones have fixed jobs, the rest are gags.
enum { G_IDLE, G_SIT, G_SLEEP, G_HELD, G_FALL, G_LAND, G_PET, G_WAKE, G_SHOW, NFIXED, MAXGAG = 64 };
enum { STAR, PUFF, BUBBLE, NOTE, HEART, DROP, DUST, ZED, HOLO, POW, GLINT, COFFEE, CABLE, FLAME, BOLT, FROST, RING, ORB, SPEAR, SHIELD, METEOR, WARP, ECHO, SPARK, RIPPLE, CUP, NKIND };
typedef struct { char name[16]; int nf; float dur, yaw, wander, trick; int loop, cue, ncue; } Gag;
typedef struct { float t; int kind, bone; V3 at; } Cue;
typedef struct { V3 hat; float eye, yaw, brow, belly; } Extra;  // what bones cannot express. In the clip "ride": yaw = how far the front wheel is up, belly = how much of the motorcycle is there
static const Gag *gags; static int ngag, ncue; static const Cue *cuelist;
static struct { Clip c; const Extra *x; } gclip[MAXGAG];

static const Header *H0; static size_t petsize;
#define GLOWS (ngag && H0->nnrm > 1)  // painted with its own roughness and lights
static const Traits *K;
static const Post STAND;
static const void *verts, *idx;
static const unsigned char *texcol, *texnrm;
static int parent[NB];
static V3 J[NB];
static Clip clips[NCLIP];

typedef struct { Q q[NB]; V3 root; } Pose;  // rotations relative to parent, bind pose = identity
static void fk(const Pose *p, Q *D, V3 *P) {
    for (int b = 0; b < NB; b++) {
        int k = parent[b];
        D[b] = k < 0 ? p->q[b] : qmul(D[k], p->q[b]);
        P[b] = k < 0 ? add(J[b], p->root) : add(P[k], rot(D[k], sub(J[b], J[k])));
    }
}
static Pose clip_at(const Clip *c, float phase) {
    if (!isfinite(phase)) phase = 0;
    float f = (phase - floorf(phase)) * c->nf, t = f - floorf(f);
    int a = (int)f % c->nf, b = (a + 1) % c->nf;
    Pose p;
    for (int i = 0; i < NB; i++) p.q[i] = nlerp(c->q[a * NB + i], c->q[b * NB + i], t);
    p.root = add(mul(c->root[a], 1 - t), mul(c->root[b], t));
    if (c->lift) p.root.y += c->lift[a] * (1 - t) + c->lift[b] * t;
    return p;
}
static void mix_pose(Pose *p, const Pose *a, float k) {
    for (int i = 0; i < NB; i++) p->q[i] = nlerp(p->q[i], a->q[i], k);
    p->root = add(mul(p->root, 1 - k), mul(a->root, k));
}
static int in_range(const void *v, size_t n, float lo, float hi) {  // false for NaN too
    for (size_t i = 0; i < n; i++) { float x = ((const float *)v)[i]; if (!(x >= lo && x <= hi)) return 0; }
    return 1;
}
static int gag_named(const char *s) { for (int i = 0; i < ngag; i++) if (!strcmp(s, gags[i].name)) return i; return -1; }
static const char *parse_pet(const unsigned char *m, size_t size) {  // returns what is wrong with the file, or 0
    const unsigned char *p = m, *end = m + size; const Header *h = (const Header *)m; const char *bad = 0;
    if (size < sizeof(Header)) return "not a pet file";
#define NEED(cond, msg) if (!(cond)) { bad = msg; goto out; }
#define GET(dst, n) do { NEED((size_t)(n) <= (size_t)(end - p), "file is truncated"); dst = (const void *)p; p += (n); } while (0)
    const Header *skip; GET(skip, sizeof *h); (void)skip;
    NEED(!memcmp(h->magic, "PET1", 4), "not a pet file");
    NEED(h->version == VERSION, "made for another version of this program; run bake.py again");
    NEED(h->size > 0 && (size_t)h->size == size, "file is truncated");
    NEED(h->nb == NB && h->ntrait == NTRAIT && h->nstate == NSTATE && h->npost == NPOST && h->nnum == NP, "layout does not match this program; run bake.py again");
    NEED(h->nvert > 0 && h->nvert < 65536 && h->nidx > 0 && h->nidx < 3000000 && h->nidx % 3 == 0 && h->ncol > 0 && h->ncol <= 4096 && h->nnrm > 0 && h->nnrm <= 4096, "file is damaged");
    const Traits *k; GET(k, sizeof *k);
    NEED(in_range(k, sizeof *k / 4, -1e6f, 1e6f) && in_range(k->wander, NSTATE, 0, 1e6f) && in_range(k->tricks, NSTATE, 0, 1e6f), "file is damaged");
    NEED(k->dbl >= 0 && k->dbl < NSTATE && k->napmin >= 0 && k->napmax >= k->napmin, "file is damaged");
    const int *par; const V3 *joints; GET(par, sizeof parent); GET(joints, sizeof J); NEED(in_range(joints, NB * 3, -1e3f, 1e3f), "file is damaged");
    for (int b = 0; b < NB; b++) NEED(b ? par[b] >= 0 && par[b] < b : par[b] == -1, "file is damaged");
    Clip c[NCLIP];
    for (int i = 0; i < NCLIP; i++) {
        const int *n; GET(n, 12); c[i] = (Clip){n[0], ((const float *)n)[1], ((const float *)n)[2], 0, 0, 0};
        NEED(n[0] >= (i < C_SLEEP) && n[0] <= 1000 && in_range(&c[i].dur, 1, .01f, 1000) && in_range(&c[i].speed, 1, .001f, 1000), "file is damaged");
        GET(c[i].q, n[0] * NB * sizeof(Q)); GET(c[i].root, n[0] * sizeof(V3));
        NEED(in_range(c[i].q, n[0] * NB * 4, -1.01f, 1.01f) && in_range(c[i].root, n[0] * 3, -1e3f, 1e3f), "file is damaged");
    }
    const unsigned char *v, *ix, *tc, *tn;
    GET(v, h->nvert * 32); GET(ix, (h->nidx * 2 + 3) & ~3); GET(tc, h->ncol * h->ncol * 3); GET(tn, h->nnrm * h->nnrm * 3);
    for (int i = 0; i < h->nvert; i++) for (int j = 24; j < 28; j++) NEED(v[i * 32 + j] < NB, "file is damaged");
    for (int i = 0; i < h->nidx; i++) NEED(((const unsigned short *)ix)[i] < h->nvert, "file is damaged");
    const Gag *gg = 0; const Cue *cc = 0; int ng = 0, nc = 0; __typeof__(gclip) gc = {0};
    if (p < end) {
        const unsigned char *pad_; GET(pad_, (4 - (p - m) % 4) % 4); (void)pad_;
        const int *n; GET(n, 12); ng = n[1]; nc = n[2];
        NEED(!memcmp(n, "GAGS", 4) && ng >= NFIXED && ng <= MAXGAG && nc >= 0 && nc <= 10000, "file is damaged");
        GET(gg, ng * sizeof *gg); GET(cc, nc * sizeof *cc);
        for (int i = 0; i < nc; i++) NEED(in_range(&cc[i].t, 1, 0, 1000) && in_range(&cc[i].at, 3, -1e3f, 1e3f) && cc[i].kind >= 0 && cc[i].kind < NKIND && cc[i].bone >= 0 && cc[i].bone < NB && (cc[i].kind != SPEAR || cc[i].bone > 0), "file is damaged");
        for (int i = 0; i < ng; i++) {
            const Gag *a = &gg[i];
            NEED(memchr(a->name, 0, 16) && a->nf >= 2 && a->nf <= 3000 && in_range(&a->dur, 1, .1f, 1000) && in_range(&a->yaw, 1, -360, 360) && in_range(&a->wander, 2, 0, 1e6f), "file is damaged");
            NEED(a->cue >= 0 && a->ncue >= 0 && a->cue <= nc && a->ncue <= nc - a->cue, "file is damaged");
            gc[i].c = (Clip){.nf = a->nf, .dur = a->dur, .speed = 1};
            GET(gc[i].c.q, a->nf * NB * sizeof(Q)); GET(gc[i].c.root, a->nf * sizeof(V3)); GET(gc[i].x, a->nf * sizeof(Extra));
            NEED(in_range(gc[i].c.q, a->nf * NB * 4, -1.01f, 1.01f) && in_range(gc[i].c.root, a->nf * 3, -1e3f, 1e3f) && in_range(gc[i].x, a->nf * 7, -1e4f, 1e4f), "file is damaged");
        }
        NEED(p == end, "file is damaged");
    }
    if (H0) free_file(H0, petsize);
    petsize = size;
    gags = gg; cuelist = cc; ngag = ng; ncue = nc; memcpy(gclip, gc, sizeof gc);
    H0 = h; K = k; verts = v; idx = ix; texcol = tc; texnrm = tn;
    memcpy(parent, par, sizeof parent); memcpy(J, joints, sizeof J);
    for (int i = 0; i < NCLIP; i++) free(clips[i].lift);
    memcpy(clips, c, sizeof c);
    for (int g = C_WALK; g <= C_RUN; g++) {  // how far each frame must rise to put its lowest paw on the ground
        float *lift = malloc(clips[g].nf * sizeof *lift);
        for (int f = 0; f < clips[g].nf; f++) {
            Q D[NB]; V3 P[NB]; Pose q = clip_at(&clips[g], (float)f / clips[g].nf); fk(&q, D, P); lift[f] = -9;
            for (int l = ngag ? RL : FL; l < LEGS_END; l += 4) lift[f] = fmaxf(lift[f], J[l + 3].y - P[l + 3].y);
            if (g == C_RUN) lift[f] = fmaxf(lift[f], -.02f);  // walking always has a paw down, running has a flight phase
        }
        clips[g].lift = lift;
    }
out:
    return bad;
}
static const char *load_pet(const char *path) {
    const unsigned char *m; size_t n; const char *bad = read_file(path, &m, &n);
    if (!bad && (bad = parse_pet(m, n))) free_file(m, n);
    return bad;
}
static const char *load_named(const char *name) {  // pets/ sits beside the program
    char dir[4000], path[4400];
    if (!*name || strpbrk(name, "/\\:") || strlen(name) >= 60) return "not a valid pet name";
    program_dir(dir, sizeof dir); snprintf(path, sizeof path, "%s/pets/%s.pet", dir, name); return load_pet(path);
}

static Pose solve(const float *p) {
    Pose o; Q D[NB]; V3 P[NB];
    for (int b = 0; b < NB; b++) o.q[b] = (Q){0, 0, 0, 1};
    o.root = v3(0, p[RY], p[RZ]);
    o.q[ROOT] = rx(p[PITCH]); o.q[SPINE] = rx(p[SPN]); o.q[CHEST] = rx(p[CHS]);
    o.q[NECK1] = qmul(ry(p[NYAW] * .4f), rx(p[NK1])); o.q[NECK2] = qmul(ry(p[NYAW] * .4f), rx(p[NK2]));
    o.q[HEAD] = qmul(ry(p[NYAW] * .2f), qmul(rz(p[TILT]), rx(p[HD])));
    o.q[TAIL1] = rx(p[TAILP] * .7f); o.q[TAIL2] = rx(p[TAILP] * .3f);
    fk(&o, D, P);
    for (int l = 0; l < 4; l++) {
        int b = FL + l * 4; const float *f = p + LFL + l * 4;
        V3 a = sub(J[b + 1], J[b]), c = sub(J[b + 2], J[b + 1]);
        Q foot = rx(f[2]);
        V3 T = sub(add(J[b + 3], v3(0, f[0], f[1])), rot(foot, sub(J[b + 3], J[b + 2])));
        V3 d = sub(T, P[b]); float la = len(a), lc = len(c), r = clampf(len(d), fabsf(la - lc) + .02f, (la + lc) * .999f);
        V3 u = norm(d), hint = rot(arc(add(a, c), d), a);  // bend the way the leg bends at rest
        hint = norm(sub(hint, mul(u, dot(hint, u))));
        float k = (la * la - lc * lc + r * r) / (2 * r), h = sqrtf(fmaxf(la * la - k * k, 0));
        V3 knee = add(mul(u, k), mul(hint, h));
        Q A = arc(a, knee), C = arc(c, sub(mul(u, r), knee)), up = D[parent[b]];
        o.q[b] = qmul(qinv(up), A); o.q[b + 1] = qmul(qinv(A), C); o.q[b + 2] = qmul(qinv(C), foot);
        o.q[b + 3] = qmul(qinv(foot), rx(f[3]));
    }
    return o;
}

// ---------------------------------------------------------------- renderer
static const char *VS_DOG = "layout(location=0) in vec3 p; layout(location=1) in vec4 nt; layout(location=2) in vec2 uv; layout(location=3) in uvec4 j; layout(location=4) in vec4 w;\n"
"uniform vec4 B[84]; uniform mat4 M, VP; uniform float breath; uniform vec2 lung; uniform float floor_; uniform vec3 bike;\n"
"out vec3 wp, wn, rp; out vec2 tc;\n"
"vec3 roll(vec3 v,float a){ float c=cos(a),s=sin(a); return vec3(v.x,c*v.y-s*v.z,s*v.y+c*v.z); }\n"
"void main(){ vec3 n=nt.xyz;\n"
// a motorcycle in the pet file, marked by nt.w: -.5 its body, -.75 the front wheel, -1 the rear one. bike: how much of it is there, how far the wheels have turned, how far the front is up
" if(nt.w<-.25){ if(bike.x<=0.){ gl_Position=vec4(2,2,2,1); return; }\n"
"  vec3 q=p, rear=vec3(0,-.609,-.60); if(nt.w<-.6){ vec3 hub=nt.w<-.9?rear:vec3(0,-.609,.74); q=hub+roll(p-hub,bike.y); n=roll(n,bike.y); }\n"
"  q=rear+roll(q-rear,-bike.z); n=roll(n,-bike.z); q=vec3(0,floor_,0)+(q-vec3(0,floor_,0))*bike.x;\n"
"  vec4 a=M*vec4(q,1); wp=a.xyz; wn=mat3(M)*n; rp=vec3(p.xy,-1.); tc=uv; gl_Position=VP*a; return; }\n"
" vec4 r0=vec4(0),r1=vec4(0),r2=vec4(0);\n"
" for(int i=0;i<4;i++){ int k=int(j[i])*3; r0+=B[k]*w[i]; r1+=B[k+1]*w[i]; r2+=B[k+2]*w[i]; }\n"
" vec3 q=p, a0=(p-vec3(0,lung))*vec3(1.,2.2,2.); float c=exp(-dot(a0,a0));\n"
" q+=n*(breath*c*(1.-nt.w)); vec4 h=vec4(q,1);\n"
" vec4 a=M*vec4(dot(r0,h),dot(r1,h),dot(r2,h),1); a.y=max(a.y,floor_); wp=a.xyz;\n"  // nt.w: 1 on wires and frames, which breathing would thin to nothing
" wn=mat3(M)*vec3(dot(r0.xyz,n),dot(r1.xyz,n),dot(r2.xyz,n)); rp=p; tc=uv; gl_Position=VP*a; }\n";
static const char *FS_DOG = "precision highp float; in vec3 wp, wn, rp; in vec2 tc; out vec4 o;\n"
"uniform sampler2D col, nrm; uniform vec3 eye; uniform float blink, plain, strand, sheen; uniform vec4 eyes; uniform vec3 eyer, lidc; uniform vec2 nosep;\n"
"#ifdef LIT\n"  // only for pets painted with their own roughness and lights; the others keep the plain shader
"uniform float power, gone; uniform vec3 tint;\n"
"#endif\n"
"float hash(vec3 p){ p=fract(p*.3183099+.1); p*=17.; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); }\n"
"float noise(vec3 x){ vec3 i=floor(x),f=fract(x); f=f*f*(3.-2.*f);\n"
" return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),\n"
"  mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),mix(hash(i+vec3(0,1,1)),hash(i+vec3(1,1,1)),f.x),f.y),f.z); }\n"
"float ggx(vec3 N,vec3 V,vec3 L,float r){ vec3 H=normalize(V+L); float a=r*r,d=max(dot(N,H),0.); d=d*d*(a*a-1.)+1.;\n"
" float f=.04+.96*pow(clamp(1.-dot(V,H),0.,1.),5.); return a*a/(3.14159*d*d)*f*.25/max(.1,max(dot(N,L),dot(N,V))); }\n"
"void main(){\n"
"#ifdef LIT\n"
" float ash=1.; if(gone>0.){ ash=noise(rp*24.)*.7+noise(rp*60.)*.3-gone*1.05; if(ash<0.) discard; }\n"  // teleporting: crumbles away
"#endif\n"
" vec3 V=normalize(eye-wp), G=wn/max(length(wn),1e-4), N=G;\n"
"#ifdef LIT\n"
" if(dot(G,V)<0.) N=G=-G;\n"  // cloth is lit from the side that is seen
"#endif\n"
" vec3 nm=texture(nrm,tc).xyz; vec2 b=nm.xy*2.-1.; float rough=nm.z;\n"
" vec3 dx=dFdx(wp),dy=dFdy(wp); vec2 tx=dFdx(tc),ty=dFdy(tc);\n"                  // tangent frame from derivatives
" vec3 p1=cross(dy,G),p2=cross(G,dx); vec3 T=p1*tx.x+p2*ty.x,Bt=p1*tx.y+p2*ty.y; float m=inversesqrt(max(max(dot(T,T),dot(Bt,Bt)),1e-20));\n"
" N=G*sqrt(max(1.-dot(b,b),.05))+(T*b.x-Bt*b.y)*m*.9; N/=max(length(N),1e-4);\n"
" if(!gl_FrontFacing&&plain<.5){ o=vec4(.03,.028,.027,1); return; }\n"  // inner faces, only seen in tight skin folds
" vec3 c=pow(texture(col,tc).rgb,vec3(2.2));\n"
" float tan_=smoothstep(.02,.16,c.r-c.b); vec3 dog=mix(c*vec3(.30,.255,.235),c*vec3(.95,.86,.78),tan_); c=mix(dog,c*.80,plain);\n"  // black-and-rust coats: blacker blacks, richer rust
" vec2 e=(rp.xy-(rp.x*2.>eyes.x+eyes.z?eyes.xy:eyes.zw))/eyer.xy; float inEye=step(eyer.z,rp.z)*(1.-smoothstep(.8,1.05,length(e)));\n"
" float nose=smoothstep(nosep.x,nosep.x+.015,rp.z)*smoothstep(nosep.y,nosep.y+.02,rp.y);\n"
" float skin=max(inEye*(1.-blink),nose); c*=1.+.8*plain*inEye*(1.-blink);\n"
// short coat: strands stretched along the lie of the hair (back along the body, down the legs)
" float leg=smoothstep(-.25,-.45,rp.y); vec3 s=mix(vec3(120,95,14),vec3(120,14,120),leg); float f=noise(rp*s)*.6+noise(rp*s*2.1)*.4;\n"
" c*=mix(1.+(f-.5)*.56*strand,1.,skin); N=normalize(N+(f-.5)*.35*strand*(1.-skin)*normalize(mix(vec3(0,1,0),V,.2)));\n"
" float lid=step(1.-2.*blink,e.y)*inEye*step(.01,blink); c=mix(c,lidc,lid);\n"
" rough=mix(clamp(rough*.5+.18+.18*f,.3,.8),.12,inEye*(1.-lid)); rough=mix(rough,.34,nose);\n"
"#ifdef LIT\n"
" rough=clamp(nm.z*.9,.2,.8);\n"
"#endif\n"
" vec3 K=normalize(vec3(-.45,.85,.65)),F=normalize(vec3(.8,.25,.55)),R=normalize(vec3(.35,.55,-.9));\n"
" vec3 Kc=vec3(3.3,3.15,2.95),Fc=vec3(.55,.62,.75),Rc=vec3(1.9,2.1,2.4);\n"
" float up=N.y*.5+.5, ao=mix(.45,1.,smoothstep(-.9,-.1,wp.y))*mix(.55,1.,up);\n"
" vec3 amb=mix(vec3(.30,.27,.25),vec3(.62,.70,.82),up)*ao;\n"
" float wrap=.18; vec3 dif=Kc*max((dot(N,K)+wrap)/(1.+wrap),0.)+Fc*max(dot(N,F),0.)+Rc*max(dot(N,R),0.)*.5;\n"
" vec3 l=c*(dif*.42+amb);\n"
" vec3 sp=Kc*ggx(N,V,K,rough)*max(dot(N,K),0.)+Fc*ggx(N,V,F,rough)*max(dot(N,F),0.)+Rc*ggx(N,V,R,rough)*max(dot(N,R),0.);\n"
"#ifdef LIT\n"
" l+=min(sp*(c*2.+.3),vec3(max(mix(.22,3.,skin),1.3-1.6*nm.z)));\n"  // metal reflects in its own color
"#else\n"
" l+=min(sp,vec3(mix(.22,3.,skin)));\n"
"#endif\n"
" float fr=pow(clamp(1.-dot(N,V),0.,1.),4.); l+=sheen*fr*mix(.03,.15,up)*vec3(.75,.85,1.)*ao*(.6+.8*f);\n"   // coat sheen
" l+=pow(max(dot(reflect(-V,G),normalize(vec3(-.3,.8,.6))),0.),90.)*1.6*inEye*(1.-lid);\n"         // catchlight
"#ifdef LIT\n"
" l=mix(l,tint*(1.5+.9*power)+.10+.06*power,smoothstep(.9,.98,nm.z)*(1.-lid)); l=mix(tint*2.+.1,l,smoothstep(.0,.06,ash));\n"  // armor seams and eyes give off light
"#endif\n"
" l=l*(1.+l*.12)/(1.+l*.55); o=vec4(pow(l*1.12,vec3(1./2.2)),1);\n"
"}\n";
static const char *VS_SH = "layout(location=0) in vec2 p; uniform mat4 VP; out vec2 g; uniform float gy; void main(){ g=p*vec2(1.5,1.1); gl_Position=VP*vec4(g.x,gy,g.y,1); }\n";
static const char *FS_SH = "precision highp float; in vec2 g; out vec4 o; uniform vec4 blob[8]; uniform float fade;\n"
"void main(){ float a=1.; for(int i=0;i<8;i++){ vec2 d=(g-blob[i].xy)*vec2(1,1.25)/blob[i].z; a*=1.-blob[i].w*exp(-dot(d,d)); }\n"
" float edge=smoothstep(1.45,1.1,abs(g.x))*smoothstep(1.05,.7,abs(g.y)); o=vec4(0,0,0,(1.-a)*fade*edge); }\n";

// cartoon effects: one small quad each, the shape is a distance field picked by kind
static const char *VS_FX = "layout(location=0) in vec2 p; uniform vec4 at; uniform float ang; out vec2 g; void main(){ g=p*1.15; float c=cos(ang),s=sin(ang); vec2 q=vec2(c*g.x-s*g.y,s*g.x+c*g.y); gl_Position=vec4(at.xy+q*at.zw,0,1); }\n";
static const char *FS_FX = "precision highp float; in vec2 g; out vec4 o; uniform int kind; uniform float alpha, seed, age; uniform vec3 tint;\n"
"float seg(vec2 p,vec2 a,vec2 b){ p-=a; b-=a; return length(p-b*clamp(dot(p,b)/dot(b,b),0.,1.)); }\n"
"float h1(float n){ return fract(sin(n*12.9898)*43758.5453); }\n"
"float zig(float y,float s){ float i=floor(y); return mix(h1(i+s),h1(i+1.+s),y-i)-.5; }\n"
"vec4 lite(vec3 c,float i){ i=max(i,0.)*alpha; float a=min(i,1.); return vec4(mix(c,vec3(1),clamp(i-.7,0.,.9))*a,a); }\n"
"void main(){ vec2 p=g; float r=length(p), d; vec3 c;\n"
" if(kind==13){ vec2 q=p; q.x+=.22*sin(p.y*4.-age*16.+seed)*(p.y+1.)*.5; q.y+=.25; float i=smoothstep(.85,.05,length(q*vec2(1.25,q.y>0.?.75:1.3))); o=lite(mix(vec3(.95,.16,.03),vec3(1.,.72,.16),i),i*i*1.35); return; }\n"
" if(kind==14){ float n=floor(age*22.)*3.7+seed, e=smoothstep(1.08,.9,abs(p.y)), x=zig(p.y*3.+9.,n)*.55+zig(p.y*9.+30.,n+5.)*.16, i=.060/(abs(p.x-x)+.016);\n"
"  float b=zig(p.y*4.+20.,n+11.)*.5+x+(p.y+.2)*.6; i+=.028/(abs(p.x-b)+.014)*step(p.y,.1)*step(-.7,p.y); i=(i-.22)*e*smoothstep(1.1,.8,abs(p.x))*(.6+.4*h1(n)); o=lite(tint,i); return; }\n"
" if(kind==15){ float best=9., side=0.; for(int k=0;k<3;k++){ float a=(float(k)-1.)*.42+(h1(seed+float(k))-.5)*.3, L=k==1?1.05:.62+.2*h1(seed*3.+float(k)); vec2 q=vec2(cos(a)*p.x-sin(a)*p.y,sin(a)*p.x+cos(a)*p.y); float t=q.y/L, w=.17*(t<.72?.75+.35*t:(1.-t)*3.58); float e=max(abs(q.x)-w,-p.y); if(q.y>L) e=1.; if(e<best){ best=e; side=q.x/max(w,.01); } }\n"
"  float a=smoothstep(.012,-.012,best)*alpha; vec3 k=mix(vec3(.36,.66,.92),vec3(.86,.97,1.),smoothstep(-.25,-.15,side)*.55+smoothstep(.45,.5,side)*.45+.25*p.y); k=mix(k,vec3(1),smoothstep(-.05,-.0,best)); o=vec4(min(k,1.)*a*.92,a*.92); return; }\n"
" if(kind==16){ float R=.95, w=.05+.10*alpha; float i=smoothstep(w,0.,abs(r-R+w))*1.1+smoothstep(.55,1.,r)*step(r,R)*.35; o=lite(tint,i); return; }\n"
" if(kind==24){ float i=smoothstep(.16,.0,abs(r-.82))+.55*smoothstep(.12,.0,abs(r-.48))+.35*smoothstep(1.,.0,r); o=lite(tint,i*1.2); return; }\n"
" if(kind==17){ float a=atan(p.y,p.x), i=smoothstep(1.,0.,r); i=i*i*1.1+smoothstep(.42,.26,r)*1.2+.5*smoothstep(.10,.0,abs(r-.62-.10*sin(a*3.+age*9.)))*(.5+.5*sin(a*2.-age*7.)); o=lite(tint,i); return; }\n"
" if(kind==18){ float x=abs(p.x), w=x<.62?.022:x<.70?.022+(x-.62)*1.1:max(0.,(1.08-x)*.29); float e=abs(p.y)-w; float i=smoothstep(.015,-.01,e)*1.6+.45*smoothstep(.16,0.,e)*smoothstep(1.12,.95,x); o=lite(tint,i); return; }\n"
" if(kind==19){ vec2 q=p*5.5/(1.25-.55*r*r); q=abs(q-vec2(1.,1.732)*floor(q/vec2(1.,1.732)+.5)); vec2 q2=abs(fract(p*5.5/(1.25-.55*r*r)/vec2(1.,1.732))*vec2(1.,1.732)-vec2(.5,.866)); float e=min(max(dot(q,vec2(.5,.866)),q.x),max(dot(q2,vec2(.5,.866)),q2.x)); float hexa=smoothstep(.43,.49,e);\n"
"  float sweep=smoothstep(.30,.0,abs(fract(age*.55)*3.-1.5-p.y)); float i=step(r,1.)*(.05+.42*smoothstep(.55,1.,r)+hexa*(.12+.45*sweep+.25*r))+smoothstep(.04,.0,abs(r-.98))*.8; o=lite(tint,i); return; }\n"
" if(kind==20){ float ang=atan(p.y,p.x); float R=.36+.014*sin(ang*5.+1.)+.010*sin(ang*9.); vec2 q=p; float tail=smoothstep(.42-.18*max(q.y,0.),.0,abs(q.x+.08*sin(q.y*9.-age*30.)))*smoothstep(1.1,.0,q.y)*step(-.05,q.y)+smoothstep(.62,.3,r); float a=smoothstep(R+.02,R-.02,r); vec4 f=lite(mix(vec3(1.,.25,.05),vec3(1.,.8,.25),tail),tail*1.2);\n"
"  vec3 k=mix(vec3(.20,.13,.12),vec3(1.,.5,.12),smoothstep(.10,.0,abs(sin(p.x*9.+2.*sin(p.y*7.)))-.05)*.9+smoothstep(.1,-.35,p.y)*.35); o=mix(f,vec4(k*alpha,alpha),a); return; }\n"
" if(kind==21){ float i=smoothstep(.34,.0,abs(p.x))*.55+smoothstep(.05,.0,abs(p.x))*.9+.5*smoothstep(.03,.0,abs(p.x-zig(p.y*6.+20.,floor(age*20.))*.6)); o=lite(tint,i*smoothstep(1.05,.5,abs(p.y))); return; }\n"
" if(kind==23){ float i=smoothstep(1.,.0,r); o=lite(tint,i*i*1.3+smoothstep(.35,.2,r)); return; }\n"
" if(kind==25){ d=min(length(p-vec2(.12,.15))-.74,min(length(p+vec2(.52,.68))-.13,length(p+vec2(.76,.88))-.07)); vec2 q=(p-vec2(.07,.04))/.66; float y=q.y+.22;\n"  // thought bubble with a steaming cup
"  float cup=min(max(abs(q.x)-.50-.10*y,abs(y)-.42),abs(length(vec2(q.x-.60,y))-.22)-.07), steam=max(abs(abs(q.x)-.20-.06*sin(q.y*9.-age*4.))-.05,abs(q.y-.62)-.24), w=fwidth(p.x)*2.;\n"
"  c=mix(vec3(.99,.98,.95),vec3(.72,.70,.68),smoothstep(w,-w,steam)); c=mix(c,vec3(.80,.36,.22)+.12*y,smoothstep(w,-w,cup)); c=mix(c,vec3(.25),smoothstep(-w,w,d)); o=vec4(c,1)*smoothstep(w,-w,d-.05)*alpha; return; }\n"
" if(kind==1||kind==6){ d=1.; for(int i=0;i<6;i++){ float a=float(i)*1.047+seed; d=min(d,length(p-.48*vec2(cos(a),sin(a)))-.36-.08*sin(seed*7.+float(i)*2.)); } d=min(d,r-.5);\n"
"  c=(kind==1?vec3(.62,.74,.22):vec3(.74,.66,.55))*(.8+.25*p.y); o=vec4(c,1)*smoothstep(.02,-.35,d)*alpha*.8; return; }\n"
" if(kind==2){ float rim=smoothstep(.55,.95,r), hi=smoothstep(.22,.05,length(p-vec2(-.4,.42))); float a=smoothstep(1.,.95,r)*(.22+.55*rim)+hi*.7; a=min(a,1.)*alpha; o=vec4(mix(vec3(.70,.88,.95),vec3(1),hi)*a,a); return; }\n"
" if(kind==8){ vec2 q=abs(p)-vec2(.95,.66); float e=max(q.x,q.y), v=floor(mod(seed*3.,3.)), ln=0.;\n"  // floating screen: bars, a dial or lines of text
"  if(v<1.){ float i=floor((p.x+.8)/.27); float h=.15+.85*fract(sin(i*9.1+floor(seed*50.))*43.7); ln=step(abs(fract((p.x+.8)/.27)-.5),.32)*step(-.5,p.y)*step(p.y,-.5+h)*step(abs(p.x),.8); }\n"
"  else if(v<2.){ float R=length(p); ln=smoothstep(.05,.02,abs(R-.45))+smoothstep(.04,.01,abs(R-.27))*step(0.,p.x)+smoothstep(.09,.05,R); }\n"
"  else { float i=floor((p.y+.55)/.22); ln=step(abs(fract((p.y+.55)/.22)-.5),.2)*step(-.8,p.x)*step(p.x,-.3+fract(sin(i*7.3+seed)*91.)*1.1)*step(abs(p.y),.55); }\n"
"  float a=(step(e,0.)*(.30+.62*min(ln,1.))+smoothstep(.07,.0,abs(e)))*alpha; a=min(a,.95); o=vec4(mix(vec3(.05,.42,.62),vec3(.60,.97,1.),min(ln+smoothstep(.06,.0,abs(e)),1.))*a,a); return; }\n"
" if(kind==10){ float a=1.-smoothstep(0.,.10,abs(p.x)*abs(p.y)*4.+r*.095); a=max(a,smoothstep(.3,.0,r))*alpha; o=vec4(vec3(1.,1.,.94)*a,a); return; }\n"
" if(kind==11){ float w=fwidth(p.x)*1.5; vec2 q=vec2(p.x+.14,p.y+.28); float bod=max(abs(q.x)-.50,abs(q.y)-.52); bod=max(bod,length(vec2(max(abs(q.x)-.32,0.),min(q.y+.34,0.)))-.18);\n"  // a mug of coffee, steaming
"  float ear=abs(length(vec2(q.x-.50,(q.y+.02)*.95))-.25)-.075, top=length(vec2(q.x,(q.y-.52)*3.2))-.50, cof=length(vec2(q.x,(q.y-.52)*3.4))-.41, e=min(min(bod,ear),top);\n"
"  vec3 k=mix(vec3(.97,.95,.91),vec3(.74,.70,.66),smoothstep(-.1,.5,q.x)); k=mix(k,vec3(.16,.36,.44),smoothstep(w,-w,abs(q.y+.02)-.13)*step(bod,0.)*step(0.,top)); k=mix(k,vec3(.99),smoothstep(w,-w,top)); k=mix(k,vec3(.20,.10,.055)+.10*smoothstep(-.12,.0,cof),smoothstep(w,-w,cof)); k=mix(k,vec3(.25,.20,.18),smoothstep(-.05,-.02,e));\n"
"  float a=smoothstep(w,-w,e), s=smoothstep(.09,.0,abs(abs(q.x)-.18-.07*sin(p.y*8.-age*4.+q.x)))*smoothstep(.34,.5,p.y)*smoothstep(1.1,.6,p.y)*.55*(1.-a); a*=alpha; s*=alpha; o=vec4(k*a+s,a+s); return; }\n"
" if(kind==12){ float e=9.; for(int i=0;i<4;i++){ float y=-.72+.45*float(i)+.16*sin(p.x*3.2+float(i)*2.1+seed); e=min(e,abs(p.y-y)); } e=max(e-.035,abs(p.x)-.80+.10*sin(p.y*7.)); float a=smoothstep(.03,-.0,e)*alpha; o=vec4(mix(vec3(.05),vec3(.32,.33,.37),smoothstep(.0,-.03,e))*a,a); return; }\n"
" if(kind==9){ float a=atan(p.y,p.x)+seed, R=.66+.26*abs(fract(a*1.7507)*2.-1.); d=(r-R)*.8; c=mix(vec3(1.,.95,.55),vec3(.98,.42,.12),smoothstep(.25,.62,r)); }\n"
" else if(kind==0){ float a=atan(p.x,p.y), k=1.2566; a=abs(mod(a+k*.5,k)-k*.5); vec2 q=r*vec2(cos(a),sin(a)); vec2 A=vec2(.92,0), B=.42*vec2(cos(k*.5),sin(k*.5)), n=normalize(vec2(B.y,A.x-B.x)); d=dot(q-A,n); c=vec3(1.,.80,.16)+.12*p.y; }\n"
" else if(kind==3){ vec2 q=p-vec2(-.28,-.55); q=vec2(q.x*.92+q.y*.38,-q.x*.38+q.y*.92); d=min(length(q*vec2(1.,1.4))-.30,min(seg(p,vec2(-.02,-.5),vec2(-.02,.72))-.075,seg(p,vec2(-.02,.72),vec2(.48,.30))-.11)); c=vec3(.28,.52,.86); }\n"
" else if(kind==4){ vec2 q=vec2(abs(p.x),p.y+.1); d=q.y+q.x>.62?length(q-vec2(.36,.30))-.44:max(q.x+.0-.80,(q.x*1.25-q.y-.78)*.62); d=min(d,length(q-vec2(.36,.28))-.42); c=vec3(.90,.26,.38)+.12*p.y; }\n"
" else if(kind==5){ vec2 q=p+vec2(0,.25); d=q.y>0.?max(abs(q.x)*1.45+q.y*.75-.75,-1.):length(q)-.55; d=min(d,length(q)-.5); c=vec3(.50,.76,.93)+.15*p.y; }\n"
" else { d=min(seg(p,vec2(-.5,.6),vec2(.5,.6)),min(seg(p,vec2(.5,.6),vec2(-.5,-.6)),seg(p,vec2(-.5,-.6),vec2(.5,-.6))))-.13; c=vec3(.93,.93,1.); }\n"
" float w=fwidth(d), a=smoothstep(w,-w,d-.10)*alpha, in_=smoothstep(w,-w,d); o=vec4(mix(c*.28,c,in_)*a,a); }\n";  // dark outline reads on any wallpaper

static int W, H;
static float S;  // pixels per model unit
static GLuint prog, shprog, fxprog, vao, shvao; static int nidx;
static GLint uTint, uPower, uGone, fTint, fAge, uB, uM, uVP, uBreath, uEye, uBlink, uBike, sVP, sGy, sBlob, sFade, fAt, fAng, fKind, fAlpha, fSeed;
static const float CAMD = 10, CAMP = 7;  // camera distance and downward pitch

#ifdef _WIN32
#define GLSL "#version 330 core\n"
#else
#define GLSL "#version 300 es\n"
#endif
static GLuint compile(const char *head, const char *vs, const char *fs) {
    GLuint p = glCreateProgram(); const char *src[2] = {vs, fs};
    for (int i = 0; i < 2; i++) {
        GLuint s = glCreateShader(i ? GL_FRAGMENT_SHADER : GL_VERTEX_SHADER); GLint ok; char log[2000];
        const char *part[2] = {head, src[i]}; glShaderSource(s, 2, part, 0); glCompileShader(s); glGetShaderiv(s, GL_COMPILE_STATUS, &ok);
        if (!ok) { glGetShaderInfoLog(s, sizeof log, 0, log); fprintf(stderr, "shader: %s\n", log); exit(1); }
        glAttachShader(p, s);
    }
    glLinkProgram(p); return p;
}
static void gl_init(void) {
    prog = compile(GLOWS ? GLSL "#define LIT\n" : GLSL, VS_DOG, FS_DOG); shprog = compile(GLSL, VS_SH, FS_SH); fxprog = compile(GLSL, VS_FX, FS_FX);
#define U(v, p, n) v = glGetUniformLocation(p, n)
    U(uTint, prog, "tint"); U(uPower, prog, "power"); U(uGone, prog, "gone"); U(fTint, fxprog, "tint"); U(fAge, fxprog, "age"); U(uB, prog, "B"); U(uM, prog, "M"); U(uVP, prog, "VP"); U(uBreath, prog, "breath"); U(uEye, prog, "eye"); U(uBlink, prog, "blink"); U(uBike, prog, "bike");
    U(sVP, shprog, "VP"); U(sGy, shprog, "gy"); U(sBlob, shprog, "blob"); U(sFade, shprog, "fade");
    U(fAt, fxprog, "at"); U(fAng, fxprog, "ang"); U(fKind, fxprog, "kind"); U(fAlpha, fxprog, "alpha"); U(fSeed, fxprog, "seed");
    GLuint b[3], t[2]; glGenBuffers(3, b); glGenTextures(2, t);
    glGenVertexArrays(1, &vao); glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, b[0]); glBufferData(GL_ARRAY_BUFFER, H0->nvert * 32, verts, GL_STATIC_DRAW);
    glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, b[1]); glBufferData(GL_ELEMENT_ARRAY_BUFFER, H0->nidx * 2, idx, GL_STATIC_DRAW);
    for (int i = 0; i < 5; i++) glEnableVertexAttribArray(i);
    glVertexAttribPointer(0, 3, GL_FLOAT, 0, 32, (void *)0); glVertexAttribPointer(1, 4, GL_BYTE, 1, 32, (void *)12);
    glVertexAttribPointer(2, 2, GL_FLOAT, 0, 32, (void *)16); glVertexAttribIPointer(3, 4, GL_UNSIGNED_BYTE, 32, (void *)24);
    glVertexAttribPointer(4, 4, GL_UNSIGNED_BYTE, 1, 32, (void *)28);
    static const float quad[] = {-1, -1, 1, -1, -1, 1, 1, 1};
    glGenVertexArrays(1, &shvao); glBindVertexArray(shvao);
    glBindBuffer(GL_ARRAY_BUFFER, b[2]); glBufferData(GL_ARRAY_BUFFER, sizeof quad, quad, GL_STATIC_DRAW);
    glEnableVertexAttribArray(0); glVertexAttribPointer(0, 2, GL_FLOAT, 0, 0, 0);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    for (int i = 0; i < 2; i++) {
        glActiveTexture(GL_TEXTURE0 + i); glBindTexture(GL_TEXTURE_2D, t[i]);
        int n = i ? H0->nnrm : H0->ncol;
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB8, n, n, 0, GL_RGB, GL_UNSIGNED_BYTE, i ? texnrm : texcol);
        glGenerateMipmap(GL_TEXTURE_2D);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAX_LEVEL, (int)K->maxmip);
    }
    glUseProgram(prog); glUniform1i(glGetUniformLocation(prog, "col"), 0); glUniform1i(glGetUniformLocation(prog, "nrm"), 1);
#define L(n) glGetUniformLocation(prog, n)
    glUniform2fv(L("lung"), 1, K->breath); glUniform4fv(L("eyes"), 1, K->eyes); glUniform3fv(L("eyer"), 1, K->eyer); glUniform3fv(L("lidc"), 1, K->lid); glUniform2fv(L("nosep"), 1, K->nose);
    glUniform1f(L("floor_"), K->plain ? GROUND : -9);  // long fur flattens against the floor
    glUniform1f(L("plain"), K->plain); glUniform1f(L("strand"), K->strand); glUniform1f(L("sheen"), K->sheen);
    nidx = H0->nidx;
    glClearColor(0, 0, 0, 0);
}

typedef struct { Pose pose; float yaw, height, roll, sink, breath, blink, shadow, brow, aura, slide; V3 hat, bike; } Frame;
static float VPm[16];
static V3 wpos[NB];  // joints in world space, for clicks and the input region
static float groundpx(void) { return .22f * S; }  // ground line above the window's bottom edge
static V3 project(V3 p) {                          // -> window pixels
    float c[4]; for (int i = 0; i < 4; i++) c[i] = VPm[i] * p.x + VPm[4 + i] * p.y + VPm[8 + i] * p.z + VPm[12 + i];
    return v3((c[0] / c[3] * .5f + .5f) * W, (.5f - c[1] / c[3] * .5f) * H, 0);
}
typedef struct { int kind, bone; V3 at, p, v; float age, life, size, seed; } Fx;
static Fx fx[96]; static int nfx;
static const struct { float life, size, grow, rise, spread, gravity; int stuck; } FXK[NKIND] = {
    [STAR] = {1.3f, .085f, 0, 0, 0, 0, 1}, [PUFF] = {1.3f, .10f, .20f, .20f, .35f, 0, 0}, [BUBBLE] = {3, .17f, 0, 0, 0, 0, 1}, [NOTE] = {1.5f, .11f, 0, .55f, .35f, 0, 0},
    [HEART] = {1.4f, .10f, .02f, .5f, .25f, 0, 0}, [DROP] = {.8f, .045f, 0, .5f, .9f, -3, 0}, [DUST] = {.7f, .10f, .16f, .25f, .9f, 0, 0}, [ZED] = {2.2f, .10f, .06f, .40f, .12f, 0, 0},
    [HOLO] = {1.5f, .20f, 0, 0, 0, 0, 1}, [POW] = {.45f, .12f, .16f, 0, 0, 0, 0}, [GLINT] = {.7f, .20f, 0, 0, 0, 0, 1}, [COFFEE] = {4.2f, .135f, 0, 0, 0, 0, 1}, [CABLE] = {3.1f, .36f, 0, 0, 0, 0, 1},
    [FLAME] = {.62f, .11f, .13f, .55f, .16f, 0, 0}, [BOLT] = {.34f, .56f, 0, 0, 0, 0, 1}, [FROST] = {2.5f, .40f, 0, 0, 0, 0, 1}, [RING] = {.75f, .15f, 1.05f, 0, 0, 0, 0}, [ORB] = {1.15f, .19f, .04f, 0, 0, 0, 1}, [SPEAR] = {4.5f, .62f, 0, 0, 0, 0, 1},
    [SHIELD] = {3.4f, .98f, 0, 0, 0, 0, 1}, [METEOR] = {.72f, .30f, 0, 0, 0, 0, 1}, [WARP] = {.62f, .85f, 0, 0, 0, 0, 1}, [ECHO] = {4.3f, .1f, 0, 0, 0, 0, 1}, [SPARK] = {1.1f, .030f, 0, .55f, .14f, 0, 0}, [RIPPLE] = {.95f, .07f, .30f, 0, 0, 0, 0}, [CUP] = {9, .30f, 0, 0, 0, 0, 1}};
static V3 tint = {.16f, .80f, 1}; static float power, gone, echo;  // the color of the power in use, how strong, how far teleported away, how far apart the doubles are
static void powers(float dt, float aura) {
    static const V3 color[NKIND] = {[FLAME] = {1, .36f, .06f}, [BOLT] = {.56f, .42f, 1}, [FROST] = {.45f, .82f, 1}, [SPEAR] = {1, .74f, .22f}, [METEOR] = {1, .40f, .10f}, [WARP] = {.92f, .26f, .95f}, [ECHO] = {.92f, .26f, .95f}};
    V3 to = {.16f, .80f, 1}; float on = .7f * aura; gone = echo = 0;
    for (int i = 0; i < nfx; i++) {
        const Fx *a = &fx[i]; if (a->kind <= CABLE || a->kind == SPARK || a->kind >= RIPPLE) continue;
        on = 1; if (color[a->kind].x) to = color[a->kind];
        if (a->kind == WARP) gone = smooth(0, .22f, a->age) * smooth(a->life, .40f, a->age);
        if (a->kind == ECHO) echo = smooth(0, .4f, a->age) * smooth(a->life, a->life - .4f, a->age);
    }
    float k = 1 - expf(-7 * dt); tint = add(tint, mul(sub(to, tint), k)); power += (on - power) * k;
}
static void emit(const Cue *c) {
    if (nfx == sizeof fx / sizeof *fx) return;
    fx[nfx++] = (Fx){c->kind, c->bone, c->at, {0}, v3(frand(-1, 1) * FXK[c->kind].spread, FXK[c->kind].rise * frand(.7f, 1.3f), 0), 0, FXK[c->kind].life * (c->kind < HOLO ? frand(.85f, 1.15f) : 1), FXK[c->kind].size * (c->kind < COFFEE ? frand(.85f, 1.15f) : c->kind == FLAME || c->kind == SPARK ? frand(.7f, 1.3f) : 1), frand(0, 6.28f)};
}
static void draw_fx(const Q *D, Q body, float slide, float dt) {
    glDisable(GL_DEPTH_TEST); glEnable(GL_BLEND); glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA); glUseProgram(fxprog); glBindVertexArray(shvao);
    glUniform3f(fTint, tint.x, tint.y, tint.z); V3 ahead = rot(body, v3(0, 0, 1)); int kept = 0;
    for (int i = 0; i < nfx; i++) {
        Fx a = fx[i]; int stuck = FXK[a.kind].stuck;
        if (stuck || a.age == 0) a.p = add(wpos[a.bone], rot(qmul(body, D[a.bone]), sub(a.at, J[a.bone])));  // starts on, or stays on, the body
        if (a.kind == FLAME && a.age == 0 && a.bone >= FL) a.v = add(add(a.v, mul(ahead, 1.7f)), v3(0, -.35f, 0));  // from a hand it shoots forward
        if ((a.age += dt) > a.life) continue;
        if (a.kind == ECHO) { fx[kept++] = a; continue; }  // drawn with the body
        float k = a.age / a.life, s = a.size + FXK[a.kind].grow * k, al = smooth(1, .6f, k) * smooth(0, .08f, k), ang = 0;
        if (!stuck) { a.v.y += FXK[a.kind].gravity * dt; a.p = add(a.p, mul(a.v, dt)); if (a.kind == PUFF || a.kind == DUST) a.v = mul(a.v, expf(-2 * dt)); }
        if (!stuck && (a.kind >= FLAME || a.kind == DUST)) a.p.x -= slide;  // light stays where it was left while the pet moves on
        V3 p = a.p; float flat = 1;
        if (a.kind == STAR) { float o = a.age * 5 + a.seed; p = add(p, v3(.34f * cosf(o), .08f + .07f * sinf(o), 0)); s *= .8f + .25f * sinf(o + 4); ang = .5f * sinf(a.age * 6 + a.seed); }
        if (a.kind == BUBBLE) { s *= k < .9f ? .25f + .75f * sinf(k / .9f * 1.571f) : 1 + 6 * (k - .9f); al = k < .9f ? 1 : 1 - (k - .9f) * 10; p = add(p, v3(0, s * .5f, 0)); }
        if (a.kind >= HOLO) al = smooth(0, .12f, a.age) * smooth(a.life, a.life - .2f, a.age);  // props pop in and out quickly
        if (a.kind == GLINT) s *= sinf(k * 3.14f), ang = a.age * 1.5f;
        if (a.kind == HOLO) s *= smooth(0, .18f, a.age);
        if (a.kind == FROST) s *= smooth(0, .22f, a.age) * (.72f + .5f * (a.seed / 6.28f));
        if (a.kind == FROST) p.y = GROUND - .01f;  // grows from the floor, however low the body is
        if (a.kind == DUST) p.y = fmaxf(p.y, GROUND + .02f);
        if (a.kind == RING) flat = .15f, al = smooth(1, .2f, k), p.y = GROUND + .02f;
        if (a.kind == RIPPLE) flat = .15f, al = smooth(1, .15f, k), p.y = GROUND + .01f;
        if (a.kind == FLAME || a.kind == SPARK) al = smooth(1, .5f, k) * smooth(0, .1f, k);
        if (a.kind == METEOR) p = add(p, mul(v3(ahead.x < 0 ? -.62f : .62f, .95f, 0), 1 - k)), ang = ahead.x < 0 ? .58f : -.58f;
        if (a.kind == SPEAR) { V3 u = sub(project(wpos[a.bone]), project(wpos[a.bone - 1])); ang = atan2f(-u.y, u.x) + 1.571f + 6.283f * 3 * smooth(.6f, 1.9f, a.age); s *= smooth(0, .25f, a.age); }
        if (a.kind == CUP) p = add(p, v3(.50f, .44f, 0)), s *= smooth(0, .25f, a.age), p.y = fminf(p.y, GROUND + 2.35f);
        if (a.kind == SHIELD) s *= .85f + .15f * smooth(0, .3f, a.age);
        if (a.kind == NOTE || a.kind == ZED || a.kind == HEART) p.x += .05f * sinf(a.age * 5 + a.seed), ang = .25f * sinf(a.age * 4 + a.seed);
        fx[kept++] = a; V3 q = project(p); if (a.kind == CUP) q.x = fminf(q.x, W - 1.1f * s * S);
        al *= smooth(1.2f * s * S, (1.2f * s + .25f) * S, q.y);  // gone before the window's top edge cuts it off
        if (a.kind == SPARK || a.kind == RIPPLE) al *= smooth(1.2f * s * S, (1.2f * s + .3f) * S, fminf(q.x, W - q.x));
        glUniform4f(fAt, q.x / W * 2 - 1, 1 - q.y / H * 2, 2 * s * S / W, 2 * s * flat * S / H); glUniform1f(fAge, a.age); glUniform1f(fAng, ang); glUniform1i(fKind, a.kind); glUniform1f(fAlpha, al); glUniform1f(fSeed, a.seed);
        glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
    }
    nfx = kept; glDisable(GL_BLEND);
}
static void draw(const Frame *f, float dt) {
    Q D[NB]; V3 P[NB]; fk(&f->pose, D, P); if (ngag) powers(dt, f->aura);
    if (ngag) P[TAIL1] = add(P[TAIL1], f->hat), P[TAIL4] = add(P[TAIL4], rot(D[HEAD], v3(0, f->brow, 0)));  // the hat flies, the brows rise
    float B[NB * 12];
    for (int b = 0; b < NB; b++) {
        V3 X = rot(D[b], v3(1, 0, 0)), Y = rot(D[b], v3(0, 1, 0)), Z = rot(D[b], v3(0, 0, 1)), t = sub(P[b], rot(D[b], J[b]));
        float m[12] = {X.x, Y.x, Z.x, t.x, X.y, Y.y, Z.y, t.y, X.z, Y.z, Z.z, t.z}; memcpy(B + b * 12, m, sizeof m);
    }
    Q o = qmul(ry(f->yaw), rz(f->roll)); V3 X = rot(o, v3(1, 0, 0)), Y = rot(o, v3(0, 1, 0)), Z = rot(o, v3(0, 0, 1));
    V3 t = v3(0, f->height + f->sink, 0);
    float M[16] = {X.x, X.y, X.z, 0, Y.x, Y.y, Y.z, 0, Z.x, Z.y, Z.z, 0, t.x, t.y, t.z, 1};
    for (int b = 0; b < NB; b++) wpos[b] = add(rot(o, P[b]), t);
    // view: pitch about the ground point, then a perspective that keeps S pixels per unit at depth 0
    float c = cosf(RAD(CAMP)), s = sinf(RAD(CAMP)), sx = 2 * S / W, sy = 2 * S / H, y0 = -1 + 2 * groundpx() / H;
    float R[3][4] = {{1, 0, 0, 0}, {0, c, -s, -c * GROUND}, {0, s, c, -s * GROUND}};
    for (int i = 0; i < 4; i++) {
        float vz = -R[2][i] / CAMD + (i == 3), z = -.18f * R[2][i];
        VPm[i * 4] = sx * R[0][i]; VPm[i * 4 + 1] = sy * R[1][i] + y0 * vz; VPm[i * 4 + 2] = z; VPm[i * 4 + 3] = vz;
    }
    glViewport(0, 0, W, H); glDepthMask(1); glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
    if (f->shadow > .01f) {
        float bl[32]; int n = 0;
        for (int l = 0; l < 4; l++) { V3 q = wpos[FL + l * 4 + 3]; float h = clampf(1 - (q.y - GROUND - .06f) * 2.5f, 0, 1); float m[4] = {q.x, q.z, .13f * K->capr, .62f * h}; memcpy(bl + 4 * n++, m, 16); }
        for (int l = 0; l < 2 && f->bike.x > 0; l++) { V3 q = rot(o, v3(0, 0, l ? -.60f : .74f)); float m[4] = {q.x, q.z, .24f, .8f * f->bike.x}; memcpy(bl + 4 * l, m, 16); }  // under its wheels, instead of the hands
        int mid[4] = {ROOT, SPINE, CHEST, HEAD};
        for (int i = 0; i < 4; i++) { V3 q = wpos[mid[i]]; float h = clampf(1.25f - (q.y - GROUND) * .85f, .0f, .8f); float m[4] = {q.x, q.z, (i == 3 ? .26f : .36f) * K->capr, h * (i == 3 ? .7f : 1) + (i < 3 ? .10f : 0)}; memcpy(bl + 4 * n++, m, 16); }
        glDisable(GL_DEPTH_TEST); glUseProgram(shprog); glBindVertexArray(shvao);
        glUniformMatrix4fv(sVP, 1, 0, VPm); glUniform1f(sGy, GROUND); glUniform4fv(sBlob, 8, bl); glUniform1f(sFade, f->shadow * (1 - gone));
        glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
    }
    glEnable(GL_DEPTH_TEST); glUseProgram(prog); glBindVertexArray(vao);
    glUniform4fv(uB, NB * 3, B); glUniformMatrix4fv(uM, 1, 0, M); glUniformMatrix4fv(uVP, 1, 0, VPm);
    glUniform1f(uBreath, f->breath); glUniform3f(uBike, f->bike.x, f->bike.y, RAD(f->bike.z)); glUniform1f(uBlink, f->blink); glUniform3f(uEye, 0, GROUND + CAMD * s, CAMD * c);
    glUniform3f(uTint, tint.x, tint.y, tint.z); glUniform1f(uPower, power);
    for (int i = -1; echo > 0 && i < 2; i += 2) {  // the doubles, half made of light
        M[12] = t.x + i * .78f * echo; M[14] = t.z - .35f; glUniformMatrix4fv(uM, 1, 0, M); glUniform1f(uGone, .30f + .6f * (1 - echo)); glDrawElements(GL_TRIANGLES, nidx, GL_UNSIGNED_SHORT, 0);
        M[12] = t.x; M[14] = t.z; glUniformMatrix4fv(uM, 1, 0, M);
    }
    glUniform1f(uGone, gone); glDrawElements(GL_TRIANGLES, nidx, GL_UNSIGNED_SHORT, 0);
    if (nfx) draw_fx(D, o, f->slide, dt);
}

#include "remind.c"

// ---------------------------------------------------------------- behaviour
static struct {
    int st, dir, step, landed, follow, stay, gag;
    float t, dur, x, y, vx, vy, tx;         // x,y: ground point on screen, pixels
    float yaw, vyaw, tyaw, gait, run, phase, height, clock;
    unsigned long perch, skip, leap;        // the window it stands on, ignores while falling, wants to jump onto
    float lx, ly, lw; int px, py;           // the free stretch of that window's top edge, and where the window was
    float energy, fond, fuss, sulk; int hello, nudge;  // moods: 0..1, 0..1, recent bother, seconds left of sulking, wants to greet you, to suggest a break
    unsigned long to; int want, part, answered; float social;  // the pet it plays with, at what, how far along; seconds until the next idea
    float cute, wag, wagamp, blink, nextblink, lookx, looky, glance, glanceyaw, ear, vear, attention, swing, vswing;
    Post p, v;
} d;
static float refresh = 60;
static int curx, cury;

enum { OFF, WORK, REST };
static int focus, work_for = 25 * 60, rest_for = 5 * 60; static long long focus_end;  // the focus timer
static int noise;  // sound wanted
static void speak(void);
static Rem tell; static int telling;  // a reminder to bring (id -1: from the focus timer), and whether its bubble is open
static int chatty;  // SNOUTLING_LOG is set: tell the tests what happens
static void go(int st, float dur) { if (chatty) fprintf(stderr, "state %s\n", names[st]); d.st = st; d.t = 0; d.dur = dur; d.landed = 0; }
static void go_to(float x, int st) { d.tx = x; d.dir = x > d.x ? 1 : -1; go(st, 30); }

typedef struct { int x, y, w, h; } Rect;
static Rect areas[8]; static int nareas;
static Rect area_at(float x) {
    int best = 0; float bd = 1e9f;
    for (int i = 0; i < nareas; i++) {
        float e = x < areas[i].x ? areas[i].x - x : x > areas[i].x + areas[i].w ? x - areas[i].x - areas[i].w : 0;
        if (e < bd) bd = e, best = i;
    }
    return areas[best];
}
// Windows it can stand on, and the other pets. The platform files fill these in.
typedef struct { int x, y, w; unsigned long id; } Ledge;
static Ledge ledges[64]; static int nledges;
enum { GREET = 1, CHASE, NAP };
typedef struct { unsigned long id, to; int x, y, st, dir, want; } Mate;
static Mate mates[16]; static int nmates; static unsigned long self;
static int hour = 12;
static float heat; static int hot, weak, breaks, act_hot, act_weak;  // the computer: how busy lately, too busy, battery nearly empty; break reminders wanted

static float floor_at(float x) { if (d.perch) return d.ly - .02f * S; Rect r = area_at(x); return r.y + r.h - .10f * S; }  // leaves room for the paws nearest the viewer
static void bounds(float *lo, float *hi) {
    if (d.perch) { *lo = d.lx + .35f * S; *hi = d.lx + d.lw - .35f * S; return; }
    *lo = 1e9f; *hi = -1e9f;
    for (int i = 0; i < nareas; i++) *lo = fminf(*lo, areas[i].x + .8f * S), *hi = fmaxf(*hi, areas[i].x + areas[i].w - .8f * S);
}
static void gag(int i) { d.gag = i; go(GAG, gags[i].dur); }
static const float span[NSTATE][2] = {[IDLE] = {3, 7}, [SIT] = {5, 12}, [LIE] = {8, 16}, [BOW] = {2.4f, 2.4f}, [PAW] = {3.2f, 3.2f}, [SHAKE] = {1.3f, 1.3f}, [SNIFF] = {3, 5},
    [JUMP] = {1.05f, 1.05f}, [SPIN] = {1.5f, 1.5f}, [BELLY] = {5.5f, 5.5f}, [PET] = {3, 3}, [GROOM] = {5, 9}};
static int pick_gag(int tapped, int avoid) {
    float sum = 0, r; for (int i = 0; i < ngag; i++) sum += i == avoid ? 0 : tapped ? gags[i].trick : gags[i].wander;
    r = frand(0, sum); for (int i = 0; i < ngag; i++) { float w = i == avoid ? 0 : tapped ? gags[i].trick : gags[i].wander; if (w > 0 && (r -= w) <= 0) return i; }
    return G_SHOW;
}
static void act(int st) {
    if (ngag && (st == CUTE || st == BOW)) gag(st == BOW && d.st == SLEEP ? G_WAKE : pick_gag(0, d.gag));  // stretches after a nap, otherwise clowns about
    else if (st == SLEEP) go(st, frand(K->napmin, K->napmax));
    else if (st == CUTE && clips[C_CUTE].nf) go(st, clips[C_CUTE].dur);
    else go(st, frand(span[st][0], span[st][1]));
}
static int pick(const float *w, int avoid) {
    float sum = 0; for (int i = 0; i < NSTATE; i++) sum += i == avoid ? 0 : w[i];
    float r = frand(0, sum); for (int i = 0; i < NSTATE; i++) if (i != avoid && w[i] > 0 && (r -= w[i]) <= 0) return i;
    return IDLE;
}
static int riding(void) { static const Gag *of; static int r = -1; if (of != gags) of = gags, r = gag_named("ride"); return r; }  // the clip on the motorcycle, -1 if it has none
static void show_off(void) { if (ngag) gag(G_SHOW); else act((int)K->dbl); }  // double tap, and the trick in the menu
static int left_behind(void) { return d.follow && fabsf(curx - d.x) > 1.6f * S; }
static char heard[400];  // what it has done so far, for the self-test
static void say(const char *what) { if (!strstr(heard, what)) snprintf(heard + strlen(heard), sizeof heard - strlen(heard), "%s,", what); if (chatty) fprintf(stderr, "does %s\n", what); }

// ---- windows as places to be
static void add_ledge(int x0, int x1, int y, unsigned long id) {  // keeps only what has room for the pet
    Rect a = area_at((x0 + x1) / 2.f); x0 = fmaxf(x0, a.x + .45f * S); x1 = fminf(x1, a.x + a.w - .45f * S);
    if (nledges < 64 && x1 - x0 > 1.4f * S && y - a.y > 1.75f * S && a.y + a.h - y > .6f * S) ledges[nledges++] = (Ledge){x0, y, x1 - x0, id};
}
// Adds the parts of a window's top edge that no window above it covers. 'win' lists x, y, w, h, topmost first.
static void add_window(const Rect *win, int n, unsigned long id) {
    int cut[66][2], k = 1; Rect w = win[n]; cut[0][0] = w.x; cut[0][1] = w.x + w.w;
    for (int i = 0; i < n; i++) {
        if (win[i].y > w.y + 6 || win[i].y + win[i].h <= w.y) continue;
        for (int c = 0, m = k; c < m; c++) {
            int a = win[i].x, b = a + win[i].w, x0 = cut[c][0], x1 = cut[c][1]; if (b <= x0 || a >= x1) continue;
            cut[c][1] = a > x0 ? a : x0; if (b < x1 && k < 66) { cut[k][0] = b; cut[k++][1] = x1; }
        }
    }
    for (int c = 0; c < k; c++) add_ledge(cut[c][0], cut[c][1], w.y, id);
}
static void drop(void) { d.perch = 0; d.skip = 0; if (d.st != HELD) { go(IDLE, 1.6f); d.vear = 400; } say("fall"); }  // the window went away
static void settle(void) {  // after the windows were read again
    if (!d.perch) return;
    for (int i = 0; i < nledges; i++) if (ledges[i].id == d.perch && d.x > ledges[i].x - .1f * S && d.x < ledges[i].x + ledges[i].w + .1f * S) {
        float lo, hi; d.lx = ledges[i].x; d.lw = ledges[i].w; bounds(&lo, &hi); d.tx = clampf(d.tx, lo, hi); return;
    }
    drop();
}
static void ride(int there, int x, int y) {  // moves along with the window under its paws
    float dx = x - d.px, dy = y - d.py; if (!d.perch) return;
    if (!there || fabsf(dx) > .9f * S || fabsf(dy) > .9f * S) { drop(); return; }
    if (dx || dy) { d.x += dx; d.tx += dx; d.lx += dx; d.y += dy; d.ly += dy; d.px = x; d.py = y; d.attention = 2; }
}
static int ledge_now(unsigned long id, int *x, int *y);  // where that window's top left corner is; 0 if it is gone
static int (*where)(unsigned long, int *, int *) = ledge_now;
static void land_on(float y0) {  // falling from y0 to d.y: is there a window in between?
    const Ledge *l = 0; for (int i = 0; i < nledges; i++) { const Ledge *q = &ledges[i]; float y = q->y - .02f * S;
        if (q->id != d.skip && d.x > q->x + .2f * S && d.x < q->x + q->w - .2f * S && y0 <= y + .5f && d.y >= y && (!l || q->y < l->y)) l = q; }
    if (!l || !where(l->id, &d.px, &d.py)) return;
    d.perch = l->id; d.lx = l->x; d.lw = l->w; d.ly = l->y; say("perch");
    float lo, hi; bounds(&lo, &hi); d.tx = clampf(d.tx, lo, hi);
}
static void hop_down(void) { d.skip = d.perch; d.perch = 0; d.vy = -2.2f * S; d.vx = d.dir * 1.2f * S; go(IDLE, 1.2f); say("hop down"); }
static void leap(void) {
    unsigned long id = d.leap; d.leap = 0; go(IDLE, 1.5f);
    for (int i = 0; i < nledges; i++) if (ledges[i].id == id && d.x > ledges[i].x + .3f * S && d.x < ledges[i].x + ledges[i].w - .3f * S && ledges[i].y < d.y) { d.vy = -sqrtf(2 * 9 * S * (d.y - ledges[i].y + .3f * S)); say("leap"); return; }
}
static int climb(void) {
    int n = 0; float lo, hi, to = 0; bounds(&lo, &hi);
    for (int i = 0; i < nledges; i++) {
        const Ledge *l = &ledges[i]; float a = fmaxf(l->x + .6f * S, lo), b = fminf(l->x + l->w - .6f * S, hi), up = d.y - l->y;
        if (a > b || up < .4f * S || up > 7 * S || fabsf(clampf(d.x, a, b) - d.x) > 14 * S || fabsf(floor_at(a) - d.y) > 2) continue;
        if (rand() % ++n == 0) d.leap = l->id, to = frand(a, b);
    }
    if (n) go_to(to, WALK);
    return n;
}

// ---- company
static const Mate *mate(unsigned long id) { for (int i = 0; i < nmates; i++) if (mates[i].id == id) return &mates[i]; return 0; }
static int level(const Mate *m) { return fabsf(m->y - d.y) < .4f * S && m->st != HELD; }
static const Mate *nearest(float far) {
    const Mate *b = 0; for (int i = 0; i < nmates; i++) if (level(&mates[i]) && fabsf(mates[i].x - d.x) < far) far = fabsf(mates[i].x - d.x), b = &mates[i];
    return b;
}
static void beside(const Mate *m, float gap, int st) { float lo, hi; bounds(&lo, &hi); float x = m->x + (d.x > m->x ? gap : -gap) * S; if (x < lo || x > hi) x = 2 * m->x - x; go_to(clampf(x, lo, hi), st); }
static void face(const Mate *m) { d.dir = m->x > d.x ? 1 : -1; }
static int invite(void) {
    const Mate *m = d.social <= 0 ? nearest(16 * S) : 0; if (!m || m->want || m->to) return 0;
    d.social = frand(20, 50); d.to = m->id; d.part = 0;
    if (m->st == SLEEP) { if (d.energy > .92f) { d.to = 0; return 0; } d.want = NAP; say("nap together"); beside(m, 1.5f, WALK); }
    else if (d.energy > .3f && frand(0, 1) < .5f) { d.want = CHASE; say("chase"); face(m); act(BOW); }
    else { d.want = GREET; say("greet"); beside(m, 1.7f, WALK); }
    return 1;
}
static int play(void) {  // the next part of what it started; 0 when done
    const Mate *m = mate(d.to); int part = d.part++; float lo, hi; bounds(&lo, &hi);
    if (m && level(m)) {
        if (d.want == CHASE && part == 0) { go_to(d.x - lo > hi - d.x ? lo : hi, RUN); return 1; }
        if (d.want != CHASE && fabsf(m->x - d.x) > 2.6f * S) { if (part < 3) { beside(m, 1.6f, WALK); return 1; } }
        else if (d.want == GREET && part < 5) { d.part = part < 4 ? 4 : 5; face(m); d.wagamp = 1; act(part < 4 ? SNIFF : K->tricks[PAW] > 0 ? PAW : BOW); if (part >= 4) d.want = 0, d.to = 0; return 1; }
        else if (d.want == NAP) { d.want = 0; d.to = 0; face(m); d.energy = fminf(d.energy, .3f); act(SLEEP); return 1; }
    }
    d.want = 0; d.to = 0; return 0;
}
static void answer(void) {  // another pet wants to play with this one
    const Mate *m = 0; for (int i = 0; i < nmates; i++) if (mates[i].to == self && mates[i].want && level(&mates[i])) m = &mates[i];
    if (!m) { d.answered = 0; return; }
    if (d.want) { if (self > m->id) return; d.want = 0; d.to = 0; }  // both asked at once
    if (d.st == HELD || d.st == SLEEP || d.follow || d.stay || d.sulk > 0 || tell.id || focus == WORK) return;
    d.social = fmaxf(d.social, 12); d.leap = 0; float gap = fabsf(m->x - d.x);
    if (m->want == CHASE) {
        if (m->st == RUN && gap > 1.8f * S && d.st != RUN) { say("run after"); beside(m, 1.5f, RUN); }
        else if (m->st == RUN && d.st == RUN) { float lo, hi; bounds(&lo, &hi); d.tx = clampf(m->x - m->dir * 1.5f * S, lo, hi); }
    } else if (m->want == GREET) {
        if (d.st == WALK || d.st == RUN) go(IDLE, 4);
        if (d.st == IDLE || d.st == SIT || d.st == LIE) { face(m); d.t = fminf(d.t, d.dur - .5f); if (gap < 2.6f * S && !d.answered) { d.answered = 1; d.wagamp = 1; act(frand(0, 1) < .5f ? SNIFF : BOW); } }
    }
}

static int night(void) { return weak || hour >= 22 || hour < 6; }  // or the battery is nearly empty
static void think(void) {  // choose what to do next
    float lo, hi; bounds(&lo, &hi); int up = d.perch != 0;
    if (d.leap && d.st == IDLE && !up) { leap(); return; }
    if (d.nudge && d.stay) d.hello = 9;  // suggests the break from where it is
    if (d.hello || left_behind()) {
        if (d.hello < 9 && up && (curx < lo || curx > hi)) { hop_down(); return; }
        if (fabsf(curx - d.x) > 1.6f * S && (!d.hello || d.hello++ < 3)) { go_to(clampf(curx, lo, hi), d.hello || fabsf(curx - d.x) > 5 * S ? RUN : WALK); return; }
        if (d.nudge && tell.id) { d.nudge = d.hello = 0; d.wagamp = 1; d.attention = 8; telling = 1; act(ngag ? IDLE : SIT); return; }
        if (d.nudge) { d.nudge = d.hello = 0; d.wagamp = 1; d.attention = 8; int b = ngag ? TAIL4 : HEAD; emit(&(Cue){0, CUP, b, J[b]}); speak(); if (ngag) gag(G_WAKE); else act(BOW); return; }
        if (d.hello) { d.hello = 0; d.wagamp = 1; d.attention = 8; act(K->tricks[JUMP] > 0 ? JUMP : (int)K->dbl); return; }
    }
    if (telling) { act(ngag ? IDLE : SIT); return; }  // waits for an answer
    if (focus == WORK) { go(SLEEP, 3600); return; }  // naps so you can work
    if (d.want && play()) return;
    if (d.sulk > 0) { go(LIE, d.sulk + 1); return; }
    if (d.st == SLEEP) { act(BOW); return; }  // stretch after a nap
    const Mate *m = nearest(1.1f * S);
    if (m && self < m->id && !d.stay) { beside(m, 1.4f, WALK); return; }  // two pets in one place
    float tired = clampf(1.5f - d.energy + (night() ? .5f : 0), .5f, 2);
    if (d.st == LIE && !d.follow && focus != REST && frand(0, 1) < K->lie_sleep * tired) { act(SLEEP); if (night()) d.dur *= 1.8f; return; }
    if (d.st == SIT && frand(0, 1) < K->sit_lie * tired) { act(LIE); return; }
    if (!d.stay && !d.follow) {
        if (invite()) return;
        if (up && frand(0, 1) < .22f) { hop_down(); return; }
        if (!up && d.energy > .25f && frand(0, 1) < .2f && climb()) return;
        if (!up && frand(0, 1) < .16f * d.fond && fabsf(curx - d.x) > 3 * S) { say("come to you"); go_to(clampf(curx, lo, hi), WALK); d.wagamp = 1; return; }
    }
    float w[NSTATE]; for (int i = 0; i < NSTATE; i++) w[i] = K->wander[i] * (i == RUN || i == JUMP || i == SPIN ? 2.2f - 1.1f * tired : i == SIT || i == LIE || i == SLEEP ? tired : 1);
    int n = pick(w, d.st == GROOM || d.st == CUTE ? d.st : -1);
    if (hot && (n == RUN || n == JUMP || n == SPIN)) n = SIT;
    if (((d.stay || d.follow) && (n == WALK || n == RUN)) || ((d.follow || focus == REST) && n == SLEEP)) n = IDLE;  // awake with you in a break
    if (n == WALK) go_to(clampf(d.x + (frand(0, 1) < .5f ? -1 : 1) * frand(2.5f, 9) * S, lo, hi), WALK);
    else if (n == RUN) go_to(frand(lo, hi), RUN);
    else act(n);
}
static void bothered(float how) {  // too much at once and it runs off
    d.want = 0; d.to = 0; d.leap = 0; d.hello = d.nudge = 0;
    if ((d.fuss += how) < 7) return;
    float lo, hi; bounds(&lo, &hi); d.fuss = 0; d.sulk = 15; d.follow = 0; d.wagamp = 0; say("sulk"); go_to(curx > d.x ? lo : hi, RUN);
}
static void tapped(int head) {
    d.wagamp = 1; d.attention = 6; d.fond = fminf(d.fond + (head ? .04f : .015f), 1);
    if (d.st == SLEEP) { if (ngag) gag(G_WAKE); else go(IDLE, 1.6f); d.vear = 400; bothered(1); return; }  // startled awake
    if (head) d.sulk = 0, d.fuss = 0;
    static int last = -1; if (ngag && !head) gag(riding() >= 0 && !(d.st == GAG && d.gag == riding()) ? riding() : pick_gag(1, d.gag)); else act(head ? PET : (last = pick(K->tricks, last)));
    if (!head) bothered(1);
}
static float spring(float x, float *v, float target, float w, float dt) {  // critically damped, stable for any dt
    float e = expf(-w * dt), a = x - target, b = *v + w * a;
    *v = (*v - w * b * dt) * e; return target + (a + b * dt) * e;
}
static void carry(float x, float y, float dt) {  // held by the pointer; the speed is kept for throwing
    float lo, hi, k = 1 - expf(-12 * dt); bounds(&lo, &hi); x = clampf(x, lo, hi); y = fminf(y, floor_at(x));
    d.vx += ((x - d.x) / dt - d.vx) * k; d.vy += ((y - d.y) / dt - d.vy) * k; d.x = x; d.y = y;
}
static int calm(void) { return d.gait < .02f && d.height <= 0 && d.y >= floor_at(d.x) - .5f; }

static Pose gag_pose(float dt, int air, Extra *out) {  // the current clip, eased in from whatever was on screen before
    static const int job[NSTATE] = {[SIT] = G_SIT, [LIE] = G_SIT, [SLEEP] = G_SLEEP, [HELD] = G_HELD, [PET] = G_PET};
    static Pose from, shown; static Extra xfrom, xshown; static int cur = -1; static float t, blend;
    int g = air && d.st != HELD ? G_FALL : d.st == GAG ? d.gag : job[d.st]; float was = t;
    if (g != cur || (d.st == GAG && d.t < t && !gags[g].loop)) blend = cur < 0 ? 1 : 0, from = shown, xfrom = xshown, cur = g, t = was = 0;
    else t += dt;
    const Gag *a = &gags[g]; const Clip *c = &gclip[g].c;
    if (a->loop && t >= a->dur) t = fmodf(t, a->dur), was = 0;
    for (int i = a->cue; i < a->cue + a->ncue; i++) if (cuelist[i].t >= was && cuelist[i].t < t) emit(&cuelist[i]);
    float f = a->loop ? t / a->dur * a->nf : fminf(t / a->dur, 1) * (a->nf - 1), k = f - floorf(f); int i = (int)f % a->nf, j = a->loop ? (i + 1) % a->nf : i + 1 < a->nf ? i + 1 : i;
    for (int b = 0; b < NB; b++) shown.q[b] = nlerp(c->q[i * NB + b], c->q[j * NB + b], k);
    shown.root = add(mul(c->root[i], 1 - k), mul(c->root[j], k));
    blend = fminf(blend + dt / .22f, 1); float m = smooth(0, 1, blend);
    if (m < 1) { Pose n = shown; shown = from; mix_pose(&shown, &n, m); }
    const float *u = (const float *)&gclip[g].x[i], *v = (const float *)&gclip[g].x[j], *o = (const float *)&xfrom; float *w = (float *)&xshown;
    for (int e = 0; e < 7; e++) w[e] = o[e] + (u[e] + (v[e] - u[e]) * k - o[e]) * m;
    if (m >= 1) for (int e = 0; e < 7; e++) w[e] = u[e] + (v[e] - u[e]) * k;
    *out = xshown; return shown;
}

static Frame update(float dt) {
    d.t += dt; d.clock += dt; d.attention -= dt;
    float ground = floor_at(d.x), c = d.clock, wagto = .12f, w = 7, holdlook = 1;
    Post g; const float *base = STAND; int moving = 0, air = 0;
    if (d.st == HELD) d.perch = 0;
    d.social -= dt; d.sulk = fmaxf(d.sulk - dt, 0); d.fuss = fmaxf(d.fuss - dt / 5, 0); d.fond = clampf(d.fond - dt / 1e5f, .1f, 1);
    d.energy = clampf(d.energy + (d.st == SLEEP ? dt / 200 : d.st == RUN || d.st == JUMP || d.st == SPIN ? -dt / 150 : -dt / 1500), 0, 1);
    answer(); ground = floor_at(d.x);
    int aloft = ngag && d.st != HELD && (d.y < ground - .5f || d.vy < 0); if (aloft) d.t = fminf(d.t, d.dur);  // two-legged pets wait for the landing before the next idea
    if (d.st != HELD && !aloft && (d.t > d.dur || (d.leap && d.st == IDLE) || (left_behind() && d.t > .4f && (d.st == IDLE || d.st == SIT || d.st == LIE || d.st == GROOM)))) think();

    switch (d.st) {
    case IDLE: d.tyaw = d.dir * 48; break;
    case SIT: base = K->post[P_SIT]; d.tyaw = d.dir * 38; wagto = .25f; break;
    case LIE: base = K->post[P_LIE]; d.tyaw = d.dir * 58; w = 4.5f; break;
    case SLEEP: base = K->post[P_SLEEP]; d.tyaw = d.dir * 58; w = 3; wagto = 0; holdlook = 0; break;
    case BOW: base = K->post[P_BOW]; d.tyaw = d.dir * 62; wagto = .9f; break;
    case PAW: base = K->post[P_SIT]; d.tyaw = d.dir * 24; break;
    case SNIFF: base = K->post[P_SNIFF]; d.tyaw = d.dir * 66; holdlook = 0; break;
    case JUMP: base = d.t < .22f ? K->post[P_CROUCH] : d.t < .72f ? K->post[P_AIR] : K->post[P_CROUCH]; w = 18; wagto = 1; if (d.t > .82f) base = STAND, w = 9; break;
    case SPIN: d.tyaw = d.dir * 60; wagto = 1; moving = 1; break;
    case GROOM: base = K->post[P_GROOM]; d.tyaw = d.dir * 34; holdlook = 0; break;
    case CUTE: d.tyaw = d.dir * 40; holdlook = 0; w = 5; break;
    case BELLY: base = K->post[P_BELLY]; d.tyaw = d.dir * 64; w = 5; wagto = .5f; holdlook = 0; break;
    case PET: d.tyaw = d.dir * 26; wagto = 1; break;
    case HELD: base = K->post[P_HELD]; d.tyaw = d.dir * 55; wagto = .3f; break;
    case WALK: case RUN: d.tyaw = d.dir * 82; wagto = d.st == RUN ? .15f : .3f; break;
    case GAG: d.tyaw = d.dir * gags[d.gag].yaw; holdlook = 0; break;
    }
    if (d.st == SLEEP && ngag) d.tyaw = d.dir * gags[G_SLEEP].yaw;
    memcpy(g, base, sizeof g);

    // travel: whole pixels per refresh, so motion is perfectly even
    d.step = 0;
    if ((d.st == WALK || d.st == RUN) && fabsf(d.yaw - d.tyaw) < 35) {
        if (d.follow) { float lo, hi; bounds(&lo, &hi); d.tx = clampf(curx, lo, hi); }
        d.dir = d.tx > d.x ? 1 : -1;  // a throw may have carried it past the target
        float left = fabsf(d.tx - d.x), cruise = d.st == RUN ? K->runv : K->walkv;
        float v = cruise * smooth(0, d.st == RUN ? .5f : .3f, d.t) * clampf(left / (S * (d.st == RUN ? 1.6f : .35f)), .3f, 1);
        d.step = (int)fmaxf(1, roundf(v * S / refresh));
        moving = 1;
        float nx = d.x + d.dir * d.step, nf = floor_at(nx + d.dir * .5f * S);
        if (nf < ground - 2 && d.y >= ground) d.vy = -sqrtf(2 * 9 * S * (ground - nf + .35f * S));  // hop up to a higher screen edge
        if (floor_at(nx) >= d.y - 2) d.x = nx;  // else wait at the edge until the hop is high enough
        if (left <= d.step) d.x = d.tx, go(IDLE, d.leap || d.want || d.hello ? .15f : frand(1, 4));
        ground = floor_at(d.x);
    }
    float pxs = d.step * refresh / S, turning = clampf(fabsf(d.tyaw - d.yaw) / 40, 0, 1);
    if (d.st == SPIN) turning = 1;
    float togait = d.step ? 1 : (base == STAND && d.st != JUMP) ? turning * .7f : 0;
    if (ngag && d.st != IDLE && d.st != WALK && d.st != RUN) togait = 0;
    if (aloft) togait = 0;  // nothing to step on
    d.gait += (togait - d.gait) * (1 - expf((aloft ? -22 : -9) * dt));
    d.run += ((pxs > 3) - d.run) * (1 - expf(-8 * dt));
    const Clip *wk = &clips[0], *rn = &clips[1];
    float rate = d.step ? (pxs > 3 ? clampf(pxs / rn->speed, .55f, 1.3f) / rn->dur : pxs / wk->speed / wk->dur) : 1.1f;
    d.phase = fmodf(d.phase + rate * dt, 1);

    // facing
    if (d.st == SPIN) {
        float k = smooth(0, d.dur - .25f, d.t); d.yaw = d.dir * 60 + d.dir * 360 * k; d.vyaw = 0;
        if (d.t + dt > d.dur - .2f) d.yaw = d.dir * 60;
    } else d.yaw = spring(d.yaw, &d.vyaw, d.tyaw, 7.5f, dt);

    // falling, thrown, hopping between screens
    if (d.st != HELD) {
        if (d.y < ground - .5f || d.vy < 0) {
            float y0 = d.y; air = 1; d.vy += 9 * S * dt; d.y += d.vy * dt; d.x += d.vx * dt;
            if (floor_at(d.x) < ground - 2 && d.y > floor_at(d.x)) d.x -= d.vx * dt, d.vx *= -.4f;  // the side of a screen that sits higher
            memcpy(g, K->post[P_AIR], sizeof g); w = 12;
            float lo, hi; bounds(&lo, &hi); if (d.x < lo || d.x > hi) d.x = clampf(d.x, lo, hi), d.vx *= -.4f;
            if (d.vy > 0) land_on(y0);
            if (d.y >= floor_at(d.x) && d.vy > 0) { d.skip = 0; d.v[RY] = -clampf(d.vy / S, 0, 7) * .9f; d.vear += 300; d.y = floor_at(d.x); if (ngag && d.vy > 3.2f * S) gag(G_LAND); d.vy = d.vx = 0; air = 0; }
        } else d.y = ground, d.vy = d.vx = 0;
    }
    static float wheels; float rolled = 0;
    if (d.st == GAG && d.gag == riding() && !air) {  // along the screen and back; he slows down, turns around and goes on, all by how far he is turned
        float lo, hi; bounds(&lo, &hi); float v = 3.6f * smooth(1.2f, 2.2f, d.t) * smooth(6.9f, 6, d.t); int room = hi - lo > 2.5f * S && !d.stay;
        if (d.t < .1f && room) d.dir = d.x < (lo + hi) / 2 ? 1 : -1;
        if (room && v > 0) {
            float ahead = d.x + d.dir * .9f * S; if (d.t < 6 && (ahead < lo || ahead > hi || fabsf(floor_at(ahead) - d.y) > 2)) d.dir = -d.dir;
            rolled = roundf(v * S / refresh * clampf(d.yaw / 70, -1, 1)); float nx = clampf(d.x + rolled, lo, hi); if (fabsf(floor_at(nx) - d.y) > 2) nx = d.x;
            rolled = nx - d.x; d.x = nx;
        }
        wheels = fmodf(wheels + (room ? fabsf(rolled) / S : v * dt) / .255f, 6.2832f);  // no room, or told to stay: the wheels spin on the spot
    }
    d.height = 0;
    if (d.st == JUMP && d.t > .22f && d.t < .76f) { float k = (d.t - .22f) / .54f; d.height = K->jumpv * k * (1 - k); }
    if (d.st == JUMP && d.t >= .76f && !d.landed) d.landed = 1, d.v[RY] = -3, d.vear += 250;

    // overlays on the posture
    if (d.st == PAW && d.t > .5f && d.t < d.dur - .5f) {
        float k = .5f + .5f * sinf((d.t - .5f) * 7);
        float *a = g + (d.dir > 0 ? LFR : LFL); a[0] = .62f + .14f * k; a[1] = .34f; a[2] = -60 - 35 * k; g[RZ] -= .05f; g[TILT] = -9 * d.dir; w = 9;
    }
    if (d.st == GROOM) {  // the posture lifts the left forepaw; use the one nearest the viewer
        if (d.dir > 0) for (int i = 0; i < 4; i++) { float x = g[LFL + i]; g[LFL + i] = g[LFR + i]; g[LFR + i] = x; }
        g[TILT] = -8 * d.dir; g[NYAW] = -10 * d.dir; g[EYE] = .7f;
    }
    if (d.st == SNIFF) g[NYAW] = 16 * sinf(d.t * 1.9f), g[HD] += 5 * sinf(d.t * 15) * (sinf(d.t * 2.3f) > 0);
    if (d.st == PET) g[TILT] = 13 * sinf(d.t * 2.2f), g[NK1] = -6, g[HD] = -5, g[EYE] = .75f * smooth(.2f, .5f, d.t) * smooth(d.dur, d.dur - .4f, d.t);
    if (base == STAND && !d.step) g[RY] -= .012f + .010f * sinf(c * .7f), g[RZ] += .018f * sinf(c * .43f);  // weight shifts
    for (int i = 0; i < NP; i++) d.p[i] = spring(d.p[i], &d.v[i], g[i], i == EYE ? 9 : w, dt);

    Post q; memcpy(q, d.p, sizeof q);
    if (d.st == GROOM && d.t > .8f) {  // short licks with pauses
        float k = sinf(d.t * 9) * smooth(-.3f, .1f, sinf(d.t * 1.1f + 1)); int a = d.dir > 0 ? LFR : LFL;
        q[HD] += 7 * k; q[NK2] += 3 * k; q[a] += .012f * k;
    }
    if (d.st == BELLY && d.t > .6f) for (int l = 0; l < 4; l++) q[LFL + l * 4] += .05f * sinf(d.t * 5 + l * 1.7f), q[LFL + l * 4 + 2] += 9 * sinf(d.t * 5 + l * 1.7f + .6f);
    d.swing = spring(d.swing, &d.vswing, d.st == HELD ? clampf(-d.vx * d.dir / S * .035f, -.3f, .3f) : 0, 9, dt);
    for (int l = 0; l < 4; l++) q[LFL + l * 4 + 1] += d.swing;
    if (d.st == HELD) for (int l = 0; l < 4; l++) q[LFL + l * 4 + 1] += .035f * sinf(c * 6 + l * 1.6f);

    Extra ex = {0}; Frame f = {.pose = ngag ? gag_pose(dt, air, &ex) : solve(q)}; Pose *p = &f.pose;
    if (d.gait > .003f) {
        Pose a = clip_at(wk, d.phase);
        if (d.run > .003f) { Pose b = clip_at(rn, d.phase); mix_pose(&a, &b, d.run); }
        mix_pose(p, &a, smooth(0, 1, d.gait));
    }
    if (GLOWS) {  // its lights brighten on the move: it lights the floor at every step and leaves motes of light behind
        static float aura, mote, was; int on = d.step && !aloft;
        aura += (on - aura) * (1 - expf((on ? -5 : -3.5f) * dt));
        f.aura = aura; f.slide = d.dir * d.step / S;
        if (on && d.run < .5f) for (int l = 0; l < 2; l++) { float at = .5f * l; if (was != d.phase && fmodf(d.phase - at + 1, 1) < fmodf(was - at + 1, 1)) emit(&(Cue){0, RIPPLE, RL + 4 * l + 3, J[RL + 4 * l + 3]}); }
        if (on && (mote += dt * (d.run > .5f ? 34 : 13)) > 1) mote = 0, emit(&(Cue){0, SPARK, ROOT, v3(frand(-.22f, .22f), frand(-.72f, .55f), frand(-.1f, .1f))});
        was = d.phase;
    }
    // whole-body clips the pet brought along
    static float nap; const Clip *sl = &clips[C_SLEEP], *cu = &clips[C_CUTE];
    if (sl->nf) {
        nap = clampf(nap + (d.st == SLEEP && d.t > .8f ? dt / 1.6f : -dt / .8f), 0, 1);
        if (nap > 0) { Pose a = clip_at(sl, 0); mix_pose(p, &a, smooth(0, 1, nap)); }
    }
    if (cu->nf) {
        static float ct; if (d.st == CUTE) ct = d.t;
        d.cute = clampf(d.cute + (d.st == CUTE && d.t < d.dur - .5f ? dt / .45f : -dt / .5f), 0, 1);
        if (d.cute > 0) { Pose a = clip_at(cu, fminf(ct / cu->dur, .995f)); mix_pose(p, &a, smooth(0, 1, d.cute)); }
    }
    // head follows the cursor when it is near or active, otherwise glances around
    float ly = 0, lp = 0; V3 head = v3(d.x, d.y - K->headh * S, 0);
    if (holdlook) {
        if (d.attention > 0) {
            float hx = (curx - head.x) / S, hy = (head.y - cury) / S, a = RAD(d.yaw);
            float fx = hx * cosf(a) - 1.6f * sinf(a), fz = hx * sinf(a) + 1.6f * cosf(a);
            ly = clampf(atan2f(fx, fz) * 57.3f, -62, 62); lp = clampf(-atan2f(hy, hypotf(fx, fz)) * 57.3f, -32, 26);
        } else {
            if (c > d.glance) d.glance = c + frand(1.5f, 4.5f), d.glanceyaw = frand(-32, 32);
            ly = d.glanceyaw; lp = 3 * sinf(c * .9f);
        }
        if (d.st == RUN) ly *= .3f, lp *= .3f;
    }
    static float vly, vlp; d.lookx = spring(d.lookx, &vly, ly, 7, dt); d.looky = spring(d.looky, &vlp, lp, 7, dt);
    static const float share[] = {.28f, .32f, .40f};
    for (int i = 0; i < 3; i++) p->q[NECK1 + i] = qmul(ry(d.lookx * share[i]), qmul(rx(d.looky * share[i]), p->q[NECK1 + i]));

    if (d.st == SHAKE) {  // the wet-dog shake travels from head to hips
        float e = smooth(.05f, .3f, d.t) * smooth(d.dur, d.dur - .35f, d.t);
#define TW(lag) (e * sinf((d.t - lag) * 40))
        p->q[HEAD] = qmul(rz(16 * TW(0)), p->q[HEAD]); p->q[CHEST] = qmul(rz(9 * TW(.03f)), p->q[CHEST]);
        p->q[SPINE] = qmul(rz(6 * TW(.06f)), p->q[SPINE]); d.vear += 9000 * TW(.02f) * dt;
    }
    d.wagamp += (wagto - d.wagamp) * (1 - expf(-2.5f * dt));
    float wg = 0;
    if (ngag) ;  // no tail: those bones are the hat, jaw, belly and brows, and the clips move them
    else if (K->lazy) {  // cats: a slow wave that runs out to the tip
        d.wag += dt * (1.1f + 1.3f * d.wagamp); float a = (d.st == SLEEP ? 2 : 7) + 9 * d.wagamp; static const int tail[] = {TAIL1, TAIL2, TAIL3, TAIL4}; wg = 0;
        for (int i = 0; i < 4; i++) { float x = sinf(d.wag - .7f * i); p->q[tail[i]] = qmul(rz(a * (.5f + .3f * i) * x), qmul(rx(a * .35f * sinf(d.wag * .63f - .8f * i)), p->q[tail[i]])); }
    } else {
        d.wag += dt * (7 + 15 * d.wagamp); wg = d.wagamp * sinf(d.wag);
        p->q[TAIL1] = qmul(rz(16 * wg), qmul(ry(30 * wg), p->q[TAIL1])); p->q[TAIL2] = qmul(ry(20 * d.wagamp * sinf(d.wag - .6f)), p->q[TAIL2]);
        p->q[TAIL3] = qmul(ry(20 * d.wagamp * sinf(d.wag - 1.2f)), p->q[TAIL3]);
    }
    if (d.st != BELLY) p->q[ROOT] = qmul(ry(3.5f * wg), p->q[ROOT]);
    // ears are loose: a light spring kicked by head motion
    static float lastp; float hp = p->root.y + d.height; d.vear += clampf((lastp - hp) * 900, -40, 40) - vly * .10f * dt * 60 * .1f; lastp = hp;
    d.vear += (-260 * d.ear - 14 * d.vear) * dt; d.ear = clampf(d.ear + d.vear * dt, -28, 28);
    if (ngag) ; else if (K->lazy) {  // upright ears: no flop, but one of them flicks now and then
        static float next, side; if (c > next) next = c + frand(2, 7), side = frand(0, 1) < .5f ? -1 : 1;
        float f = next - c < .22f ? sinf((next - c) / .22f * 9.42f) : 0, e = d.ear * .15f;
        p->q[EARL] = rz(e + (side > 0 ? -14 * f : 0)); p->q[EARR] = rz(-e + (side < 0 ? 14 * f : 0));
    } else p->q[EARL] = rz(d.ear), p->q[EARR] = rz(-d.ear);

    if (c > d.nextblink) { d.blink += dt * 9; if (d.blink > 2) d.blink = 0, d.nextblink = c + frand(1.5f, 6); }
    float lid = d.blink > 1 ? 2 - d.blink : d.blink;
    f.blink = clampf(fmaxf(lid, d.p[EYE] > .04f ? d.p[EYE] : 0), 0, 1);
    static float pant, sweat; pant += ((hot && d.st != SLEEP && d.st != HELD) - pant) * (1 - expf(-1.5f * dt)); int brow = ngag ? TAIL4 : HEAD;
    if (pant > .5f && (sweat -= dt) < 0) sweat = frand(.25f, .7f), emit(&(Cue){0, DROP, brow, add(J[brow], v3(0, .14f, 0))}), fx[nfx - 1].size *= 1.5f;
    float br = d.st == SLEEP ? 1.7f : pant > .5f ? 15 : d.run > .3f ? 9 : 2.6f; static float bp; bp = fmodf(bp + br * dt, 6.2831853f);
    f.breath = (d.st == SLEEP ? .020f : .013f + .012f * pant) * sinf(bp); if (!ngag) p->q[HEAD] = qmul(rx(3.5f * pant * sinf(bp)), p->q[HEAD]);
    if (d.st == GAG && d.gag == riding()) f.bike = v3(clampf(ex.belly, 0, 1), wheels, ex.yaw), f.slide = rolled / S, ex.belly = ex.yaw = 0;
    if (ngag) f.blink = clampf(fmaxf(lid, ex.eye), 0, 1), f.breath += ex.belly, f.hat = ex.hat, f.brow = ex.brow;
    f.yaw = d.yaw + ex.yaw * d.dir; f.height = d.height; f.roll = d.p[ROLL] * (d.dir > 0 ? 1 : -1); f.sink = d.p[SINK];
    f.shadow = clampf(1 - (floor_at(d.x) - d.y) / (.5f * S), 0, 1) * (1 - .5f * clampf(d.height, 0, 1));
    (void)moving; return f;
}

// ---------------------------------------------------------------- what the pointer and the clock do, on any platform
// The parts of the body that catch clicks, as squares in window pixels.
#define NCAP 36
static void hit_square(int i, float *x, float *y, float *r) {
    static const struct { int a, b; float r; } cap[NCAP / 4] = {{ROOT, SPINE, .30f}, {SPINE, CHEST, .30f}, {CHEST, NECK2, .26f}, {NECK2, HEAD, .24f}, {HEAD, HEAD, .27f},
        {FL, FL + 3, .10f}, {FR, FR + 3, .10f}, {RL, RL + 3, .12f}, {RR, RR + 3, .12f}};
    float t = (i % 4) / 3.f; int to = ngag && i / 4 == 4 ? TAIL4 : cap[i / 4].b;  // two-legged: from the neck up to the brow
    V3 c = project(add(mul(wpos[cap[i / 4].a], 1 - t), mul(wpos[to], t)));
    *x = c.x; *y = c.y; *r = cap[i / 4].r * K->capr * S;
}
static V3 head_at(void) { return project(wpos[ngag ? TAIL4 : HEAD]); }  // middle of the head: a two-legged pet's head joint is down at the neck, its brow is not
static struct { int held, x, y, head; float offx, offy; double down, tap, last; unsigned frame; } ui;
static void window_pos(int *x, int *y) { *x = (int)roundf(d.x) - W / 2; *y = (int)roundf(d.y + groundpx()) - H; }
static void pointer_down(int x, int y) { ui.held = 1; ui.x = x; ui.y = y; ui.down = now(); ui.offx = d.x - x; ui.offy = d.y - y; }
static void pointer_move(int x, int y) {
    if (!ui.held) return;
    curx = x; cury = y;
    if (d.st != HELD && hypotf(x - ui.x, y - ui.y) > 8) bothered(1.5f), go(HELD, 1e9f), d.vx = d.vy = 0, d.attention = 0;
}
static void pointer_up(int x, int y) {
    if (!ui.held) return;
    ui.held = 0;
    if (d.st == HELD) { go(IDLE, 2); d.vx = clampf(d.vx, -8 * S, 8 * S); d.vy = clampf(d.vy, -6 * S, 6 * S); d.attention = 4; }
    else if (now() - ui.down < .5) {
        int wx, wy; window_pos(&wx, &wy); V3 h = head_at();
        if (ui.tap && now() - ui.tap < .35) { ui.tap = 0; d.wagamp = 1; show_off(); }
        else ui.tap = now(), ui.head = hypotf(x - wx - h.x, y - wy - h.y) < K->headr * S;
    }
}
enum { NMENU = 9 };
static double moved, since;  // when the pointer last moved, when this stretch of work began
#ifdef _WIN32
#define LEAVE "Hide"  // the tray icon stays, to bring it back
#else
#define LEAVE "Quit"
#endif
static const char *menu_item(int i) {
    static char stop[40]; long long left = (focus_end - time(0) + 59) / 60; snprintf(stop, sizeof stop, focus == WORK ? "Stop focus (%d min)" : "Stop focus timer", left > 0 ? (int)left : 0);
    const char *it[NMENU] = {d.follow ? "Stop following" : "Follow my cursor", d.stay ? "Wander again" : "Stay here", d.st == SLEEP ? "Wake up" : "Go to sleep", ngag ? "Put on a show" : (int)K->dbl == CUTE ? "Do something cute" : "Belly rub", breaks ? "No break reminders" : "Remind me of breaks", "Reminders...", focus ? stop : "Focus for 25 minutes", noise ? "Turn sound off" : "Turn sound on", LEAVE};
    return it[i];
}
static void save_mood(void); static void open_reminders(void);  // starts this program again with --remind
static void set_focus(int f);
static int menu_pick(int m) {  // returns 1 for the last item
    ui.last = now();
    if (m == 0) d.follow = !d.follow, d.stay = 0, d.attention = 3, go(IDLE, .1f);
    if (m == 1) { d.stay = !d.stay; d.follow = 0; go(d.stay ? SIT : IDLE, d.stay ? 8 : .5f); }
    if (m == 2) { if (d.st != SLEEP) go(SLEEP, 600); else if (ngag) gag(G_WAKE); else go(BOW, 2.2f); }
    if (m == 3) show_off();
    if (m == 4) breaks = !breaks, since = now(), save_mood();
    if (m == 5) open_reminders();
    if (m == 6) set_focus(focus ? OFF : WORK);
    if (m == 7) noise = !noise, save_mood(), speak();
    return m == NMENU - 1;
}
static void areas_changed(void) { float lo, hi; read_areas(); bounds(&lo, &hi); if (d.st != HELD) d.x = clampf(d.x, lo, hi); d.tx = clampf(d.tx, lo, hi); }
#define AWAY 300  // seconds without moving the pointer that count as having been away
static float worked = 50 * 60;  // seconds of work after which a break is due
enum { BACK = 1, DUE };
static int watch(double t, int active) {  // are you there, and for how long already?
    int r = 0; if (!moved) moved = since = t;
    if (active) { if (t - moved > AWAY) since = t, r = BACK; moved = t; }
    if (t - since > worked && t - moved < 60) since = t, r = DUE;
    return r;
}
static void feel(float busy, int low) {  // every two seconds: how the computer is doing. busy < 0: not known
    if (busy >= 0) heat += (busy - heat) * .1f;
    int h = heat > (hot ? .6f : .85f); if (h && !hot) say("pant");
    hot = h; if (low == weak) return;
    weak = low; if (low) d.energy = fminf(d.energy, .15f), say("battery low"); else d.energy = fmaxf(d.energy, .6f), d.wagamp = 1, say("charged");
}
// Platform files: list windows through add_window, tell the others about this pet, list them, keep a line of text.
static void read_ledges(void); static void share(Mate m); static void read_mates(void);
static float machine_busy(void); static int machine_low(void);  // share of processor time in use since the last call, or -1; running on a battery that is nearly empty
static void remember(const char *text); static int recall(char *text, int n);
// The bubble with a reminder and two buttons, which call answered(1) and answered(0). No text closes it.
static void bubble(const char *text, const char *yes, const char *no, int x, int y);
static void play_sound(const char *path);  // a WAV file, without waiting for it
static void speak(void) { char dir[4000], p[4200]; if (!noise) return; program_dir(dir, sizeof dir); snprintf(p, sizeof p, "%s/pets/%s.wav", dir, petname); say("sound"); play_sound(p); }
static double tell_at; static float patience = 100;  // seconds
static void tell_end(int how) {  // DONE, LATER, NOW: hands it to whoever is next, 0: nobody answered, it is back in a while by itself
    if (!tell.id) return;
    if (tell.id > 0 && how) reminders(how, tell.id, 0);
    if (tell.id < 0 && !how) focus = OFF;  // nobody there
    tell.id = 0; telling = 0; bubble(0, 0, 0, 0, 0); d.nudge = 0;
}
static void set_focus(int f) {
    if (tell.id < 0) tell_end(DONE);
    focus = f; focus_end = time(0) + (f == WORK ? work_for : rest_for); say(f == WORK ? "focus" : f == REST ? "rest" : "focus over");
    if (f == WORK) d.follow = 0, d.want = 0, d.to = 0, d.leap = 0, d.hello = d.nudge = 0;
    if (d.st != HELD) go(IDLE, .3f);
}
static void answered(int done) {
    if (tell.id < 0) { set_focus(!done ? OFF : focus == WORK ? REST : WORK); return; }
    say(done ? "reminder done" : "reminder later"); tell_end(done ? DONE : LATER);
    if (done && d.st != HELD) { d.wagamp = 1; if (ngag) gag(pick_gag(1, -1)); else act(K->tricks[JUMP] > 0 ? JUMP : (int)K->dbl); }
}
static void bring(double t) { tell_at = t; d.hello = d.nudge = 1; d.want = 0; d.leap = 0; go(IDLE, .3f); }
static void bring_reminders(double t) {
    static double at; static int said;
    if (!tell.id && focus && d.st != HELD && time(0) >= focus_end) { tell = (Rem){.id = -1}; strcpy(tell.text, focus == WORK ? "25 minutes done. Time for a break!" : "The break is over. Ready for another round?"); bring(t); say(focus == WORK ? "work is over" : "rest is over"); }
    if (!tell.id && t > at) { at = t + 3; if (d.st != HELD && reminders(CLAIM, 0, &tell)) bring(t), say("has a reminder"); else tell.id = 0; }
    if (!tell.id) { said = 0; return; }
    if (!telling && t - tell_at > 10) telling = 1, d.nudge = d.hello = 0;  // could not get to the pointer: tells it from where it is
    if (telling) { int x, y; window_pos(&x, &y); V3 h = head_at(); int own = tell.id > 0; if (!said) said = 1, speak(); bubble(tell.text, own ? "Done" : focus == WORK ? "Take 5 min" : "Start", own ? "In 10 min" : "Stop", x + (int)h.x, y + (int)(h.y - .42f * S)); }
    if (t - tell_at > patience) say("gives up for now"), tell_end(0);
}
static void load_mood(void) {
    char t[80]; float fond, energy; long long then; d.fond = .3f; d.energy = .8f; d.social = 8;
    if (recall(t, sizeof t) && sscanf(t, "%f %f %lld %d %d", &fond, &energy, &then, &breaks, &noise) >= 3 && isfinite(fond) && isfinite(energy)) {
        float hours = clampf((time(0) - then) / 3600.f, 0, 1e4f);  // it rests and slowly forgets while it is off
        d.fond = clampf(fond - hours / 2000, .1f, 1); d.energy = clampf(energy + hours, 0, 1);
    }
}
static void save_mood(void) { char t[80]; snprintf(t, sizeof t, "%.3f %.3f %lld %d %d", d.fond, d.energy, (long long)time(0), breaks, noise); remember(t); }
static void look_around(double t) {
    static double ledge_at, mate_at, minute_at, feel_at, power_at; static int low; int x = 0, y = 0;
    if (t > minute_at) { if (minute_at) save_mood(); minute_at = t + 60; time_t c = time(0); struct tm *l = localtime(&c); if (l) hour = l->tm_hour; }
    if (t > power_at) power_at = t + 15, low = machine_low();
    if (t > feel_at) feel_at = t + 2, feel(act_hot ? 1 : machine_busy(), low || act_weak);
    if (d.perch) { int there = ledge_now(d.perch, &x, &y); ride(there, x, y); }
    if (t > ledge_at) { ledge_at = t + (d.perch || d.leap || d.vy || d.st == HELD ? .25 : 1); nledges = 0; read_ledges(); settle(); }
    if (t > mate_at) { mate_at = t + .1; share((Mate){self, d.to, (int)d.x, (int)d.y, d.st, d.dir, d.want}); int was = nmates; nmates = 0; read_mates(); if (chatty && nmates != was) fprintf(stderr, "mates %d\n", nmates); }
}
static int wants_cursor(void) { return ui.frame % 4 == 0 || d.st == HELD; }
static void cursor_at(int x, int y) {
    int news = watch(now(), abs(x - curx) + abs(y - cury) > 3);
    if (d.st != HELD && ((news == BACK && focus != WORK) || (news == DUE && breaks && !focus))) { d.hello = 1; d.nudge = news == DUE; d.want = 0; go(IDLE, .3f); say(news == DUE ? "take a break" : "welcome back"); }
    if (abs(x - curx) + abs(y - cury) > 3 && hypotf(x - d.x, y - d.y + S) < 6 * S) d.attention = 3;
    curx = x; cury = y;
}
static void tick(void) {  // advance to now and draw
    double t = now(); float dt = clampf(t - ui.last, .001f, .1f); ui.last = t; ui.frame++;
    if (ui.tap && t - ui.tap > .35) ui.tap = 0, tapped(ui.head);  // wait briefly in case it becomes a double tap
    if (d.st == HELD) carry(curx + ui.offx, cury + ui.offy, dt);
    look_around(t);
    Frame f = update(dt); draw(&f, dt); bring_reminders(t);
    if (chatty && ui.frame % 15 == 0) { int x, y; window_pos(&x, &y); V3 h = head_at(); fprintf(stderr, "head %d %d\n", x + (int)h.x, y + (int)h.y); }
}
// 1: every refresh while anything big moves, 2: every other when settled, 3: a slow tick when asleep
static int pace(void) { return d.st == SLEEP && d.t > 3 ? (ngag ? 2 : 3) : (d.st == IDLE || d.st == SIT || d.st == LIE) && calm() && d.t > 1.5f && d.attention < 0 ? 2 : 1; }

static GLuint fbo[2];  // [0] multisampled drawing target, [1] plain copy that can be read back
static void target_init(void) {
    GLuint rb[3]; glGenFramebuffers(2, fbo); glGenRenderbuffers(3, rb);
    glBindFramebuffer(GL_FRAMEBUFFER, fbo[0]);
    glBindRenderbuffer(GL_RENDERBUFFER, rb[0]); glRenderbufferStorageMultisample(GL_RENDERBUFFER, 4, GL_RGBA8, W, H); glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_RENDERBUFFER, rb[0]);
    glBindRenderbuffer(GL_RENDERBUFFER, rb[1]); glRenderbufferStorageMultisample(GL_RENDERBUFFER, 4, GL_DEPTH_COMPONENT24, W, H); glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_RENDERBUFFER, rb[1]);
    glBindFramebuffer(GL_FRAMEBUFFER, fbo[1]);
    glBindRenderbuffer(GL_RENDERBUFFER, rb[2]); glRenderbufferStorage(GL_RENDERBUFFER, GL_RGBA8, W, H); glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_RENDERBUFFER, rb[2]);
    glBindFramebuffer(GL_FRAMEBUFFER, fbo[0]);
}
static void target_read(GLenum format, void *px) {  // bottom row first, premultiplied alpha
    glBindFramebuffer(GL_READ_FRAMEBUFFER, fbo[0]); glBindFramebuffer(GL_DRAW_FRAMEBUFFER, fbo[1]);
    glBlitFramebuffer(0, 0, W, H, 0, 0, W, H, GL_COLOR_BUFFER_BIT, GL_NEAREST);
    glBindFramebuffer(GL_READ_FRAMEBUFFER, fbo[1]); glReadPixels(0, 0, W, H, format, GL_UNSIGNED_BYTE, px);
    glBindFramebuffer(GL_FRAMEBUFFER, fbo[0]);
}
static int save_shot(const char *path, float at) {
    target_init(); glEnable(GL_SCISSOR_TEST); glScissor(0, 0, 1, 1);  // the frames before the last only move the effects along
    Frame f = update(1 / 60.f); for (float t = 1 / 60.f; t < at; t += 1 / 60.f) { if (nfx) draw(&f, 1 / 60.f); f = update(1 / 60.f); }  // effects advance as they are drawn
    glDisable(GL_SCISSOR_TEST); draw(&f, 1 / 60.f); unsigned char *px = malloc(W * H * 4); target_read(GL_RGBA, px);
    FILE *o = fopen(path, "wb"); if (!o) { perror(path); return 1; }
    fprintf(o, "P6 %d %d 255\n", W, H);
    for (int y = H - 1; y >= 0; y--) for (int x = 0; x < W; x++) { unsigned char *q = px + (y * W + x) * 4, c[3]; for (int k = 0; k < 3; k++) c[k] = clampf(q[k] + (255 - q[3]) * .82f, 0, 255); fwrite(c, 1, 3, o); }
    free(px); return fclose(o) != 0;
}

#ifdef _WIN32
#include "win.c"
#else
#include "x11.c"
#endif

static int state_named(const char *s) { for (int i = 0; i < NSTATE; i++) if (!strcmp(s, names[i])) return i; fprintf(stderr, "unknown activity: %s\n", s); exit(2); }
static void test_pet(const char *name) {
    static const int planted[] = {-1, P_SIT, P_LIE, P_SLEEP, P_BOW, P_SNIFF, P_CROUCH};
    Q D[NB]; V3 P[NB]; Pose s = solve(STAND); fk(&s, D, P);
    for (int b = 0; b < NB; b++) assert(len(sub(P[b], J[b])) < .01f);  // standing is the bind pose
    for (unsigned i = 0; i < sizeof planted / sizeof *planted; i++) {
        const float *q = planted[i] < 0 ? STAND : K->post[planted[i]]; s = solve(q); fk(&s, D, P);
        for (int l = 0; l < 4; l++) {  // every planted paw lands where the posture asks
            int b = FL + l * 4 + 3; float miss = len(sub(P[b], add(J[b], v3(0, q[LFL + l * 4], q[LFL + l * 4 + 1]))));
            if (miss > .06f) { fprintf(stderr, "%s: posture %d leg %d misses by %.3f\n", name, planted[i], l, miss); exit(1); }
        }
    }
    for (int g = 0; g < ngag; g++) for (int f = 0; f < gags[g].nf; f++) {  // clips stay above the floor and inside the window, and one-shots end standing
        const Clip *c = &gclip[g].c; Pose q; memcpy(q.q, c->q + f * NB, sizeof q.q); q.root = c->root[f]; fk(&q, D, P); int bad = 0;
        for (int b = 0; b < NB; b++) bad |= P[b].y < GROUND - .03f || P[b].y > 1.9f || hypotf(P[b].x, P[b].z) > 1.5f;
        if (!gags[g].loop && f == gags[g].nf - 1) for (int l = RL; l < LEGS_END; l += 4) bad |= len(sub(P[l + 2], J[l + 2])) > .08f;
        if (bad) { fprintf(stderr, "%s: clip %s breaks at frame %d\n", name, gags[g].name, f); exit(1); }
    }
    for (int i = 0; i < NSTATE; i++) assert(K->wander[i] >= 0 && K->tricks[i] >= 0);
    assert(K->dbl >= 0 && K->dbl < NSTATE && K->napmax >= K->napmin);
}
static void test_bad(const unsigned char *good, size_t n, size_t keep, int at, int value, const char *want) {
    unsigned char *b = malloc(n); memcpy(b, good, n); if (at >= 0) memcpy(b + at, &value, 4);
    const char *got = parse_pet(b, keep);
    if (!got || !strstr(got, want)) { fprintf(stderr, "bad file: expected \"%s\", got \"%s\"\n", want, got ? got : "accepted"); exit(1); }
    free(b);
}
static Rect fake[5];  // windows for the self-test, topmost first; id is the index + 1, w = 0 means closed
static int fake_now(unsigned long id, int *x, int *y) { *x = fake[id - 1].x; *y = fake[id - 1].y; return fake[id - 1].w > 0; }
static void fake_look(void) { int x = 0, y = 0; if (d.perch) { int there = where(d.perch, &x, &y); ride(there, x, y); } }
static void test_ride(const char *name) {  // a click starts it; it goes somewhere, never leaves the screen or falls off, and ends on foot
    if (!ngag || riding() < 0) return;
    static const Rect two[] = {{0, 0, 1920, 1080}, {1920, 200, 1366, 768}}; static const float from[] = {120, 900, 1850, 2100, 3150, 500, 960}; float lo, hi;
    S = 230 / 1.733f; W = 3 * S; H = 3.05f * S; memcpy(areas, two, sizeof two); nareas = 2; where = 0;
    for (int i = 0; i < 7; i++) {
        memset(&d, 0, sizeof d); d.dir = 1; d.x = from[i]; d.energy = .8f; d.nextblink = 1e9f; if (i == 5) d.stay = 1; if (i == 6) nledges = 1, ledges[0] = (Ledge){800, 600, 320, 9}, d.perch = 9, d.lx = 800, d.lw = 320, d.ly = 600;
        d.y = floor_at(d.x); go(IDLE, 1); bounds(&lo, &hi); tapped(0); float was = d.x, y = d.y, far = 0, all = 0; int ok = d.st == GAG && d.gag == riding(), turned = 0, dir = 0;
        for (float t = 0; t < 7.9f; t += 1 / 60.f) {
            float x = d.x; Frame fr = update(1 / 60.f); far = fmaxf(far, fabsf(d.x - was)); all += fabsf(d.x - x); if (t > .2f && dir && d.dir != dir) turned++; if (t > .2f) dir = d.dir;
            ok &= d.st == GAG && d.x >= lo - 1 && d.x <= hi + 1 && fabsf(d.y - y) < 1 && fabsf(d.x - x) < .1f * S && (t < 1 || t > 7 || fr.bike.x == 1) && isfinite(fr.bike.y + fr.bike.z);
        }
        Frame fr = update(.3f); ok &= fr.bike.x == 0 && turned <= 6 && (i >= 5 ? all < 1 : far > 3 * S);
        if (!ok) { fprintf(stderr, "%s: ride %d went %.0f of %.0f pixels, turned %d times, ended at %.0f,%.0f\n", name, i, far, all, turned, d.x, d.y); exit(1); }
    }
    nledges = 0; d.perch = 0;
}
// Two simulated hours for two pets of a kind, on two uneven screens with windows that come, go and move. The first hour
// they are left alone, in the second they are bothered. Nothing may break, get stuck, jump about or leave the screens.
static void soak(const char *name) {
    static const Rect two[] = {{0, 0, 1920, 1080}, {1920, 200, 1366, 768}}; static typeof(d) pet[2]; int seen[NSTATE + 1] = {0}; float lo, hi;
    S = 230 / 1.733f; W = 3 * S; H = 3.05f * S; srand(7); memset(&d, 0, sizeof d); memcpy(areas, two, sizeof two); nareas = 2; where = fake_now; *heard = 0; memset(fake, 0, sizeof fake);
    for (int p = 0; p < 2; p++) { d.dir = 1; d.x = 700 + 500 * p; d.y = floor_at(d.x); d.energy = .8f; d.fond = .5f; go(IDLE, 1); pet[p] = d; }
#define KEEP(cond) if (!(cond)) { fprintf(stderr, "%s: step %d, %s: broken: %s (x %.1f y %.1f t %.2f of %.2f, window %lu %.1f+%.1f)\n", name, i, names[d.st], #cond, d.x, d.y, d.t, d.dur, d.perch, d.lx, d.lw); exit(1); }
    for (int i = 0; i < 2 * 3600 * 60; i++) {
        int p = i & 1, e = rand() % 6000, moved = 0, alone = i < 3600 * 60; float dt = i % 5000 < 2 ? .1f : 1.f / refresh;  // now and then a late frame
        Mate o = {2 - p, d.to, (int)d.x, (int)d.y, d.st, d.dir, d.want}; pet[!p] = d; d = pet[p]; self = p + 1; mates[0] = o; nmates = 1;  // d was the other pet
        if (i % 100000 < 2) refresh = (float[]){60, 144, 30, 75, 240}[i / 100000 % 5];
        hour = i / 9000 % 24;
        if (e >= 20 && e < 24) { Rect *w = &fake[rand() % 5]; *w = rand() % 4 ? (Rect){rand() % 3000 - 100, rand() % 900 + 40, rand() % 1200 + 100, rand() % 700 + 50} : (Rect){0}; }
        if (e >= 45 && e < 60 && d.perch) fake[d.perch - 1] = (Rect){0};  // the window it stands on closes
        if (i % 2000 < 300) { fake[0].x += i % 4000 < 2000 ? 3 : -3; fake[0].y += i % 8000 < 4000 ? 1 : -1; }  // one is being dragged
        float y0 = d.y; int held = d.st == HELD; fake_look(); moved |= d.y != y0;
        if (i % 30 < 2) { nledges = 0; for (int w = 0; w < 5; w++) if (fake[w].w) add_window(fake, w, w + 1); settle(); }
        if (!alone) {
            if (e < 8) tapped(e & 1);
            if (e == 8) show_off();
            if (e == 9 || e == 10) menu_pick(e - 9);
            if (e == 11) menu_pick(2);
            if (e == 12) bothered(1.5f), go(HELD, 1e9f), d.vx = d.vy = 0;
            if (e == 15) for (int k = 0; k < 8; k++) tapped(0);
            if (e == 14) d.hello = 1, d.nudge = rand() & 1, go(IDLE, .3f);
            if (e == 24) tell.id = 1, d.hello = d.nudge = 1, go(IDLE, .3f);
            if (e >= 25 && e < 45) tell.id = telling = 0;
            if (e == 60 || e == 61) set_focus(e == 60 ? WORK : OFF);
            if (e >= 16 && e < 20) for (int k = 0; k < 40; k++) feel(e & 1, e > 17);
            if (e == 13) {  // a screen comes or goes
                moved = 1; nareas = 3 - nareas;
                for (int k = 0; k < 2; k++) { typeof(d) t = d; d = pet[!p]; pet[!p] = t; d.perch = 0; bounds(&lo, &hi); d.x = clampf(d.x, lo, hi); d.y = fminf(d.y, floor_at(d.x)); d.tx = clampf(d.tx, lo, hi); }
            }
            if (d.st == HELD) { d.perch = 0; carry(d.x + frand(-30, 30), d.y - frand(-6, 9), dt); if (e > 5900) { go(IDLE, 2); d.vx = frand(-8, 8) * S; d.vy = frand(-6, 6) * S; } }
            if (e < 60) curx = frand(-100, 3400);
            if (e > 70 && d.perch && d.st == IDLE && !strstr(heard, "hop down")) curx = -100, d.hello = 1, d.nudge = 0, think();  // called from down there: not left to chance
            held |= d.st == HELD;
        }
        Frame f = update(dt); seen[d.st]++; bounds(&lo, &hi); if (d.perch) lo = d.lx - .1f * S, hi = d.lx + d.lw + .1f * S;
        KEEP(isfinite(d.x + d.y + d.vx + d.vy + f.yaw + f.height + f.roll + f.sink + f.breath + f.blink + f.shadow));
        for (int b = 0; b < NB; b++) { const float *q = &f.pose.q[b].x; float n = q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]; KEEP(fabsf(n - 1) < .02f); }
        KEEP(d.st == HELD || (d.x >= lo - 1 && d.x <= hi + 1)); KEEP(d.y <= floor_at(d.x) + 1 || d.vy < 0); KEEP(d.t <= d.dur + .2f);
        KEEP(held || moved || fabsf(d.y - y0) <= 2500 * dt + 2);  // hops and falls, never teleports
        KEEP(d.energy >= 0 && d.energy <= 1 && d.fond >= 0 && d.fond <= 1 && (d.want || !d.to));
        KEEP(f.blink >= 0 && f.blink <= 1 && f.shadow >= 0 && f.shadow <= 1);
        if (i == 3600 * 60) KEEP(seen[SLEEP] > 0);  // naps without being told to
    }
    static const char *const all[] = {"perch", "leap", "hop down", "fall", "nap together", "greet", "chase", "run after", "come to you", "sulk", "pant", "battery low", "charged"};
    for (unsigned i = 0; i < sizeof all / sizeof *all; i++) if (!strstr(heard, all[i])) { fprintf(stderr, "%s never does: %s\n", name, all[i]); exit(1); }
    memset(&pet, 0, sizeof pet); nledges = 0; nmates = 0; d.perch = 0; d.want = 0; d.sulk = 0; d.hello = d.nudge = 0; d.leap = 0; hour = 12; heat = 0; hot = weak = nfx = telling = 0; tell.id = 0;
    d.stay = d.follow = 0; d.want = 0; d.to = 0; go(IDLE, 1); set_focus(REST); int dozed = 0; for (int i = 0; i < 60 * 280; i++) update(1 / 60.f), dozed += d.st == SLEEP;
    if (dozed) { fprintf(stderr, "%s sleeps through the break\n", name); exit(1); }
    set_focus(WORK); int naps = 0; for (int i = 0; i < 60 * 300; i++) { if (i % 3000 == 1500) tapped(i & 1); update(1 / 60.f); naps += d.st == SLEEP; }
    if (naps < 60 * 200) { fprintf(stderr, "%s does not nap while you focus: %d\n", name, naps); exit(1); }
    set_focus(OFF);
    d.follow = 1; d.stay = 0; nareas = 2;  // it must come when following, from anywhere to anywhere
    for (int k = 0; k < 20; k++) {
        curx = k & 1 ? frand(200, 900) : frand(2400, 3100); go(IDLE, 5); int i = 0;
        while (i < 60 * 40 && fabsf(curx - d.x) > 1.6f * S) update(1 / 60.f), i++;
        if (i == 60 * 40) { fprintf(stderr, "%s does not follow: x %.0f cursor %d, %s\n", name, d.x, curx, names[d.st]); exit(1); }
    }
    for (int k = 0; k < 4000; k++) {  // nor doze off while the pointer rests next to it: it would be left behind
        curx = d.x; go(k & 1 ? LIE : IDLE, 1); think();
        if (d.st == SLEEP) { fprintf(stderr, "%s falls asleep while following\n", name); exit(1); }
    }
    for (int i = 0; i < NSTATE; i++) if (K->wander[i] > 0 || K->tricks[i] > 0 || i == SLEEP || i == HELD || i == (int)K->dbl) if (!seen[ngag && i == CUTE ? GAG : i]) { fprintf(stderr, "%s never does '%s'\n", name, names[i]); exit(1); }
    refresh = 60; where = ledge_now; nareas = 0;
}
static void selftest(const char *only) {
    char pets[32][64]; int n = list_pets(pets, 32); assert(n > 0);
    if (only) snprintf(pets[0], sizeof pets[0], "%s", only), n = 1;
    for (int i = 0; i < n; i++) {
        const char *bad = load_named(pets[i]);
        if (bad) { fprintf(stderr, "%s: %s\n", pets[i], bad); exit(1); }
        test_pet(pets[i]); soak(pets[i]); test_ride(pets[i]);
        if (ngag) {  // damage inside the block of clips
            size_t z = H0->size; const unsigned char *g = (const unsigned char *)H0; int at = (const unsigned char *)gags - g;
            test_bad(g, z, z, at - 12, 0, "damaged"); test_bad(g, z, z, at - 8, 1 << 30, "damaged"); test_bad(g, z, z, at + 16, 1, "damaged"); test_bad(g, z, z, at + 44, 1 << 30, "damaged"); test_bad(g, z, z, (const unsigned char *)cuelist - g + 4, 99, "damaged");
            for (int c = 0; c < ncue; c++) if (cuelist[c].kind == SPEAR) test_bad(g, z, z, (int)((const unsigned char *)&cuelist[c].bone - g), 0, "damaged");  // it points away from the bone before its own
        }
        printf("%s ok\n", pets[i]);
    }
    size_t z = H0->size; const Header *before = H0; const unsigned char *g = (const unsigned char *)H0;
    assert(load_named("nonexistent") && load_named("../pets/rottweiler") && load_pet("."));
    test_bad(g, z, 20, -1, 0, "not a pet"); test_bad(g, z, z, 0, 0, "not a pet"); test_bad(g, z, z, 4, 99, "another version");
    test_bad(g, z, z / 2, -1, 0, "truncated"); test_bad(g, z, z / 2, 8, z / 2, "truncated"); test_bad(g, z, z, 12, 70000, "damaged"); test_bad(g, z, z, 20, 27, "layout");
    test_bad(g, z, z, 12, 5, "damaged");  // indices past the end of the vertices
    const int nan_ = 0x7fc00000, huge = 0x7149f2ca, five_hundred = 0x43fa0000, tiny = 0x0da24260;
    int dbl = sizeof(Header) + offsetof(Traits, dbl), clip = sizeof(Header) + sizeof(Traits) + sizeof parent + sizeof J;
    test_bad(g, z, z, dbl, five_hundred, "damaged"); test_bad(g, z, z, dbl, nan_, "damaged"); test_bad(g, z, z, sizeof(Header), nan_, "damaged");
    test_bad(g, z, z, clip + 4, tiny, "damaged"); test_bad(g, z, z, clip + 4, nan_, "damaged"); test_bad(g, z, z, clip + 8, huge, "damaged"); test_bad(g, z, z, clip + 12, nan_, "damaged");
    assert(H0 == before);  // a bad file leaves the current pet in place
    unsigned char *b = malloc(z), *same = malloc(z); memcpy(same, g, z); memcpy(b, g, z); srand(3);
    for (int i = 0, end = sizeof(Header) + sizeof(Traits) + 4096; i < 150; i++) {  // random damage: refused, or harmless
        int at = (i & 1 ? rand() % end : (int)((double)rand() / RAND_MAX * (z - 4))); memcpy(b + at, &(unsigned){rand() * 2u + (i & 1)}, 4);
        if (!parse_pet(b, z)) for (int k = 0; k < 120; k++) { if (k == 60) go(k & 1 ? SIT : (int)K->dbl, 9); update(1 / 60.f); }
        memcpy(b + at, same + at, 4);
    }
    assert(!parse_pet(same, z));
    free(b);  // 'same' is the loaded pet now
    test_reminders();
    int due = 0, back = 0; moved = 0;  // four hours: work with short pauses, an hour away, work again
    for (int s = 1; s <= 4 * 3600; s++) { int r = watch(s, s < 7200 ? s % 200 < 100 : s > 10800); due += r == DUE; back += r == BACK; assert(r != DUE || s < 7260 || s > 10800 + worked); }
    assert(due == 3 && back == 1); moved = 0;
    float b0 = machine_busy(), b1 = machine_busy(); assert(b0 <= 1 && b1 <= 1); int low = machine_low(); assert(low == 0 || low == 1);
    float v = 0, x = 0; for (int i = 0; i < 600; i++) x = spring(x, &v, 1, 7, 1 / 60.f);
    assert(fabsf(x - 1) < 1e-3f);
    puts("ok");
}

int main(int argc, char **argv) {
    int size = 230, test = 0, remind = 0, named = 0, drop_in = 0; const char *shot = 0, *doing = 0; float at = 2; snprintf(petname, sizeof petname, "rottweiler");
    platform_args(&argc, argv);
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--size") && i + 1 < argc) size = clampf(atoi(argv[++i]), 80, 800);
        else if (!strcmp(argv[i], "--do") && i + 1 < argc) doing = argv[++i];
        else if (!strcmp(argv[i], "--pet") && i + 1 < argc) snprintf(petname, sizeof petname, "%s", argv[++i]), named = 1;
        else if (!strcmp(argv[i], "--shot") && i + 1 < argc) shot = argv[++i];
        else if (!strcmp(argv[i], "--at") && i + 1 < argc) at = atof(argv[++i]);
        else if (!strcmp(argv[i], "--join")) join = 1;
        else if (!strcmp(argv[i], "--feed")) feed = 1;  // the GNOME extension tells what Wayland hides, see x11.c
        else if (!strcmp(argv[i], "--drop")) drop_in = 1;  // starts by falling from the top of the screen
        else if (!strcmp(argv[i], "--selftest")) test = 1;
        else if (!strcmp(argv[i], "--remind")) { remind = 1; break; }  // the rest is the reminder; without one a window opens
        else { printf("usage: rottie [--pet NAME] [--size PIXELS] [--do ACTIVITY] [--join] [--feed] [--drop] [--selftest] [--remind [TEXT]] [--shot FILE.ppm --at SECONDS]\n"); return strcmp(argv[i], "--help") != 0; }
    }
    if (remind) {
        char line[400], when[100]; Rem r; if (!platform_text(argc, argv, line, sizeof line)) return remind_window();
        const char *bad = parse_reminder(line, time(0), &r); if (!bad && !reminders(ADD, 0, &r)) bad = "the list of reminders is full or cannot be written";
        if (bad) { complain(bad); return 2; }
        describe(&r, time(0), when, sizeof when); printf("%s: %s\n", when, r.text); return 0;
    }
    if (test) { selftest(named ? petname : 0); return 0; }  // every pet, or the one named
    chatty = getenv("SNOUTLING_LOG") != 0; if (chatty) setvbuf(stderr, 0, _IONBF, 0);
    const char *bad = load_named(petname);
    if (bad) { char m[200]; snprintf(m, sizeof m, "pet '%.60s': %s", petname, bad); complain(m); return 1; }
    int clip = doing ? gag_named(doing) : -1; if (clip < G_FALL || clip == G_PET) clip = -1;  // the others are ordinary activities
    int start = doing && clip < 0 ? state_named(doing) : IDLE;
    unsigned seed = time(0); for (const char *c = petname; *c; c++) seed = seed * 31 + *c;  // pets started together must not think alike
    srand(shot ? 1 : seed); rand();
    S = size * (shot ? 1 : screen_scale()) / 1.733f; W = 3.0f * S; H = 3.05f * S;
    if ((bad = platform_start(shot != 0))) { complain(bad); return 1; }
    gl_init(); read_areas();
    d.dir = 1; d.x = areas[0].x + areas[0].w / 2.f; d.y = floor_at(d.x); d.yaw = 48; d.nextblink = 2; go(IDLE, 3);
    if (clip >= 0) { gag(clip); if (shot) d.dur = 1e3f; }
    else if (start == WALK || start == RUN) { float lo, hi; bounds(&lo, &hi); go_to(hi - d.x > d.x - lo ? hi : lo, start); }
    else if (start == CUTE) act(start);
    else if (doing) go(start, !shot ? 6 : start == SHAKE || start == JUMP || start == SPIN || start == PAW || start == PET ? 3 : 1e3f);
    const char *pretend = getenv("SNOUTLING_PRETEND");  // for the tests and the demo
    if (pretend && !strcmp(pretend, "busy")) act_hot = 1, heat = 1, feel(1, 0);
    if (pretend && !strcmp(pretend, "low")) act_weak = 1;
    if (pretend && !strcmp(pretend, "unheard")) patience = 14;
    if (pretend && !strcmp(pretend, "focus")) work_for = 8, rest_for = 15;
    if (pretend && !strcmp(pretend, "break")) { worked = 6; if (shot) d.stay = d.nudge = 1, go(IDLE, .1f); }  // seconds
    if (shot) return save_shot(shot, at);
    if (join && !drop_in) { float lo, hi; bounds(&lo, &hi); d.x = frand(lo, hi); d.y = floor_at(d.x); }  // not on top of the others
    if (drop_in) d.y = areas[0].y + S, go(IDLE, 25);
    load_mood(); ui.last = now();
    int code = platform_run(); save_mood(); if (tell.id > 0) reminders(NOW, tell.id, 0); return code;
}
