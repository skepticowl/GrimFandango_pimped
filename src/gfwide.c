/*
 * GrimFandango_pimped (21x9_mod) - Lua.dll proxy for Grim Fandango Remastered.
 *
 * Inoltra tutte le funzioni a Lua_orig.dll (la DLL originale rinominata).
 * Intercetta solo lua_updatetasks (chiamata dal motore a ogni fotogramma):
 * prima di inoltrarla chiede al motore il riquadro di Manny sullo schermo
 * (GetActorPos + WorldToScreen) e calcola lo spostamento verticale della "finestra" di zoom,
 * che passa allo shader finale tramite le uniform gfw_offset / gfw_zoom.
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <math.h>
#include <string.h>
#include <stdlib.h>
#include <ctype.h>
#include "exports.h"

/* ---------------- API Lua 3.1 (variante Grim), risolta da Lua_orig.dll ---------------- */
typedef unsigned int lua_Object;
typedef lua_Object (*pf_getglobal)(const char *);
typedef void       (*pf_pushobject)(lua_Object);
typedef void       (*pf_pushstring)(const char *);
typedef lua_Object (*pf_gettable)(void);
typedef int        (*pf_callfunction)(lua_Object);
typedef lua_Object (*pf_lua2C)(int);
typedef int        (*pf_is)(lua_Object);
typedef double     (*pf_getnumber)(lua_Object); /* float o double: su x86 entrambi tornano in ST0 */
typedef void       (*pf_void)(void);
typedef void       (*pf_pushf)(float);
typedef void       (*pf_pushd)(double);
typedef void       (*pf_setglobal)(const char *);
typedef const char*(*pf_getstring)(lua_Object);

static pf_getglobal    L_getglobal;
static pf_pushobject   L_pushobject;
static pf_pushstring   L_pushstring;
static pf_gettable     L_gettable;
static pf_callfunction L_callfunction;
static pf_lua2C        L_lua2C;
static pf_is           L_isnumber, L_istable, L_isnil, L_isfunction;
static pf_getnumber    L_getnumber;
static pf_void         L_beginblock, L_endblock;
static void           *L_pushnumber_raw;
static pf_setglobal    L_setglobal;
static pf_getstring    L_getstring;
static pf_is           L_isstring;
static int             g_num_double = -1; /* -1 = da calibrare */

void *g_orig_updatetasks; /* usato dal trampolino in asm */

/* ---------------- OpenGL ---------------- */
typedef int  (WINAPI *pf_glGetUniformLocation)(unsigned, const char *);
typedef void (WINAPI *pf_glProgramUniform1f)(unsigned, int, float);
typedef unsigned char (WINAPI *pf_glIsProgram)(unsigned);
static pf_glGetUniformLocation p_glGetUniformLocation;
static pf_glProgramUniform1f   p_glProgramUniform1f;
static pf_glIsProgram          p_glIsProgram;

/* ---------------- configurazione (GFWide.ini) ---------------- */
static int   cfg_enabled   = 1;
static float cfg_zoom      = 0.75f;  /* frazione verticale visibile */
static float cfg_margin    = 40.0f;  /* margine sopra/sotto Manny, in pixel 640x480 */
static float cfg_speed     = 6.0f;   /* velocita' di inseguimento (1/s) */
static float cfg_snap      = 90.0f;  /* salto oltre il quale la vista si sposta di colpo (stacco di camera) */
static int   cfg_flip      = 0;      /* inverte il verso dello scorrimento */
static float cfg_rect_h    = 480.0f; /* altezza dello spazio coordinate restituito da WorldToScreen */
static float cfg_head      = 0.75f;  /* altezza della testa di Manny sopra i piedi (unita' mondo) */
static float cfg_start     = 1.0f;   /* posizione iniziale dopo un cambio scena, prima che Manny sia noto (0 = alto, 1 = basso) */
static float cfg_focus     = 0.6f;   /* punto di Manny da tenere al centro (0 = testa, 1 = piedi) */
static float cfg_cut       = 50.0f;  /* salto di Manny sullo schermo in un fotogramma = stacco di camera */
static int   cfg_settle    = 20;     /* fotogrammi dopo il cambio scena in cui la vista segue senza scorrere */
static float cfg_dead      = 24.0f;  /* zona morta: la vista si muove solo se il punto esce di tanto */
static int   cfg_walkmap   = 1;      /* scorrimento proporzionale all'area camminabile della scena */
static float cfg_walkdead  = 4.0f;   /* zona morta in quel modo (pixel su 480) */
static int   cfg_log       = 1;

static char  g_dir[MAX_PATH];
static FILE *g_log;
static int   g_inited;
static unsigned g_prog;           /* programma GL dello shader finale */
static int   g_loc_off = -1, g_loc_zoom = -1;
static float g_top = -1.0f;       /* bordo alto attuale della finestra (spazio 480) */
static float g_target = -1.0f;
static ULONGLONG g_last_tick;
static unsigned g_frame;

