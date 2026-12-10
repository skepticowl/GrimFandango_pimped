# GrimFandango_pimped: picture and sound upgrades for Grim Fandango Remastered

**Website with interactive before/after comparisons: https://skepticowl.github.io/GrimFandango_pimped/**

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
| `16x9_mod` | For TVs and normal 16:9 screens: final-pass shader with anti-dithering (bilateral filter), FXAA on 3D characters, optional bicubic resampling, sharpening and gamma | the game only |
| `21x9_mod` | For ultrawide monitors: the same filters, plus a 21:9 crop of the game's 16:9 picture that scrolls up and down to follow Manny | the game only |
| AI backgrounds | Redrawn backgrounds aligned pixel-for-pixel to GrimHD, with matching overlays and animations (ready-made download, or make your own with `ai/`) | GrimMod + GrimHD |
| In-scene movies | Recoloured movies that play over the AI backgrounds (elevators, crowds...), with the `Lua.dll` fix that lets the game load them from a mod | AI backgrounds |
| `make_voices.bat` | Rebuilds Manny's voice lines at 48 kHz from your own game files | Python |

## Before / after

GrimHD backgrounds (left) and the AI-redrawn backgrounds from the release (right).
Geometry is aligned pixel-for-pixel, so characters, overlays and walk boxes still match.

![mo_1_winws](docs/img/mo_1_winws.jpg)
![re_0_estla](docs/img/re_0_estla.jpg)
![pk_0_widha](docs/img/pk_0_widha.jpg)
![ha_1_revls](docs/img/ha_1_revls.jpg)

## Requirements

