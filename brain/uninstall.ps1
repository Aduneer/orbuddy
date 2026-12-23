# Takes Buddy off this PC ("Uninstall Buddy.cmd" runs it). It says what goes and asks first.
# Your notes (Documents\Buddy) stay. Nothing is deleted outside the places it lists.
param([switch]$Yes, [switch]$Speech)     # -Yes: don't ask. -Speech: the speech recognition too
$brain = $PSScriptRoot
$here = Split-Path $brain
if (-not (Test-Path -LiteralPath "$brain\buddy_brain.py") -or -not $env:USERPROFILE) { 'This is not a Buddy folder. Nothing was removed.'; exit 1 }
$own = Join-Path $env:USERPROFILE '.buddy'
$hub = Join-Path $env:USERPROFILE '.cache\huggingface\hub'
$failed = @()

function Get-Size($path) {
    $sum = (Get-ChildItem -LiteralPath $path -Recurse -Force -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
    if ($sum -ge 1e9) { '{0:n1} GB' -f ($sum / 1e9) } else { '{0:n0} MB' -f ($sum / 1e6) }
}

function Remove-It($path) {
    foreach ($try in 1..4) {             # a program that just ended can hold its files a moment longer
        if (-not (Test-Path -LiteralPath $path)) { return }
        if ($try -gt 1) { Start-Sleep 1 }
        try {
            # Unlike Remove-Item, this never follows a link out of the folder. \\?\ : paths longer than 260 characters.
            if (Test-Path -LiteralPath $path -PathType Container) { [IO.Directory]::Delete("\\?\$path", $true) }
            else { [IO.File]::Delete("\\?\$path") }
        } catch { }
    }
    if (Test-Path -LiteralPath $path) { $script:failed += $path }
}

# The desktop icon, if it starts this Buddy and not another one.
$icon = "$([Environment]::GetFolderPath('Desktop'))\Buddy.lnk"
if (Test-Path -LiteralPath $icon) {
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($icon)
    if (-not "$($s.TargetPath)|$($s.Arguments)|$($s.WorkingDirectory)".ToLower().Contains($brain.ToLower())) { $icon = $null }
} else { $icon = $null }

''
'This removes Buddy from this PC:'
if (Test-Path -LiteralPath $own) { "  - the models, voices and Python it downloaded: $own ($(Get-Size $own))" }
"  - its packages, chats, settings, logs and Discord token, in $brain"
if ($icon) { '  - its desktop icon' }
''
"It keeps your notes, diary and drawings ($env:USERPROFILE\Documents\Buddy), and models you got with other programs."
'Want to keep your chats? Copy brain\chats somewhere first.'
''
if (-not $Yes -and (Read-Host 'Remove it? Type yes') -ne 'yes') { 'Nothing was removed.'; exit 0 }

# What still runs from these folders, with everything it started.
Get-CimInstance Win32_Process | Where-Object {
    $_.ExecutablePath -and ($_.ExecutablePath.StartsWith("$brain\.venv\", 'OrdinalIgnoreCase') -or $_.ExecutablePath.StartsWith("$own\", 'OrdinalIgnoreCase'))
} | ForEach-Object { & "$env:SystemRoot\System32\taskkill.exe" /PID $_.ProcessId /T /F 2>&1 | Out-Null }
Start-Sleep 2

Remove-It $own
foreach ($n in '.venv', '__pycache__', 'chats', 'config.json', 'personalities.json', 'discord_token.txt', 'buddy.ico',
               'first.json', 'dream.json', 'live_memory.json', 'live_times.json') { Remove-It (Join-Path $brain $n) }
Get-ChildItem -LiteralPath $brain -File -Force | Where-Object { $_.Name -match '\.log(\.1)?$' } | ForEach-Object { Remove-It $_.FullName }
Remove-It (Join-Path $here 'voice\__pycache__')
if ($icon) { Remove-It $icon }

$heard = @('tiny.en', 'base.en', 'small' | ForEach-Object { "models--Systran--faster-whisper-$_" } | Where-Object { Test-Path -LiteralPath "$hub\$_" })
if ($heard) {
    ''
    'Its speech recognition is left. Other AI programs may use the same files; they would download them again.'
    if ($Speech -or (-not $Yes -and (Read-Host 'Remove that too? Type yes') -eq 'yes')) {
        foreach ($n in $heard) { Remove-It "$hub\$n"; Remove-It "$hub\.locks\$n" }
    } else { "Kept, in $hub" }
}
''
if ($failed) {
    'These could not be removed, probably because something still uses them:'
    $failed | ForEach-Object { "  $_" }
    'Restart the PC and run this again.'
    exit 1
}
"Done. Buddy is gone; delete this folder to finish: $here"