static void logf_(const char *fmt, ...)
{
    va_list ap;
    if (!g_log) return;
    va_start(ap, fmt);
    vfprintf(g_log, fmt, ap);
    va_end(ap);
    fflush(g_log);
}

static float ini_f(const char *key, float def)
{
    char buf[64], path[MAX_PATH], defs[64];
    sprintf(defs, "%g", def);
    sprintf(path, "%s\\GFWide.ini", g_dir);
    GetPrivateProfileStringA("GFWide", key, defs, buf, sizeof buf, path);
    return (float)atof(buf);
}

static int g_fp_state;
static void init_once(void)
{
    HMODULE h;
    char *p;
    if (g_inited) return;
    g_inited = 1;

    GetModuleFileNameA(NULL, g_dir, MAX_PATH);
    p = strrchr(g_dir, '\\');
    if (p) *p = 0;

    cfg_enabled = (int)ini_f("Enabled", 1);
    cfg_zoom    = ini_f("Zoom", 0.75f);
    cfg_margin  = ini_f("Margin", 40);
    cfg_speed   = ini_f("Speed", 6);
    cfg_snap    = ini_f("SnapDistance", 90);
    cfg_flip    = (int)ini_f("FlipY", 0);
    cfg_rect_h  = ini_f("RectHeight", 480);
    cfg_head    = ini_f("HeadHeight", 0.75f);
    cfg_focus   = ini_f("Focus", 0.6f);
    cfg_start   = ini_f("StartPos", 1.0f);
    cfg_dead    = ini_f("DeadZone", 24);
    cfg_cut     = ini_f("CutJump", 50);
    cfg_settle  = (int)ini_f("SettleFrames", 20);
    cfg_walkmap = (int)ini_f("WalkMap", 1);
    cfg_walkdead = ini_f("WalkDeadZone", 4);
    cfg_log     = (int)ini_f("Log", 1);

    if (cfg_log) {
        char lp[MAX_PATH];
        sprintf(lp, "%s\\GFWide.log", g_dir);
        g_log = fopen(lp, "w");
    }
    logf_("GFWide avviato. zoom=%.3f margin=%.0f speed=%.1f flip=%d recth=%.0f\n",
          cfg_zoom, cfg_margin, cfg_speed, cfg_flip, cfg_rect_h);
    logf_("File dei mod per i filmati: %s\n", g_fp_state == 1 ? "attivo" :
          g_fp_state < 0 ? "NON attivo (eseguibile diverso da quello previsto)" : "non inizializzato");

    h = GetModuleHandleA("Lua_orig.dll");
    if (!h) h = LoadLibraryA("Lua_orig.dll");
    if (!h) { logf_("ERRORE: Lua_orig.dll non trovata\n"); return; }
#define R(var, type, name) var = (type)GetProcAddress(h, name); if (!var) logf_("manca %s\n", name)
    R(L_getglobal, pf_getglobal, "lua_getglobal");
    R(L_pushobject, pf_pushobject, "lua_pushobject");
    R(L_pushstring, pf_pushstring, "lua_pushstring");
    R(L_gettable, pf_gettable, "lua_gettable");
    R(L_callfunction, pf_callfunction, "lua_callfunction");
    R(L_lua2C, pf_lua2C, "lua_lua2C");
    R(L_isnumber, pf_is, "lua_isnumber");
    R(L_istable, pf_is, "lua_istable");
    R(L_isnil, pf_is, "lua_isnil");
    R(L_isfunction, pf_is, "lua_isfunction");
    R(L_getnumber, pf_getnumber, "lua_getnumber");
    R(L_beginblock, pf_void, "lua_beginblock");
    R(L_endblock, pf_void, "lua_endblock");
    R(L_pushnumber_raw, void *, "lua_pushnumber");
    R(L_setglobal, pf_setglobal, "lua_setglobal");
    R(L_getstring, pf_getstring, "lua_getstring");
    R(L_isstring, pf_is, "lua_isstring");
#undef R
}

/* Assicura che g_orig_updatetasks sia valido (chiamato dal trampolino prima di saltare). */
void gfw_resolve_orig(void)
{
    HMODULE h;
    if (g_orig_updatetasks) return;
    h = GetModuleHandleA("Lua_orig.dll");
    if (!h) h = LoadLibraryA("Lua_orig.dll");
    if (h) g_orig_updatetasks = (void *)GetProcAddress(h, "lua_updatetasks");
}

static void push_num(float v)
{
    if (g_num_double) ((pf_pushd)L_pushnumber_raw)((double)v);
    else ((pf_pushf)L_pushnumber_raw)(v);
}

/* Capisce se lua_pushnumber vuole float o double: scrive e rilegge una globale. */
static void calibrate_numbers(void)
{
    lua_Object o;
    float got;
    if (g_num_double >= 0 || !L_pushnumber_raw || !L_setglobal) return;
    L_beginblock();
    ((pf_pushf)L_pushnumber_raw)(2.5f);
    L_setglobal("gfw_probe");
    o = L_getglobal("gfw_probe");
    got = (o && L_isnumber(o)) ? (float)L_getnumber(o) : -1.0f;
    L_endblock();
    g_num_double = (got > 2.49f && got < 2.51f) ? 0 : 1;
    logf_("lua_pushnumber: test float -> %.3f, uso %s\n", got, g_num_double ? "double" : "float");
}

