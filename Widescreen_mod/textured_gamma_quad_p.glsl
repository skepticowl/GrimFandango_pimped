#version 330
// [GrimFandango_pimped] passaggio finale: gamma originale + (solo a schermo intero, modalita' 16:9)
//   1. ricampionamento bicubico Catmull-Rom
//   2. riduzione del dithering: filtro bilaterale che leviga le zone uniformi
//      (muri, cieli, ombre) ma si ferma sui bordi
//   3. nitidezza applicata solo dove c'e' un bordo vero, non sul rumore
//   4. antialiasing FXAA: leviga i bordi seghettati dei personaggi 3D
//
// ---- impostazioni --------------------------------------------------------
const float GFW_BICUBIC   = 0.0;   // 1 = bicubico Catmull-Rom, 0 = bilineare originale
const float GFW_DENOISE   = 0.4;   // levigatura del dithering: 0 = spenta, 1 = piena
const float GFW_NOISE     = 0.03;  // differenza di colore considerata "rumore" (0.03-0.08)
                                   //   alzala se il dithering resta visibile,
                                   //   abbassala se i dettagli fini si impastano
const float GFW_SIGMA     = 1.5;   // ampiezza della levigatura in pixel (1.0-3.0)
const float GFW_FXAA      = 0.5;   // antialiasing: 0 = spento, 1 = pieno
const float GFW_FXAA_EDGE = 0.166; // contrasto minimo per trattare un bordo (0.063-0.25):
                                   //   piu' basso = leviga di piu', piu' alto = solo bordi netti
const float GFW_SHARPNESS = 0.0;   // nitidezza sui bordi: 0 = spenta, 1 = forte
const float GFW_GAMMA     = 1.0;   // contrasto/scurimento: 1.0 = come il gioco originale,
                                   //   ~1.25 con luminosita' "normale" = identica ai file
// --------------------------------------------------------------------------
const int   GFW_RADIUS    = 3;     // raggio del filtro (7x7 campioni)

layout(std140) uniform PSConstants {
     vec4    MultiplyColor;     vec4    TexelSizeDesaturateGamma;     vec4    ColorKey;
} constantsP;
uniform sampler2D ps_Texture0;
in vec2 ps_TexCoord;
in float ps_gfwFull;
out vec4 ps_result;

ivec2 gfwSize;

vec3 fetchT(ivec2 p)
{
  return texelFetch(ps_Texture0, clamp(p, ivec2(0), gfwSize - 1), 0).rgb;
}

// Catmull-Rom a 16 campioni con texelFetch (indipendente dal filtro del sampler)
vec3 sampleCatmullRom(vec2 uv)
{
  vec2 pos = uv * vec2(gfwSize) - 0.5;
  vec2 b = floor(pos);
  vec2 f = pos - b;
  vec2 w0 = f * (-0.5 + f * (1.0 - 0.5 * f));
  vec2 w1 = 1.0 + f * f * (-2.5 + 1.5 * f);
  vec2 w2 = f * (0.5 + f * (2.0 - 1.5 * f));
  vec2 w3 = f * f * (-0.5 + 0.5 * f);
  float wx[4] = float[4](w0.x, w1.x, w2.x, w3.x);
  float wy[4] = float[4](w0.y, w1.y, w2.y, w3.y);
  ivec2 ib = ivec2(b) - 1;
  vec3 acc = vec3(0.0);
  for (int j = 0; j < 4; j++) {
    vec3 row = vec3(0.0);
    for (int i = 0; i < 4; i++)
      row += fetchT(ib + ivec2(i, j)) * wx[i];
    acc += row * wy[j];
  }
  return acc;
}

float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }

// FXAA (Lottes): cerca la direzione del bordo e media lungo di essa, solo dove
// il contrasto locale e' alto; le zone uniformi restano intatte
vec3 gfwFxaa(vec2 uv, vec3 rgbM)
{
  vec2 r = 1.0 / vec2(gfwSize);
  vec3 rgbNW = texture(ps_Texture0, uv + vec2(-1.0, -1.0) * r).rgb;
  vec3 rgbNE = texture(ps_Texture0, uv + vec2( 1.0, -1.0) * r).rgb;
  vec3 rgbSW = texture(ps_Texture0, uv + vec2(-1.0,  1.0) * r).rgb;
  vec3 rgbSE = texture(ps_Texture0, uv + vec2( 1.0,  1.0) * r).rgb;
  float lNW = luma(rgbNW), lNE = luma(rgbNE), lSW = luma(rgbSW), lSE = luma(rgbSE);
  float lM = luma(rgbM);
  float lMin = min(lM, min(min(lNW, lNE), min(lSW, lSE)));
  float lMax = max(lM, max(max(lNW, lNE), max(lSW, lSE)));
  if (lMax - lMin < max(0.0312, lMax * GFW_FXAA_EDGE)) return rgbM;
  vec2 dir = vec2(-((lNW + lNE) - (lSW + lSE)), (lNW + lSW) - (lNE + lSE));
  float reduce = max((lNW + lNE + lSW + lSE) * (0.25 / 8.0), 1.0 / 128.0);
  float rcpMin = 1.0 / (min(abs(dir.x), abs(dir.y)) + reduce);
  dir = clamp(dir * rcpMin, vec2(-8.0), vec2(8.0)) * r;
  vec3 rgbA = 0.5 * (texture(ps_Texture0, uv + dir * (1.0 / 3.0 - 0.5)).rgb +
                     texture(ps_Texture0, uv + dir * (2.0 / 3.0 - 0.5)).rgb);
  vec3 rgbB = rgbA * 0.5 + 0.25 * (texture(ps_Texture0, uv - dir * 0.5).rgb +
                                   texture(ps_Texture0, uv + dir * 0.5).rgb);
  float lB = luma(rgbB);
  return (lB < lMin || lB > lMax) ? rgbA : rgbB;
}

void main ()
{
  vec3 col;
  if (ps_gfwFull > 0.5) {
    gfwSize = textureSize(ps_Texture0, 0);
    vec3 base = (GFW_BICUBIC > 0.5) ? sampleCatmullRom(ps_TexCoord)
                                    : texture(ps_Texture0, ps_TexCoord).rgb;
    if (GFW_FXAA > 0.0)
      base = mix(base, gfwFxaa(ps_TexCoord, base), GFW_FXAA);
    col = base;

    if (GFW_DENOISE > 0.0 || GFW_SHARPNESS > 0.0) {
      vec2 p = ps_TexCoord * vec2(gfwSize) - 0.5;   // posizione continua in texel
      ivec2 c = ivec2(floor(p + 0.5));             // texel piu' vicino
      float inv2s2 = 1.0 / (2.0 * GFW_SIGMA * GFW_SIGMA);
      float inv2r2 = 1.0 / (2.0 * GFW_NOISE * GFW_NOISE);
      vec3 bil = vec3(0.0); float bw = 0.0;      // bilaterale (levigatura)
      vec3 g = vec3(0.0);   float gw = 0.0;      // gaussiana piccola (per la nitidezza)
      float lmin = 1.0, lmax = 0.0;              // contrasto locale 3x3
      for (int dy = -GFW_RADIUS; dy <= GFW_RADIUS; dy++) {
        for (int dx = -GFW_RADIUS; dx <= GFW_RADIUS; dx++) {
          ivec2 q = c + ivec2(dx, dy);
          vec3 t = fetchT(q);
          vec2 d = vec2(q) - p;
          float d2 = dot(d, d);
          vec3 diff = t - base;
          float w = exp(-d2 * inv2s2 - dot(diff, diff) * inv2r2);
          bil += t * w; bw += w;
          if (abs(dx) <= 1 && abs(dy) <= 1) {
            float wg = exp(-d2);                 // sigma ~0.7 texel
            g += t * wg; gw += wg;
            float l = luma(t);
            lmin = min(lmin, l); lmax = max(lmax, l);
          }
        }
      }
      vec3 smoothc = bil / max(bw, 1e-5);
      col = mix(base, smoothc, GFW_DENOISE);

      // nitidezza solo sui bordi veri: il contrasto locale deve superare il rumore
      float edge = smoothstep(GFW_NOISE * 1.5, GFW_NOISE * 5.0, lmax - lmin);
      vec3 detail = base - g / max(gw, 1e-5);
      col += detail * (GFW_SHARPNESS * 1.5) * edge;
    }
    col = clamp(col, 0.0, 1.0);
  } else {
    col = texture(ps_Texture0, ps_TexCoord).rgb;
  }
  vec4 tmpvar_1;
  tmpvar_1.w = 1.0;
  tmpvar_1.xyz = pow(col, vec3((0.8 * GFW_GAMMA * constantsP.TexelSizeDesaturateGamma.w)));
  ps_result = (tmpvar_1 * constantsP.MultiplyColor);
}
