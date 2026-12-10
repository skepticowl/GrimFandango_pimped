# GrimFandango_pimped launcher: pick 16:9 or 21:9 and a version (full mod, GrimHD only, original game), then play.
# Put the "launcher" folder inside the GrimFandango_pimped folder (which sits in the game folder) and run
# "Grim Fandango.cmd". Without a window: GrimLauncher.ps1 -Apply 16:9|21:9 -Version full|grimhd|original
# Add -Play to start the game too and wait until it closes (for Steam or other front-ends:
# point the shortcut at powershell.exe with: -WindowStyle Hidden -File "...\GrimLauncher.ps1" -Play -Apply 16:9 -Version full)
param([ValidateSet("", "16:9", "21:9")][string]$Apply,
      [ValidateSet("", "full", "grimhd", "original")][string]$Version,
      [switch]$Play)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

function Show-Error([string]$msg) {
    if (($Apply -or $Version) -and -not $Play) { Write-Error $msg } else { [Windows.Forms.MessageBox]::Show($msg, "Grim Fandango", "OK", "Warning") | Out-Null }
}

# --- where things are -------------------------------------------------------------------------
$Game = $null
$d = $PSScriptRoot
for ($i = 0; $i -lt 4 -and $d; $i++) {
    if (Test-Path (Join-Path $d "GrimFandango.exe")) { $Game = $d; break }
    $d = Split-Path $d -Parent
}
if (-not $Game) { Show-Error "GrimFandango.exe not found. Put the launcher folder inside the GrimFandango_pimped folder, in the game folder."; exit 1 }

# the GrimFandango_pimped folder: the one with 16x9_mod (the launcher's parent, or any folder in the game folder)
$Pimp = @((Split-Path $PSScriptRoot -Parent), $PSScriptRoot) + @(Get-ChildItem $Game -Directory | ForEach-Object FullName) |
        Where-Object { Test-Path (Join-Path $_ "16x9_mod\textured_gamma_quad_p.glsl") } | Select-Object -First 1
if (-not $Pimp) { Show-Error "The GrimFandango_pimped folder (with 16x9_mod inside) was not found in the game folder."; exit 1 }

$Shd    = Join-Path $Game "x86\shaders\compiled"
$Ini    = Join-Path $Game "GFWide.ini"
$Lua    = Join-Path $Game "Lua.dll"
$LuaOrg = Join-Path $Game "Lua_orig.dll"                  # the game's own Lua.dll, once the proxy is installed
$Backup = Join-Path $Game "GrimFandango_pimped_backup"    # same folder the .bat installers use
$Off    = Join-Path $Backup "disabled"                    # files set aside by "GrimHD only" and "Original game"
$AiOn   = Join-Path $Game "Mods\gfai"
$AiOff  = Join-Path $Off "gfai"
$Parked = @("glu32.dll", "VOXPATCH001.LAB")               # GrimMod and the resampled voices
$Shaders = @("textured_gamma_quad_v.glsl", "textured_gamma_quad_p.glsl")

function Test-Has([string]$name) { (Test-Path (Join-Path $Game $name)) -or (Test-Path (Join-Path $Off $name)) }
$HasGrimMod = Test-Has "glu32.dll"
$HasAi      = (Test-Path (Join-Path $AiOn "info.json")) -or (Test-Path (Join-Path $AiOff "info.json"))
$ProxySrc   = Join-Path $Pimp "21x9_mod\Lua.dll"
$Has21      = (Test-Path $ProxySrc) -or (Test-Path $LuaOrg)

# --- switching ----------------------------------------------------------------------------------
function Assert-Closed {
    $exe = Join-Path $Game "GrimFandango.exe"
    $running = Get-Process GrimFandango -ErrorAction SilentlyContinue | Where-Object { -not $_.Path -or $_.Path -eq $exe }
    if ($running) { throw "The game is running: close it first." }
}

function Save-Shaders {
    # first time only, like the .bat installers: keep the shaders that were there before any mod
    if (-not (Test-Path (Join-Path $Backup $Shaders[0]))) {
        New-Item -ItemType Directory -Force $Backup | Out-Null
        foreach ($s in $Shaders) { Copy-Item (Join-Path $Shd $s) $Backup -Force }
    }
}