/* Proietta (x,y,z) sullo schermo con WorldToScreen. */
static int project(lua_Object fn, float x, float y, float z, float *sx, float *sy)
{
    lua_Object a, b;
    push_num(x); push_num(y); push_num(z);
    if (L_callfunction(fn) != 0) return 0;
    a = L_lua2C(1); b = L_lua2C(2);
    if (!a || !b || !L_isnumber(a) || !L_isnumber(b)) return 0;
    *sx = (float)L_getnumber(a);
    *sy = (float)L_getnumber(b);
    return 1;
}

static unsigned g_trace = 3;
static int g_scene_seen;      /* quante chiamate tracciare passo per passo nel log */
#define TRACE(msg) do { if (g_trace) logf_("  [trace] %s\n", msg); } while (0)

static char g_setname[64];   /* nome del file della scena attuale (currentSet.setFile) */

/* Ritorna 1 se c'e' una scena caricata (system.currentSet e' una tabella) e ne legge il nome. */
static int set_loaded(void)
{
    lua_Object sys, cur, nm;
    sys = L_getglobal("system");
    if (!sys || !L_istable(sys)) return 0;
    L_pushobject(sys);
    L_pushstring("currentSet");
    cur = L_gettable();
    if (!cur || !L_istable(cur)) return 0;
    if (L_getstring && L_isstring) {
        L_pushobject(cur);
        L_pushstring("setFile");
        nm = L_gettable();
        if (nm && L_isstring(nm)) {
            const char *str = L_getstring(nm);
            if (str) { strncpy(g_setname, str, sizeof g_setname - 1); g_setname[sizeof g_setname - 1] = 0; }
        }
    }
    return 1;
}

/* ---------------- Aree camminabili della scena (settori "walk" del file .set) ----------------
 * Alla scena nuova si legge il .set dai DATA*.LAB e si tengono i settori camminabili, raggruppati
 * in zone collegate (settori che hanno vertici in comune). La vista mappa la posizione dei piedi di
 * Manny dentro l'altezza sullo schermo della sua zona su tutta la corsa dello scorrimento: cosi' anche
 * dove Manny si muove in una striscia piccola (es. cb_1_intha) si vede tutto il fondale. */
#define MAXWV 8192
#define MAXWS 2048
static float w_v[MAXWV][3];
static float w_sy[MAXWV];             /* y sullo schermo (spazio 480) della camera attuale */
static unsigned char w_ok[MAXWV];     /* proiezione valida */
static int   w_first[MAXWS], w_n[MAXWS], w_comp[MAXWS];
static int   w_nv, w_ns;
static int   w_dirty;                 /* va riproiettato */
static int   w_cur_comp = -1;         /* zona in cui si trova Manny */
static float g_mpos[3];               /* posizione di Manny nel mondo */
static char  w_loaded_for[64];

static int uf_find(int *p, int i) { while (p[i] != i) { p[i] = p[p[i]]; i = p[i]; } return i; }

static void parse_set(char *buf)
{
    char *line = buf, *next, *p;
    int in_sector = 0, is_walk = 0, reading = 0;
    float x, y, z;
    while (line && *line) {
        next = strchr(line, '\n');
        if (next) *next++ = 0;
        p = line;
        while (*p == ' ' || *p == '\t') p++;
        if (!strncmp(p, "sector", 6) && (p[6] == ' ' || p[6] == '\t')) {
            in_sector = 1; is_walk = 0; reading = 0;
        } else if (in_sector && !strncmp(p, "type", 4) && (p[4] == ' ' || p[4] == '\t')) {
            is_walk = strstr(p + 4, "walk") != NULL;
        } else if (in_sector && !strncmp(p, "vertices:", 9)) {
            reading = is_walk && w_ns < MAXWS;
            if (reading) { w_first[w_ns] = w_nv; p += 9; }
        } else if (!strncmp(p, "numtris", 7) || !strncmp(p, "section", 7)) {
            if (reading) {
                w_n[w_ns] = w_nv - w_first[w_ns];
                if (w_n[w_ns] >= 3) w_ns++; else w_nv = w_first[w_ns];
            }
            reading = 0;
            if (!strncmp(p, "section", 7)) in_sector = 0;
        }
        if (reading && w_nv < MAXWV && sscanf(p, "%f %f %f", &x, &y, &z) == 3) {
            w_v[w_nv][0] = x; w_v[w_nv][1] = y; w_v[w_nv][2] = z; w_nv++;
        }
        line = next;
    }
}

