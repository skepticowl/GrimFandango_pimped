#version 330
// [GrimFandango_pimped] quad finale. Marca il quad a schermo intero (filtri del pixel shader) e,
// se GFW_CROP < 1, ritaglia in verticale con scorrimento (Widescreen_mod, 16:9 -> 21:9).
// gfw_offset / gfw_zoom arrivano dalla DLL (Lua.dll proxy, GFWide.ini Enabled=1);
// senza DLL valgono 0 e si usa GFW_CROP centrato.
in vec3 vs_Position;
in vec2 vs_TexCoord;
out vec2 ps_TexCoord;
out float ps_gfwFull;
uniform float gfw_offset;
uniform float gfw_zoom;
const float GFW_CROP = 0.75;   // 1.0 = TV 16:9 (nessun ritaglio), 0.75 = Widescreen_mod 21:9
void main ()
{
  vec4 tmpvar_1;
  tmpvar_1.w = 1.0;
  tmpvar_1.xyz = vs_Position;
  gl_Position = tmpvar_1;
  vec2 tc = vs_TexCoord;
  ps_gfwFull = 0.0;
  if (abs(vs_Position.x) > 0.999 && abs(vs_Position.y) > 0.999) {
    ps_gfwFull = 1.0;
    float z = (gfw_zoom > 0.0) ? gfw_zoom : GFW_CROP;
    float lim = (1.0 - z) * 0.5;
    tc.y = 0.5 + clamp(gfw_offset, -lim, lim) + (vs_TexCoord.y - 0.5) * z;
  }
  ps_TexCoord = tc;
}
