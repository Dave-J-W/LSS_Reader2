<#
LSS Reader2, the owner's own copy for testing (set up 2026-12-07 by main man).

Brings app\ to the newest commit on main of github.com/Dave-J-W/LSS_Reader2 whose CI run ("tests", on a push)
passed, so a red build is never installed. Leaves the copy as it is when GitHub can't be reached, or when the
program is running from this copy (it would change files under it). Reinstalls the requirements when they changed.
With -Launch it then starts the program.

It updates itself too (owner, 2026-12-09): the master copies of this script and of "LSS Reader2.vbs" are
packaging\testing_copy\ in the repository. After app\ is updated, a copy there that differs from the one beside
this file replaces it, and a replaced update.ps1 runs again at once (with -NoSelfUpdate), so a launch always
runs the newest green script.

  update.ps1            update only (the scheduled task "LSS Reader2 update")
  update.ps1 -Launch    update, then start the program (the desktop and Start-menu shortcuts)

Log: update.log beside this file. The installed commit: version.txt.
#>
param([switch]$Launch, [switch]$NoSelfUpdate)

$ErrorActionPreference = 'Continue'      # git writes progress to stderr; failures are checked by exit code
$base = Split-Path -Parent $MyInvocation.MyCommand.Path
$app = Join-Path $base 'app'
$py = Join-Path $base 'venv\Scripts\python.exe'
$pyw = Join-Path $base 'venv\Scripts\pythonw.exe'
$log = Join-Path $base 'update.log'
$repo = 'Dave-J-W/LSS_Reader2'

function Write-Log([string]$text) {
    $line = '{0:yyyy-MM-dd HH:mm:ss}  {1}' -f (Get-Date), $text
    Add-Content -Path $log -Value $line -Encoding utf8
    if ((Get-Item $log).Length -gt 200KB) {         # keep the last lines only
        $keep = Get-Content $log -Tail 500
        Set-Content -Path $log -Value $keep -Encoding utf8
    }
}

function Test-Running {
    $mine = Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -and $_.CommandLine -like "*$base*" -and $_.CommandLine -like '*LSS_Reader.py*' }
    return [bool]$mine
}

function Invoke-Git([string[]]$gitArgs) {
    $out = & git -C $app @gitArgs 2>&1
    if ($LASTEXITCODE -ne 0) { throw ('git {0}: {1}' -f ($gitArgs -join ' '), ($out -join ' ')) }
    return $out
}

function Update-Copy {
    if (Test-Running) {
        Write-Log 'the program is running from this copy: not updated now'
        return
    }
    try {
        $url = "https://api.github.com/repos/$repo/actions/workflows/tests.yml/runs?branch=main&event=push&status=success&per_page=1"
        $runs = Invoke-RestMethod -Uri $url -TimeoutSec 20 -Headers @{ 'User-Agent' = 'lss-reader2-updater' } -ErrorAction Stop
        $target = $runs.workflow_runs[0].head_sha
    } catch {
        Write-Log ('GitHub not reached ({0}): not updated' -f $_.Exception.Message)
        return
    }
    if (-not $target) { Write-Log 'no green run found: not updated'; return }
    $now = (Invoke-Git @('rev-parse', 'HEAD')).Trim()
    if ($now -eq $target) { return }
    try {
        Invoke-Git @('fetch', '-q', 'origin') | Out-Null
        Invoke-Git @('cat-file', '-e', "$target^{commit}") | Out-Null
    } catch {
        Write-Log ('fetch failed ({0}): not updated' -f $_.Exception.Message)
        return
    }
    $reqChanged = [bool](& git -C $app diff --name-only $now $target -- requirements.txt)
    Invoke-Git @('-c', 'advice.detachedHead=false', 'checkout', '-q', '-f', '--detach', $target) | Out-Null
    if ($reqChanged) {
        Write-Log 'requirements.txt changed: installing'
        & $py -m pip install -q -r (Join-Path $app 'requirements.txt') 2>&1 | ForEach-Object { Write-Log "pip: $_" }
    }
    $info = (Invoke-Git @('log', '-1', '--format=%h  %cd  %s', '--date=format:%Y-%m-%d %H:%M')) -join ''
    Set-Content -Path (Join-Path $base 'version.txt') -Value $info -Encoding utf8
    Write-Log ('updated {0} -> {1}' -f $now.Substring(0, 8), $info)
}

function Set-Shortcuts {
    # the desktop and Start-menu shortcuts, made again if missing (so this, run by the scheduled task, makes them)
    $sh = New-Object -ComObject WScript.Shell
    foreach ($dir in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {
        $lnk = Join-Path $dir 'LSS Reader2 (latest).lnk'
        if (Test-Path $lnk) { continue }
        $s = $sh.CreateShortcut($lnk)
        $s.TargetPath = Join-Path $env:WINDIR 'System32\wscript.exe'
        $s.Arguments = '"{0}"' -f (Join-Path $base 'LSS Reader2.vbs')
        $s.WorkingDirectory = $base
        $s.IconLocation = (Join-Path $base 'lss.ico') + ',0'
        $s.Description = 'LSS Reader2: updates to the newest green build of main, then starts'
        $s.Save()
        Write-Log "shortcut made: $lnk"
    }
}

function Update-Self {
    # replace this script and the launcher with app\'s copies when they differ; $true when update.ps1 changed
    $src = Join-Path $app 'packaging\testing_copy'
    $mine = $false
    foreach ($name in @('update.ps1', 'LSS Reader2.vbs')) {
        $new = Join-Path $src $name
        $old = Join-Path $base $name
        if (-not (Test-Path $new)) { continue }
        if ((Test-Path $old) -and ((Get-FileHash $new).Hash -eq (Get-FileHash $old).Hash)) { continue }
        Copy-Item -Path $new -Destination $old -Force
        Write-Log ('{0} replaced by the copy in app\ (the commit in version.txt)' -f $name)
        if ($name -eq 'update.ps1') { $mine = $true }
    }
    return $mine
}

try {
    Update-Copy
} catch {
    Write-Log ('update failed: {0}' -f $_.Exception.Message)
}
if (-not $NoSelfUpdate) {
    $again = $false
    try {
        $again = Update-Self
    } catch {
        Write-Log ('self-update failed: {0}' -f $_.Exception.Message)
    }
    if ($again) {
        # PowerShell read this whole file at the start, so the new one on disk runs as a fresh process
        $rerun = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $base 'update.ps1'), '-NoSelfUpdate')
        if ($Launch) { $rerun += '-Launch' }
        & powershell.exe @rerun
        exit $LASTEXITCODE
    }
}
try {
    Set-Shortcuts
} catch {
    Write-Log ('shortcuts failed: {0}' -f $_.Exception.Message)
}

if ($Launch) {
    Start-Process -FilePath $pyw -ArgumentList 'LSS_Reader.py' -WorkingDirectory $app
}