/* Cerca <nome>.set nei DATA*.LAB della cartella del gioco e ne legge i settori camminabili. */
static void load_walk(const char *setname)
{
    WIN32_FIND_DATAA fd;
    HANDLE hf;
    char pat[MAX_PATH], path[MAX_PATH];
    int found = 0, i, j, *par;
    w_nv = w_ns = 0; w_cur_comp = -1;
    strcpy(w_loaded_for, setname);
    sprintf(pat, "%s\\DATA*.LAB", g_dir);
    hf = FindFirstFileA(pat, &fd);
    if (hf == INVALID_HANDLE_VALUE) return;
    do {
        FILE *f;
        unsigned char h[16];
        unsigned n, strsz, k, *ents = NULL;
        char *names = NULL;
        sprintf(path, "%s\\%s", g_dir, fd.cFileName);
        f = fopen(path, "rb");
        if (!f) continue;
        if (fread(h, 1, 16, f) == 16 && !memcmp(h, "LABN", 4)) {
            n = *(unsigned *)(h + 8); strsz = *(unsigned *)(h + 12);
            ents = (unsigned *)malloc(16 * n); names = (char *)malloc(strsz + 1);
            if (ents && names && fread(ents, 16, n, f) == n && fread(names, 1, strsz, f) == strsz) {
                names[strsz] = 0;
                for (k = 0; k < n; k++) {
                    unsigned no = ents[k * 4], off = ents[k * 4 + 1], sz = ents[k * 4 + 2];
                    if (no < strsz && !_stricmp(names + no, setname)) {
                        char *buf = (char *)malloc(sz + 1);
                        if (buf && fseek(f, off, SEEK_SET) == 0 && fread(buf, 1, sz, f) == sz) {
                            buf[sz] = 0; parse_set(buf); found = 1;
                        }
                        free(buf);
                        break;
                    }
                }
            }
        }
        free(ents); free(names);
        fclose(f);
    } while (!found && FindNextFileA(hf, &fd));
    FindClose(hf);

    /* zone collegate: settori con un vertice in comune */
    par = (int *)malloc(sizeof(int) * (w_ns ? w_ns : 1));
    for (i = 0; i < w_ns; i++) par[i] = i;
    for (i = 0; i < w_ns; i++) {
        int a, b;
        for (j = i + 1; j < w_ns; j++) {
            if (uf_find(par, i) == uf_find(par, j)) continue;
            for (a = w_first[i]; a < w_first[i] + w_n[i]; a++) {
                for (b = w_first[j]; b < w_first[j] + w_n[j]; b++)
                    if (fabsf(w_v[a][0] - w_v[b][0]) < 1e-3f && fabsf(w_v[a][1] - w_v[b][1]) < 1e-3f &&
                        fabsf(w_v[a][2] - w_v[b][2]) < 1e-3f) break;
                if (b < w_first[j] + w_n[j]) break;
            }
            if (a < w_first[i] + w_n[i]) par[uf_find(par, i)] = uf_find(par, j);
        }
    }
    for (i = 0; i < w_ns; i++) w_comp[i] = uf_find(par, i);
    free(par);
    w_dirty = 1;
    logf_("aree camminabili di %s: %s, %d settori, %d vertici\n", setname, found ? "trovato" : "NON trovato", w_ns, w_nv);
}

/* Settore camminabile in cui si trova Manny (punto nel poligono in x,y; a parita' quota piu' vicina). */
static int manny_comp(void)
{
    int s, i, j, best = -1;
    float bestd = 1e9f, x = g_mpos[0], y = g_mpos[1], z = g_mpos[2];
    for (s = 0; s < w_ns; s++) {
        int f = w_first[s], n = w_n[s], c = 0;
        float zmin = 1e9f, zmax = -1e9f, d;
        for (i = 0, j = n - 1; i < n; j = i++) {
            float *a = w_v[f + i], *b = w_v[f + j];
            if (((a[1] > y) != (b[1] > y)) && (x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0])) c = !c;
            if (a[2] < zmin) zmin = a[2];
            if (a[2] > zmax) zmax = a[2];
        }
        if (!c) continue;
        d = z < zmin ? zmin - z : z > zmax ? z - zmax : 0.0f;
        if (d < bestd) { bestd = d; best = s; }
    }
    if (best < 0 || bestd > 1.0f) {   /* fuori da tutti i settori: vertice piu' vicino */
        bestd = 1e9f; best = -1;
        for (s = 0; s < w_ns; s++)
            for (i = w_first[s]; i < w_first[s] + w_n[s]; i++) {
                float dx = w_v[i][0] - x, dy = w_v[i][1] - y, dz = w_v[i][2] - z;
                float d = dx * dx + dy * dy + dz * dz;
                if (d < bestd) { bestd = d; best = s; }
            }
        if (bestd > 4.0f) best = -1;     /* oltre 2 unita': non e' in nessuna zona nota */
    }
    return best < 0 ? -1 : w_comp[best];
}

/* Proietta i vertici camminabili con la camera attuale (dentro un blocco Lua). */
static void project_walk(lua_Object fw2s)
{
    int i;
    float sx, sy, s = 480.0f / cfg_rect_h;
    for (i = 0; i < w_nv; i++) {
        w_ok[i] = (unsigned char)project(fw2s, w_v[i][0], w_v[i][1], w_v[i][2], &sx, &sy);
        sx *= s; sy *= s;
        if (w_ok[i] && (sx < -160.0f || sx > 800.0f || sy < -480.0f || sy > 960.0f)) w_ok[i] = 0;
        w_sy[i] = sy;
    }
    w_dirty = 0;
}