function Move-Merge([string]$from, [string]$to) {
    # moves everything from $from to $to; when a file is in both, keeps the newer one
    if (-not (Test-Path $to)) { New-Item -ItemType Directory -Force (Split-Path $to) | Out-Null; Move-Item $from $to; return }
    Get-ChildItem $from -Recurse -File | ForEach-Object {
        $dst = Join-Path $to $_.FullName.Substring($from.Length).TrimStart('\')
        if ((Test-Path $dst) -and (Get-Item $dst).LastWriteTime -ge $_.LastWriteTime) { Remove-Item $_.FullName -Force }
        else { New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null; Move-Item $_.FullName $dst -Force }
    }
    Remove-Item $from -Recurse -Force
}

function Set-AI([bool]$on) {
    if ($on -and (Test-Path $AiOff)) { Move-Merge $AiOff $AiOn }
    if (-not $on -and (Test-Path $AiOn)) { Move-Merge $AiOn $AiOff }
}

function Test-Original { -not (Test-Path (Join-Path $Game "glu32.dll")) -and (Test-Path (Join-Path $Off "glu32.dll")) }

function Set-Original([bool]$on) {
    New-Item -ItemType Directory -Force $Off | Out-Null
    foreach ($f in $Parked) {
        $live = Join-Path $Game $f; $park = Join-Path $Off $f
        if ($on -and (Test-Path $live)) { Move-Item $live $park -Force }
        if (-not $on -and (Test-Path $park)) { Move-Item $park $live -Force }
    }
    $proxyOff = Join-Path $Off "Lua.dll"
    if ($on) {
        # the proxy goes aside and the game's own Lua.dll takes its place (Lua_orig.dll stays where it is)
        if ((Test-Path $LuaOrg) -and -not (Test-Path $proxyOff)) { Move-Item $Lua $proxyOff; Copy-Item $LuaOrg $Lua }
        Save-Shaders
        foreach ($s in $Shaders) { Copy-Item (Join-Path $Backup $s) $Shd -Force }
    } elseif (Test-Path $proxyOff) {
        Move-Item $proxyOff $Lua -Force
    }
}

function Get-Mode {
    if ((Test-Path $LuaOrg) -and (Test-Path $Ini) -and (Select-String -LiteralPath $Ini -Pattern '^Enabled=1' -Quiet)) { "21:9" } else { "16:9" }
}

function Set-Mode([string]$mode) {
    Save-Shaders
    $src = Join-Path $Pimp $(if ($mode -eq "21:9") { "21x9_mod" } else { "16x9_mod" })
    if ($mode -eq "21:9") {
        if (-not (Test-Path $LuaOrg)) {
            if (-not (Test-Path $ProxySrc)) { throw "21:9 needs Lua.dll: download it from the release page and put it in 21x9_mod." }
            Rename-Item $Lua "Lua_orig.dll"
        }
        if (-not (Test-Path $Ini)) { Copy-Item (Join-Path $src "GFWide.ini") $Ini }
        (Get-Content $Ini) -replace '^Enabled=0', 'Enabled=1' | Set-Content $Ini
    } elseif (Test-Path $Ini) {
        (Get-Content $Ini) -replace '^Enabled=1', 'Enabled=0' | Set-Content $Ini
    }
    # once the proxy is installed (21:9 or the movies), keep it up to date with 21x9_mod\Lua.dll in both formats
    if ((Test-Path $LuaOrg) -and (Test-Path $ProxySrc)) { Copy-Item $ProxySrc $Lua -Force }
    foreach ($s in $Shaders) { Copy-Item (Join-Path $src $s) $Shd -Force }
}

function Get-Version {
    if ((Test-Original) -or -not $HasGrimMod) { "original" } elseif (Test-Path (Join-Path $AiOn "info.json")) { "full" } elseif ($HasGrimMod) { "grimhd" } else { "original" }
}

function Set-Version([string]$v, [string]$mode) {
    Assert-Closed
    if ($v -eq "original") { Set-Original $true; return }
    Set-Original $false
    Set-Mode $mode
    if ($HasAi) { Set-AI ($v -eq "full") }
}

$Exe = Join-Path $Game "GrimFandango.exe"
if ($Apply -or $Version -or $Play) {
    try {
        if (-not $Apply) { $Apply = Get-Mode }
        if (-not $Version) { $Version = Get-Version }
        Set-Version $Version $Apply
        if (-not $Play) { "Version: " + (Get-Version) + "   Format: " + (Get-Mode); return }
    } catch { Show-Error $_.Exception.Message; exit 1 }
    # waits for the game, so Steam sees it as running until it closes
    (Start-Process -FilePath $Exe -WorkingDirectory $Game -PassThru).WaitForExit()
    return
}

# --- window --------------------------------------------------------------------------------------
$form = New-Object Windows.Forms.Form
$form.Text = "Grim Fandango"
$form.StartPosition = "CenterScreen"
$form.FormBorderStyle = "FixedDialog"
$form.MaximizeBox = $false
$form.ClientSize = New-Object Drawing.Size(504, 290)
$form.BackColor = [Drawing.Color]::FromArgb(24, 22, 20)
$form.ForeColor = [Drawing.Color]::FromArgb(235, 220, 190)
$form.Font = New-Object Drawing.Font("Segoe UI", 10)
try { $form.Icon = [Drawing.Icon]::ExtractAssociatedIcon($Exe) } catch {}

$title = New-Object Windows.Forms.Label
$title.Text = "Choose your screen and play"
$title.Font = New-Object Drawing.Font("Segoe UI Semibold", 14)
$title.AutoSize = $true
$title.Location = New-Object Drawing.Point(20, 16)
$form.Controls.Add($title)

$status = New-Object Windows.Forms.Label
$status.AutoSize = $true
$status.Location = New-Object Drawing.Point(22, 50)
$status.ForeColor = [Drawing.Color]::FromArgb(170, 160, 140)
$form.Controls.Add($status)
function Update-Status {
    $status.Text = if ((Get-Version) -eq "original") { "Current: original game, no mods" } else { "Current format: " + (Get-Mode) }
}
Update-Status

# each button has the shape of its format: same height, width = height x ratio
function New-Btn([string]$mode, [int]$x, [int]$w) {
    $b = New-Object Windows.Forms.Button
    $b.Text = $mode
    $b.Size = New-Object Drawing.Size($w, 108)
    $b.Location = New-Object Drawing.Point($x, 80)
    $b.FlatStyle = "Flat"
    $b.Font = New-Object Drawing.Font("Segoe UI Semibold", 16)
    $b.Tag = $mode
    $b.Add_Click({
        try {
            $v = if ($rbOrig.Checked) { "original" } elseif ($rbHd.Checked) { "grimhd" } else { "full" }
            Set-Version $v $this.Tag
            Start-Process -FilePath $Exe -WorkingDirectory $Game
            $form.Close()
        } catch {
            Show-Error $_.Exception.Message
            Update-Status
        }
    })
    $form.Controls.Add($b)
    $b
}
$b16 = New-Btn "16:9" 20 192     # 192 x 108 = 16:9
$b21 = New-Btn "21:9" 232 252    # 252 x 108 = 21:9

function New-Radio([string]$text, [int]$y, [bool]$enabled) {
    $r = New-Object Windows.Forms.RadioButton
    $r.Text = $text
    $r.AutoSize = $true
    $r.Location = New-Object Drawing.Point(22, $y)
    $r.Enabled = $enabled
    $form.Controls.Add($r)
    $r
}
$rbFull = New-Radio "Full mod (GrimHD + AI backgrounds)" 205 ($HasGrimMod -and $HasAi)
$rbHd   = New-Radio "GrimHD only (no AI backgrounds)" 230 $HasGrimMod
$rbOrig = New-Radio "Original game (no mods)" 255 $true

function Set-BtnLook($b) {
    $b.FlatAppearance.BorderColor = if ($b.Enabled) { [Drawing.Color]::FromArgb(200, 150, 60) } else { [Drawing.Color]::FromArgb(60, 55, 48) }
    $b.BackColor = if ($b.Enabled) { [Drawing.Color]::FromArgb(45, 40, 34) } else { [Drawing.Color]::FromArgb(30, 28, 25) }
}
function Update-Buttons {
    $b21.Enabled = $Has21 -and -not $rbOrig.Checked
    Set-BtnLook $b16; Set-BtnLook $b21
    $form.AcceptButton = if ($b21.Enabled -and (Get-Mode) -eq "21:9") { $b21 } else { $b16 }
    $form.ActiveControl = $form.AcceptButton
}
switch (Get-Version) {
    "original" { $rbOrig.Checked = $true }
    "grimhd"   { $rbHd.Checked = $true }
    default    { if ($rbFull.Enabled) { $rbFull.Checked = $true } else { $rbOrig.Checked = $true } }
}
foreach ($r in $rbFull, $rbHd, $rbOrig) { $r.Add_CheckedChanged({ Update-Buttons }) }
Update-Buttons

[void]$form.ShowDialog()
