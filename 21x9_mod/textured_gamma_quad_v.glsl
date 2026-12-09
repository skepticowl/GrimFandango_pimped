#version 330
// [GrimFandango_pimped] final quad. Marks the full-screen quad (for the pixel shader filters) and,
// if GFW_CROP < 1, crops vertically with scrolling (21x9_mod, 16:9 -> 21:9).
// gfw_offset / gfw_zoom come from the DLL (Lua.dll proxy, GFWide.ini Enabled=1);
// without the DLL they are 0 and GFW_CROP is applied centred.
in vec3 vs_Position;
in vec2 vs_TexCoord;
out vec2 ps_TexCoord;
out float ps_gfwFull;
uniform float gfw_offset;
uniform float gfw_zoom;
const float GFW_CROP = 0.75;   // 1.0 = 16x9_mod (no crop), 0.75 = 21x9_mod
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