/* Altezza sullo schermo (0..480) della zona camminabile di Manny; 0 se non disponibile. */
static int walk_range(float *ymin, float *ymax)
{
    int s, i, n = 0;
    float lo = 1e9f, hi = -1e9f;
    if (w_cur_comp < 0) return 0;
    for (s = 0; s < w_ns; s++) {
        if (w_comp[s] != w_cur_comp) continue;
        for (i = w_first[s]; i < w_first[s] + w_n[s]; i++) {
            if (!w_ok[i]) continue;
            if (w_sy[i] < lo) lo = w_sy[i];
            if (w_sy[i] > hi) hi = w_sy[i];
            n++;
        }
    }
    if (!n) return 0;
    if (lo < 0) lo = 0;
    if (hi > 480.0f) hi = 480.0f;
    *ymin = lo; *ymax = hi;
    return hi - lo >= 8.0f;
}

/* Posizione verticale sullo schermo di piedi (r[3]) e testa (r[1]) di Manny; r[0], r[2] = x. */
static int get_manny_rect_unsafe(float r[4])
{
    lua_Object manny, hactor, fpos, fw2s, o;
    float p[3];
    int i, ok = 0;
    if (!set_loaded()) return 0;
    g_scene_seen = 1;
    manny = L_getglobal("manny");
    fpos = L_getglobal("GetActorPos");
    fw2s = L_getglobal("WorldToScreen");
    if (manny && L_istable(manny) && fpos && L_isfunction(fpos) && fw2s && L_isfunction(fw2s)) {
        L_pushobject(manny);
        L_pushstring("hActor");
        hactor = L_gettable();
        if (hactor && !L_isnil(hactor)) {
            TRACE("GetActorPos");
            L_pushobject(hactor);
            if (L_callfunction(fpos) == 0) {
                ok = 1;
                for (i = 0; i < 3; i++) {
                    o = L_lua2C(i + 1);
                    if (!o || !L_isnumber(o)) { ok = 0; break; }
                    p[i] = (float)L_getnumber(o);
                }
                if (g_trace) logf_("  [trace] pos ok=%d %.3f %.3f %.3f\n", ok, p[0], p[1], p[2]);
                if (ok) { g_mpos[0] = p[0]; g_mpos[1] = p[1]; g_mpos[2] = p[2]; }
                TRACE("WorldToScreen piedi");
                if (ok) ok = project(fw2s, p[0], p[1], p[2], &r[2], &r[3]);
                TRACE("WorldToScreen testa");
                if (ok) ok = project(fw2s, p[0], p[1], p[2] + cfg_head, &r[0], &r[1]);
                TRACE("fatto");
                if (ok && cfg_walkmap) {
                    if (_stricmp(w_loaded_for, g_setname) != 0) load_walk(g_setname);
                    if (g_frame % 60 == 0) w_dirty = 1;   /* la camera puo' essere cambiata */
                    if (w_dirty && w_nv) project_walk(fw2s);
                    w_cur_comp = w_ns ? manny_comp() : -1;
                }
                if (ok && (g_frame % 120 == 0))
                    logf_("frame %u: pos %.3f %.3f %.3f\n", g_frame, p[0], p[1], p[2]);
            }
        } else TRACE("manny.hActor assente");
    } else TRACE("manny o funzioni assenti");
    return ok;
}

static unsigned g_pause_until;    /* dopo un'eccezione, pausa di qualche secondo */
static unsigned g_faults;

static int get_manny_rect(float r[4])
{
    int ok = 0;
    if (!L_getglobal || !L_beginblock || !L_pushnumber_raw) return 0;
    if (g_frame < g_pause_until) return 0;
    if (g_faults >= 5) return 0;
    calibrate_numbers();
    L_beginblock();
    __try {
        ok = get_manny_rect_unsafe(r);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        g_faults++;
        g_pause_until = g_frame + 600;
        logf_("frame %u: ECCEZIONE 0x%08lX nel motore (n. %u), scorrimento in pausa\n",
              g_frame, GetExceptionCode(), g_faults);
        ok = 0;
    }
    L_endblock();
    if (g_trace && g_scene_seen) g_trace--;
    return ok;
}