- Grim Fandango Remastered (GOG; Steam should work but is untested)
- For the AI backgrounds: [GrimMod 1.1.0 + GrimHD 1.0.1](https://hexagon.codes/grimhd)
- For the voices: Python 3.10+ with `numpy scipy` (`pip install numpy scipy`)
- Only to make your own backgrounds: Python with `numpy opencv-python scipy`, `ffmpeg` on the PATH,
  and for `ai/redraw_with_gemini.py` a Gemini API key in `GEMINI_API_KEY` (about $0.13 per image at 2K)

## Install

1. Download the source zip from the [latest release](../../releases/latest) and extract it **inside the
   game folder**, next to `GrimFandango.exe`. The folder name does not matter.
2. Close the game before running any of the scripts below.
3. In the game, choose the **16:9** format in the *Special* menu (not in the graphics options).

The first time any mod is installed, the original shaders are saved to `GrimFandango_pimped_backup`.

### Launcher

`launcher\Grim Fandango.cmd` opens a small window. Pick the version to play: the full mod (GrimHD + AI backgrounds),
GrimHD only, or the original game with no mods (useful to find out where a problem comes from). Then
click **16:9** or **21:9**: the launcher sets everything up and starts the game, so you do not need the
scripts below. 21:9 needs `Lua.dll` in `21x9_mod\` (see below) and is not available for the original game.
Whatever a version switches off is moved to `GrimFandango_pimped_backup\disabled`, not deleted, and
`uninstall_all.bat` puts it back. From a command line:
`launcher\GrimLauncher.ps1 -Apply 16:9|21:9 -Version full|grimhd|original`.

### 16x9_mod: TVs and normal monitors

Run `16x9_mod\install_16x9_mod.bat`. Tune the filters in the settings block at the top of
`16x9_mod\textured_gamma_quad_p.glsl`, then run the script again.

### 21x9_mod: ultrawide monitors

1. Download `Lua.dll` from the [latest release](../../releases/latest) and put it in `21x9_mod\`
   (or build it with `src\build.bat`, Visual Studio 2022 Build Tools, x86).
2. Run `21x9_mod\install_21x9_mod.bat`. The game's own `Lua.dll` is renamed to `Lua_orig.dll`,
   and the proxy forwards every call to it.
3. Settings are in `GFWide.ini` in the game folder (each one is explained in the file).

Switch back with `16x9_mod\install_16x9_mod.bat`. Remove everything with `uninstall_all.bat`.

### AI backgrounds

**Ready-made:** install GrimMod and GrimHD first, then download
[`GrimFandango_pimped_AI_backgrounds_v0.4.1.zip`](https://github.com/skepticowl/GrimFandango_pimped/releases/download/v0.4.1/GrimFandango_pimped_AI_backgrounds_v0.4.1.zip)
(1.8 GB, years 1–4) and extract it into the game folder. It creates `Mods\gfai` (the backgrounds) and
`GrimFandango_pimped_movies` (the in-scene movies, see below). To remove the backgrounds, delete `Mods\gfai`.

**Updating from an older version:** delete `Mods\gfai` before extracting the new zip. Some files were
removed on purpose (for example the keno board numbers, the underwater ship and the submarine scenes, which now use GrimHD),
and extracting over the old folder would keep them.

**In-scene movies:** some animations (elevators, crowds, conveyor belts, doors, vaults and about 40 others)
are small 640x480 movies, not images. GrimHD does not
upscale them, so they showed the old colours over the AI backgrounds. The zip has recoloured versions:
run `GrimFandango_pimped_movies\install_movies.bat` after extracting. The game can only load these
movies from a mod with the `Lua.dll` proxy, so the script installs it too (with scrolling off;
the 21:9 mod uses the same `Lua.dll`). Without the proxy the game would crash when a movie starts,
which is why the movies are not copied into `Mods\gfai` directly. `uninstall_all.bat` removes them
together with the proxy.

**Make your own** (or redo rooms you do not like):

```
python ai\backgrounds.py export              # copies the GrimHD backgrounds to ai_todo\<year>\<area>\
python ai\redraw_with_gemini.py --dry-run    # lists the work and the estimated cost
python ai\redraw_with_gemini.py year1        # redraws year 1 with Gemini, then aligns and installs
python ai\backgrounds.py install             # aligns images you put in ai_done\ and installs them
python ai\backgrounds.py remove <name>       # goes back to the GrimHD background for one room
```

`install_ai_backgrounds.bat` runs the `install` step. Results go into `Mods\gfai`, which takes priority
over `Mods\grimhd`. Images that move or deform too much are rejected (thresholds in `ai\backgrounds.py`,
details in `ai_report.txt`). **Check every image:** image models sometimes add objects or change colours.
Image models also tend to lift the shadows: `TONE_MATCH` in `ai\backgrounds.py` brings the dark and
middle tones back to GrimHD's for each room, while the brightest tones (lamps, windows, new light)
stay as the model drew them.
Rooms listed in `ai\exclude.txt` are never redrawn. The prompt is in `ai\prompt.txt`.

### Voices

The game plays its 24 kHz voices through a poor resampler. Run `make_voices.bat` for English voices,
or add the language of your game: `make_voices.bat it` (also `fr`, `es`, `de`, `pt`). It takes
Manny's lines from your game, resamples them properly to 48 kHz with bass -3 dB and writes
`VOXPATCH001.LAB` into the game folder (about 650 MB, under a minute). To go back to the original
voices, delete that file.

Tools in `audio\`: `mcmp.py` decodes the game's MCMP/VIMA voice files, `build_voices.py` resamples,
`make_lab.py` packs a folder into a `.LAB`. (A GrimMod mod folder does not work for voices: the game
asserts in `RES.C`.)

## How it works (short)

- The remaster draws the final 4:3 or 16:9 image as one full-screen quad with the external
  shader `x86/shaders/compiled/textured_gamma_quad_*.glsl`. GrimFandango_pimped replaces that shader.
- `Lua.dll` is a proxy for the game's Lua 3.1 runtime. It hooks `lua_updatetasks` once per
  frame, reads Manny's position (`GetActorPos` + `WorldToScreen`) and passes a vertical
  offset to the shader through the `gfw_offset` uniform.
- The same `Lua.dll` fixes movie loading from mods: GrimMod hands the game C `FILE*` pointers as
  file handles, while the game's movie player also seeks, tells and asks for file sizes, which
  GrimMod does not hook, and asserts in `RES.C`. The proxy patches those functions in memory
  (after checking their bytes) so mod files work there too.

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

- `16x9_mod`: filtri anti-dithering e FXAA per TV e monitor 16:9;
- `21x9_mod`: ritaglio 21:9 con scorrimento che segue Manny;
- fondali ridisegnati con l'AI (download a parte) e gli strumenti per farli;
- `make_voices.bat`: voci di Manny ricampionate a 48 kHz.

**Il repository non contiene file del gioco.** Le voci le generi tu dalla tua copia; i fondali AI sono un download separato.

Installazione: estrai lo zip del codice nella cartella del gioco e, nel gioco, scegli il formato
16:9 nel menu *Speciale*. Poi:

- **Launcher:** `launcher\Grim Fandango.cmd` apre una finestra. Scegli la versione (mod completa, solo
  GrimHD o gioco originale senza mod, utile per capire da dove nasce un problema) e premi **16:9** o **21:9**:
  il launcher prepara tutto e avvia il gioco, senza bisogno degli script qui sotto.
- **TV o monitor 16:9:** lancia `16x9_mod\install_16x9_mod.bat`.
- **Monitor ultrawide 21:9:** metti `Lua.dll` della release in `21x9_mod\` e lancia
  `21x9_mod\install_21x9_mod.bat`.
- **Voci:** lancia `make_voices.bat it` (per le voci italiane). Per tornare alle voci originali
  cancella `VOXPATCH001.LAB`.
- **Fondali AI:** installa GrimMod e GrimHD, poi estrai nella cartella del gioco lo zip dei fondali
  (link nella sezione *AI backgrounds*). Se aggiorni da una versione precedente, cancella prima `Mods\gfai`.
- **Filmati in scena** (ascensori, folle...): dopo aver estratto lo zip lancia
  `GrimFandango_pimped_movies\install_movies.bat`, che installa anche il `Lua.dll` necessario per caricarli.
- **Disinstallare:** `uninstall_all.bat`.
