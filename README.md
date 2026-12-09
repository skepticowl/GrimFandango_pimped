# GrimFandango_pimped: picture and sound upgrades for Grim Fandango Remastered

*[Versione italiana più sotto](#italiano)*

> **Disclaimer.** This is an unofficial, non-commercial fan project. It is not affiliated with,
> endorsed or sponsored by Disney, Lucasfilm, LucasArts or Double Fine Productions.
> *Grim Fandango* and all related names and trademarks belong to their respective owners.
> You need a legally purchased copy of Grim Fandango Remastered to use it.
> If you are a rights holder and object to any content here, please open an issue and it will be removed promptly.

GrimFandango_pimped is a set of add-ons for **Grim Fandango Remastered** (PC, tested on the GOG version).
It builds on [GrimMod](https://github.com/TheHexagonCodes/grimmod) and the
[GrimHD](https://hexagon.codes/grimhd) high-resolution backgrounds by TheHexagonCodes.

| Part | What it does | Needs |
|---|---|---|
| `shader_mod` | Final-pass shader: anti-dithering (bilateral filter), FXAA on 3D characters, optional bicubic resampling and edge sharpening, gamma control | the game only |
| `Widescreen_mod` | For 21:9 monitors: crops the game's 16:9 mode to 21:9 and scrolls the view vertically to follow Manny | the game only |
| `ai/` | Pipeline to redraw the GrimHD backgrounds with an image model (Gemini) or by hand, align them to the original pixel-for-pixel and install them as a GrimMod mod. Overlays and animations are rebuilt to match | GrimHD + GrimMod, Python, ffmpeg |
| `audio/` | Decoder for the game's MCMP/VIMA voices and tools to resample them properly to 48 kHz and package them as a patch `.LAB` | Python |

**No game assets are included.** This repository contains only code and settings.
You produce every background, overlay or audio file yourself from your own copy of the game.

## Requirements

- Grim Fandango Remastered (GOG; Steam should work but is untested)
- For `ai/`: [GrimMod 1.1.0 + GrimHD 1.0.1](https://hexagon.codes/grimhd), Python 3.10+ with
  `numpy opencv-python scipy`, and `ffmpeg` on the PATH
- For `ai/gemini_batch.py`: a Gemini API key in the environment variable `GEMINI_API_KEY`
  (billing required; about $0.13 per image at 2K)

## Install

Put this folder **inside the game folder**, next to `GrimFandango.exe`. The folder name does not matter.
The scripts find the game from there; to use another location, set `GF_GAME`.

Close the game before running any script.

### 16:9 TV (picture filters only)

1. In the game, choose the **16:9** format in the *Special* menu (not in the graphics options).
2. Run `Widescreen_mod\disattiva_Widescreen_mod.bat`. It installs the `shader_mod` shaders
   (the originals are saved to `GrimFandango_pimped_backup` the first time).

Tune the filters in the settings block at the top of `shader_mod/textured_gamma_quad_p.glsl`.

### 21:9 monitor (crop + scroll following Manny)

1. Get `Lua.dll` from the [Releases](../../releases) page and put it in `Widescreen_mod\`,
   or build it with `src\build.bat` (Visual Studio 2022 Build Tools, x86).
2. In the game, choose **16:9** in the *Special* menu.
3. Run `Widescreen_mod\installa_Widescreen_mod.bat`. The game's own `Lua.dll` is renamed to
   `Lua_orig.dll`, and the proxy forwards every call to it.
4. Settings are in `GFWide.ini` in the game folder (comments in the file; the name comes from the project's earlier codename).

`disattiva_Widescreen_mod.bat` goes back to the TV setup. `disinstalla_tutto.bat` restores
the original shaders and `Lua.dll`.

### AI backgrounds

```
python ai\gfai.py export            # copies the GrimHD backgrounds to ai_todo\<year>\<area>\
python ai\gemini_batch.py --prova   # dry run: lists the work and the estimated cost
python ai\gemini_batch.py anno1     # redraws year 1 with Gemini, then aligns and installs
python ai\gfai.py install           # aligns images you placed in ai_done\ and installs them
python ai\gfai.py remove <name>     # goes back to the GrimHD background for one room
```

Results go into `Mods\gfai`, which takes priority over `Mods\grimhd`. Images that move or
deform too much are rejected (see the thresholds in `gfai.py` and `ai_report.txt`).
**Check every image:** image models sometimes add objects or change colours.
Rooms listed in `ai/escludi.txt` are never redrawn. The prompt is in `ai/prompt.txt`.

### Voices

`audio/mcmp.py` decodes the voice files. `audio/build_voices.py` resamples the chosen lines
to 48 kHz and writes them uncompressed. `audio/make_lab.py <folder> VOXPATCH001.LAB` packs
them into a patch archive placed in the game folder. (A GrimMod mod folder does not work
for voices: the game asserts in `RES.C`.)

## How it works (short)

- The remaster draws the final 4:3 or 16:9 image as one full-screen quad with the external
  shader `x86/shaders/compiled/textured_gamma_quad_*.glsl`. GrimFandango_pimped replaces that shader.
- `Lua.dll` is a proxy for the game's Lua 3.1 runtime. It hooks `lua_updatetasks` once per
  frame, reads Manny's position (`GetActorPos` + `WorldToScreen`) and passes a vertical
  offset to the shader through the `gfw_offset` uniform.

## Credits and license

- GrimMod and GrimHD: TheHexagonCodes. GrimFandango_pimped does not include or modify them.
- MCMP/VIMA decoder ported from [ScummVM](https://www.scummvm.org/) (GPL-3.0).
- Grim Fandango is © LucasArts / Double Fine. This is an unofficial fan project.

GrimFandango_pimped is released under the **GNU GPL v3** (see `LICENSE`), as required by the ScummVM-derived code.

---

## Italiano

> **Avviso.** Progetto amatoriale non ufficiale e senza scopo di lucro, non affiliato né approvato da
> Disney, Lucasfilm, LucasArts o Double Fine Productions. *Grim Fandango* e i relativi marchi
> appartengono ai rispettivi proprietari. Serve una copia del gioco acquistata legalmente.
> Se sei titolare dei diritti e vuoi che qualcosa venga rimosso, apri una issue: lo toglieremo subito.

GrimFandango_pimped è un insieme di aggiunte per **Grim Fandango Remastered** (GOG) basato su GrimMod e
sui fondali GrimHD di TheHexagonCodes. Contiene:

- shader con anti-dithering e FXAA;
- ritaglio 21:9 con scorrimento che segue Manny;
- pipeline per rielaborare i fondali con l'AI;
- strumenti per ricampionare le voci.

**Il repository non contiene file del gioco.** Fondali e voci li generi tu partendo dalla tua copia.

Installazione: metti questa cartella nella cartella del gioco (ad esempio come `GrimFandango_pimped`) e usa i `.bat`
descritti sopra. Nel gioco scegli il formato 16:9 nel menu *Speciale*.