static int find_program(void)
{
    unsigned i;
    if (!wglGetCurrentContext()) return 0;
    if (!p_glGetUniformLocation) {
        p_glGetUniformLocation = (pf_glGetUniformLocation)wglGetProcAddress("glGetUniformLocation");
        p_glProgramUniform1f   = (pf_glProgramUniform1f)wglGetProcAddress("glProgramUniform1f");
        p_glIsProgram          = (pf_glIsProgram)wglGetProcAddress("glIsProgram");
        if (!p_glGetUniformLocation || !p_glProgramUniform1f || !p_glIsProgram) {
            logf_("ERRORE: funzioni GL mancanti\n");
            return 0;
        }
    }
    if (g_prog && p_glIsProgram(g_prog)) return 1;
    g_prog = 0;
    for (i = 1; i < 4096; i++) {
        if (!p_glIsProgram(i)) continue;
        if (p_glGetUniformLocation(i, "gfw_offset") >= 0) {
            g_prog = i;
            g_loc_off = p_glGetUniformLocation(i, "gfw_offset");
            g_loc_zoom = p_glGetUniformLocation(i, "gfw_zoom");
            logf_("shader finale trovato: programma %u (off=%d zoom=%d)\n", i, g_loc_off, g_loc_zoom);
            return 1;
        }
    }
    return 0;
}

void gfw_frame(void)
{
    float r[4] = {0, 0, 0, 0}, view_h, max_top, dt, k, off;
    ULONGLONG now;
    int have;

    init_once();
    g_frame++;
    if (!cfg_enabled) return;
    if (!find_program()) {
        if (g_frame % 600 == 1) logf_("frame %u: shader finale non ancora trovato (contesto GL=%p)\n", g_frame, wglGetCurrentContext());
        return;
    }

    now = GetTickCount64();
    dt = g_last_tick ? (float)(now - g_last_tick) / 1000.0f : 0.0f;
    if (dt > 0.25f) dt = 0.25f;
    g_last_tick = now;

    view_h = 480.0f * cfg_zoom;
    max_top = 480.0f - view_h;

    have = get_manny_rect(r);
    if (g_frame < 20 || g_frame % 120 == 0)
        logf_("frame %u: %s testa(%.1f,%.1f) piedi(%.1f,%.1f) top=%.1f set=%s\n", g_frame, have ? "ok" : "--", r[0], r[1], r[2], r[3], g_top, g_setname);

    {
        static char last_set[64];
        static float py1 = -1, py2 = -1;
        static int settle = 0, missing = 0;
        const char *why = NULL;
        float s = 480.0f / cfg_rect_h;
        float y1 = r[1] * s, y2 = r[3] * s;
        if (y1 > y2) { float tmp = y1; y1 = y2; y2 = tmp; }

        if (strcmp(last_set, g_setname) != 0) {
            strcpy(last_set, g_setname);
            settle = cfg_settle; why = "cambio scena";
            py1 = py2 = -1;                       /* niente riferimento dalla scena precedente */
            g_target = max_top * cfg_start;       /* finche' Manny non c'e' (di solito il pavimento e' in basso) */
        }
        if (!have) { missing++; }
        else {
            /* Manny che ricompare scorre dolcemente: salta solo se la sua posizione
             * e' cambiata di colpo rispetto all'ultima nota (stacco di camera) */
            if (missing > 2 && settle == 0) why = "Manny ricomparso, scorre";
            if (py1 >= 0 && (fabsf(y1 - py1) > cfg_cut || fabsf(y2 - py2) > cfg_cut)) {
                settle = 5; why = "stacco di camera"; w_dirty = 1;
            }
            missing = 0;
            py1 = y1; py2 = y2;

            {
                float t = g_target < 0 ? max_top * 0.5f : g_target;
                /* centra la vista su un punto del busto di Manny (Focus) con una zona morta;
                 * unico vincolo: la testa resta visibile. */
                float want = y1 + (y2 - y1) * cfg_focus - view_h * 0.5f, dead = cfg_dead, wlo, whi;
                if (cfg_walkmap && walk_range(&wlo, &whi)) {
                    /* piedi in cima all'area camminabile = vista in alto, in fondo = vista in basso */
                    float u = (y2 - wlo) / (whi - wlo);
                    static float plo = -1, phi = -1;
                    if (u < 0) u = 0;
                    if (u > 1) u = 1;
                    want = u * max_top;
                    dead = cfg_walkdead;
                    if (fabsf(wlo - plo) > 2.0f || fabsf(whi - phi) > 2.0f) {
                        logf_("frame %u: area camminabile di Manny y %.0f-%.0f (%s, zona %d)\n", g_frame, wlo, whi, g_setname, w_cur_comp);
                        plo = wlo; phi = whi;
                    }
                }
                if (settle > 0) t = want;            /* subito dopo uno stacco: posizione esatta */
                else if (want > t + dead) t = want - dead;
                else if (want < t - dead) t = want + dead;
                /* i piedi restano sempre visibili (hanno la precedenza sulla testa) */
                if (y1 - cfg_margin < t) t = y1 - cfg_margin;
                if (y2 + cfg_margin > t + view_h) t = y2 + cfg_margin - view_h;
                if (t < 0) t = 0;
                if (t > max_top) t = max_top;
                g_target = t;
            }
        }
        if (g_target < 0) g_target = max_top * 0.5f;
        if (why) logf_("frame %u: %s (%s), testa %.0f piedi %.0f\n", g_frame, why, g_setname, y1, y2);

        /* la vista salta solo durante gli stacchi (cambio scena, cambio camera);
         * altrimenti scorre sempre, anche se la distanza e' grande */
        if (g_top < 0 || settle > 0) {
            if (g_top >= 0 && fabsf(g_target - g_top) > 1.0f && settle == 1)
                logf_("frame %u: salto a fine assestamento %.0f -> %.0f\n", g_frame, g_top, g_target);
            g_top = g_target;
        } else {
            k = 1.0f - expf(-cfg_speed * dt);
            g_top += (g_target - g_top) * k;
        }
        if (settle > 0) settle--;
    }

    /* da bordo alto (pixel, y verso il basso) a spostamento in coordinate texture (v verso l'alto) */
    off = 0.5f - (g_top + view_h * 0.5f) / 480.0f;
    if (cfg_flip) off = -off;
    p_glProgramUniform1f(g_prog, g_loc_off, off);
    if (g_loc_zoom >= 0) p_glProgramUniform1f(g_prog, g_loc_zoom, cfg_zoom);
}

/* Trampolino: chiama gfw_frame preservando registri e stack, poi salta all'originale
 * senza toccare gli argomenti (la firma originale di lua_updatetasks non ci interessa). */
__declspec(naked) void gfw_updatetasks(void)
{
    __asm {
        pushad
        pushfd
        call gfw_frame
        call gfw_resolve_orig
        popfd
        popad
        jmp dword ptr [g_orig_updatetasks]
    }
}


/* ---------------- File dei mod letti dal lettore dei filmati (completa GrimMod) ----------------
 * GrimMod sostituisce i file dei .LAB agganciando solo apri/leggi/chiudi del motore e restituisce
 * un FILE* della UCRT al posto del numero di file del motore (1..128). Il lettore dei filmati SMUSH
 * usa anche posizione/salto/dimensione: con un FILE* quelle funzioni falliscono e il gioco si chiude.
 * Qui si agganciano le funzioni mancanti: se il "file" e' un FILE* (valore > 128) si usa la UCRT
 * (la stessa DLL di GrimMod), altrimenti si prosegue nel motore. Solo per l'eseguibile GOG v5 noto:
 * se i byte attesi non corrispondono non si tocca nulla. */
typedef int  (__cdecl *pf_fseek)(void *, long, int);
typedef long (__cdecl *pf_ftell)(void *);
typedef int  (__cdecl *pf_feof)(void *);
static pf_fseek u_fseek;
static pf_ftell u_ftell;
static pf_feof  u_feof;

#define MODDED(f) ((unsigned int)(f) > 0x80u)

static int ucrt_ok(void)
{
    HMODULE m;
    if (u_fseek) return 1;
    m = GetModuleHandleA("ucrtbase.dll");
    if (!m) return 0;
    u_ftell = (pf_ftell)GetProcAddress(m, "ftell");
    u_feof  = (pf_feof)GetProcAddress(m, "feof");
    u_fseek = (pf_fseek)GetProcAddress(m, "fseek");
    return u_fseek && u_ftell && u_feof;
}

typedef struct { DWORD addr; int len; const char *bytes; void *hook; void **tramp; const char *name; } patch_t;
static int g_fp_state;   /* 0 = non provato, 1 = applicato, -1 = eseguibile diverso */
static void *t_seek, *t_tell, *t_eof, *t_size, *t_write, *t_c930, *t_cc60, *t_d8b0;

static int __cdecl hk_seek(void *f, long off, int whence)
{
    if (MODDED(f) && ucrt_ok()) return u_fseek(f, off, whence) ? 1 : 0;
    return ((int (__cdecl *)(void *, long, int))t_seek)(f, off, whence);
}
static long __cdecl hk_tell(void *f)
{
    if (MODDED(f) && ucrt_ok()) return u_ftell(f);
    return ((long (__cdecl *)(void *))t_tell)(f);
}
static int __cdecl hk_eof(void *f)
{
    if (MODDED(f) && ucrt_ok()) return u_feof(f) ? 1 : 0;
    return ((int (__cdecl *)(void *))t_eof)(f);
}
/* scrittura e altre funzioni: per i file dei mod (sola lettura) non fanno nulla */
static int __cdecl hk_write(void *f, void *a, int b)
{
    if (MODDED(f)) return 0;
    return ((int (__cdecl *)(void *, void *, int))t_write)(f, a, b);
}
static int __cdecl hk_c930(void *f, void *a, int b)
{
    if (MODDED(f)) return 0;
    return ((int (__cdecl *)(void *, void *, int))t_c930)(f, a, b);
}
static int __cdecl hk_d8b0(void *f)
{
    if (MODDED(f)) return 0;
    return ((int (__cdecl *)(void *))t_d8b0)(f);
}
/* cc60 ha argomenti variabili (tipo fprintf): si inoltra con un salto, senza toccare lo stack */
static __declspec(naked) void hk_cc60(void)
{
    __asm {
        mov eax, [esp + 4]
        cmp eax, 0x80
        ja skip
        jmp dword ptr [t_cc60]
    skip:
        xor eax, eax
        ret
    }
}

/* Dimensione per nome: se il file e' sostituito da un mod (stessa ricerca di GrimMod,
 * Mods\*\assets\*\<nome minuscolo>) restituisce la dimensione di quel file. */
static int modded_size(const char *name, long *size)
{
    char low[MAX_PATH], pat[MAX_PATH], path[MAX_PATH];
    WIN32_FIND_DATAA a, b;
    HANDLE ha, hb;
    int i, found = 0;
    if (!name || strlen(name) >= 200) return 0;
    for (i = 0; name[i]; i++) low[i] = (char)tolower((unsigned char)name[i]);
    low[i] = 0;
    ha = FindFirstFileA("Mods\\*", &a);
    if (ha == INVALID_HANDLE_VALUE) return 0;
    do {
        if (!(a.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || a.cFileName[0] == '.') continue;
        sprintf(pat, "Mods\\%s\\assets\\*", a.cFileName);
        hb = FindFirstFileA(pat, &b);
        if (hb == INVALID_HANDLE_VALUE) continue;
        do {
            WIN32_FILE_ATTRIBUTE_DATA fa;
            if (!(b.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || b.cFileName[0] == '.') continue;
            sprintf(path, "Mods\\%s\\assets\\%s\\%s", a.cFileName, b.cFileName, low);
            if (GetFileAttributesExA(path, GetFileExInfoStandard, &fa) &&
                !(fa.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)) {
                *size = (long)fa.nFileSizeLow;
                found = 1;
            }
        } while (!found && FindNextFileA(hb, &b));
        FindClose(hb);
    } while (!found && FindNextFileA(ha, &a));
    FindClose(ha);
    return found;
}
static long __cdecl hk_size(const char *name)
{
    long sz;
    if (modded_size(name, &sz)) return sz;
    return ((long (__cdecl *)(const char *))t_size)(name);
}

static patch_t g_patches[] = {
    { 0x41cb20, 7, "\x55\x8b\xec\x53\x8b\x5d\x08", (void *)hk_seek,  &t_seek,  "seek" },
    { 0x41ca80, 7, "\x55\x8b\xec\x53\x8b\x5d\x08", (void *)hk_tell,  &t_tell,  "tell" },
    { 0x41c9e0, 7, "\x55\x8b\xec\x53\x8b\x5d\x08", (void *)hk_eof,   &t_eof,   "eof" },
    { 0x41c930, 7, "\x55\x8b\xec\x53\x8b\x5d\x08", (void *)hk_c930,  &t_c930,  "c930" },
    { 0x41e1b0, 6, "\x55\x8b\xec\x83\xec\x08",     (void *)hk_write, &t_write, "write" },
    { 0x41cc60, 9, "\x55\x8b\xec\x81\xec\x04\x04\x00\x00", (void *)hk_cc60, &t_cc60, "cc60" },
    { 0x41d8b0, 6, "\x55\x8b\xec\x8b\x45\x08",     (void *)hk_d8b0,  &t_d8b0,  "d8b0" },
    { 0x41f110, 9, "\x55\x8b\xec\x81\xec\x1c\x02\x00\x00", (void *)hk_size, &t_size, "size" },
};

static void install_file_patches(void)
{
    int i, n = sizeof(g_patches) / sizeof(g_patches[0]);
    unsigned char *mem;
    DWORD old, delta = (DWORD)GetModuleHandleA(NULL) - 0x400000;   /* l'eseguibile puo' essere rilocato */
    for (i = 0; i < n; i++)      /* tutti o nessuno */
        if (memcmp((void *)(g_patches[i].addr + delta), g_patches[i].bytes, g_patches[i].len) != 0) { g_fp_state = -1; return; }
    mem = (unsigned char *)VirtualAlloc(NULL, 4096, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
    if (!mem) return;
    for (i = 0; i < n; i++) {
        patch_t *p = &g_patches[i];
        unsigned char *t = mem + i * 32, *a = (unsigned char *)(p->addr + delta);
        memcpy(t, a, p->len);                                   /* trampolino: prologo originale */
        t[p->len] = 0xE9;                                        /* + salto al resto della funzione */
        *(DWORD *)(t + p->len + 1) = (DWORD)(a + p->len) - (DWORD)(t + p->len + 5);
        *p->tramp = t;
        VirtualProtect(a, p->len, PAGE_EXECUTE_READWRITE, &old);
        a[0] = 0xE9;
        *(DWORD *)(a + 1) = (DWORD)p->hook - (DWORD)(a + 5);
        memset(a + 5, 0x90, p->len - 5);
        VirtualProtect(a, p->len, old, &old);
    }
    FlushInstructionCache(GetCurrentProcess(), NULL, 0);
    g_fp_state = 1;
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD reason, LPVOID r)
{
    (void)h; (void)r;
    if (reason == DLL_PROCESS_ATTACH) install_file_patches();
    if (reason == DLL_PROCESS_DETACH && g_log) { fclose(g_log); g_log = NULL; }
    return TRUE;
}
