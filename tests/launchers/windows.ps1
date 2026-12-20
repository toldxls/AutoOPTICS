# Tests for the Windows launcher (Windows\AutoOPTICS Stage.bat).
# Windows only. Run by CI on a Windows machine:  pwsh tests/launchers/windows.ps1
#
# The launcher is run exactly as it ships, started the way a double-click
# starts it, from folders with the kinds of names real downloads end up in.
#
# For most of the tests a stand-in "msedge.exe" and "chrome.exe" are put first
# on the search path. The launcher starts the browser by name, so it finds the
# stand-in, which only writes down the command line it was given. That shows
# the exact address the browser would have been asked to open, without opening
# anything. The last test uses no stand-in: the real browser is started and
# its command line is read back from the list of running programs.
#
# If AUTOOPTICS_TEST_ZIP names the Windows zip that tools/package.sh built (CI
# passes it on from tests/package.sh), that zip is extracted the way "Extract
# All" does and the launcher inside it is tested too, stand-in and real
# browser both. Without it the real-browser test runs from the repository.
#
# This file is plain ASCII on purpose, so that it reads the same in every
# version of PowerShell; the one folder name with accents in it is built from
# character codes.

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$bat = Join-Path $repo 'Windows\AutoOPTICS Stage.bat'
$script:fail = 0

function Ok($name) { Write-Host "  ok    $name" }
function Bad($name, $got) {
  Write-Host "  FAIL  $name"
  if ($null -ne $got) { Write-Host "          got: $got" }
  $script:fail = 1
}
function Is($name, $got, $want) {
  if ("$got" -ceq "$want") { Ok $name } else { Bad $name "$got  (expected $want)" }
}

if (-not (Test-Path -LiteralPath $bat)) { Write-Host "  FAIL  cannot find $bat"; exit 1 }

$base = if ($env:RUNNER_TEMP) { $env:RUNNER_TEMP } else { [IO.Path]::GetTempPath() }
$T = Join-Path $base ('autooptics-launcher-' + [guid]::NewGuid().ToString('N'))
$stubs = Join-Path $T 'stubs'
$capture = Join-Path $T 'opened.txt'
[IO.Directory]::CreateDirectory($stubs) | Out-Null

# ---- the stand-in browser: writes its own command line to a file and exits
$source = @'
using System;
using System.IO;
using System.Text;
static class StandIn {
  static int Main() {
    string file = Environment.GetEnvironmentVariable("AUTOOPTICS_TEST_CAPTURE");
    if (!string.IsNullOrEmpty(file)) File.AppendAllText(file, Environment.CommandLine + "\n", new UTF8Encoding(false));
    return 0;
  }
}
'@
$cs = Join-Path $stubs 'standin.cs'
[IO.File]::WriteAllText($cs, $source)
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path -LiteralPath $csc)) { Write-Host "  FAIL  the C# compiler that comes with Windows is not at $csc"; exit 1 }
& $csc /nologo /target:winexe "/out:$(Join-Path $stubs 'msedge.exe')" $cs | Out-Host
if (-not (Test-Path -LiteralPath (Join-Path $stubs 'msedge.exe'))) { Write-Host '  FAIL  the stand-in browser did not compile'; exit 1 }
Copy-Item -LiteralPath (Join-Path $stubs 'msedge.exe') -Destination (Join-Path $stubs 'chrome.exe')

$realPath = $env:PATH
$env:AUTOOPTICS_TEST_CAPTURE = $capture

# ---- start a launcher the way Windows starts a double-clicked batch file:
# by its own path, from its own folder. Nothing is typed at it, so "pause"
# returns at once, and what it prints is kept.
function Start-Launcher($path) {
  if (Test-Path -LiteralPath $capture) { Remove-Item -LiteralPath $capture }
  $psi = New-Object System.Diagnostics.ProcessStartInfo
  $psi.FileName = $path
  $psi.WorkingDirectory = Split-Path -Parent $path
  $psi.UseShellExecute = $false
  $psi.CreateNoWindow = $true
  $psi.RedirectStandardInput = $true
  $psi.RedirectStandardOutput = $true
  $psi.RedirectStandardError = $true
  $p = [System.Diagnostics.Process]::Start($psi)
  $p.StandardInput.Close()
  $out = $p.StandardOutput.ReadToEndAsync()
  $err = $p.StandardError.ReadToEndAsync()
  if (-not $p.WaitForExit(30000)) {
    try { $p.Kill() } catch { }
    return @{ code = 'still running after 30 s'; text = '' }
  }
  $p.WaitForExit()
  $text = ''
  if ($out.Wait(5000)) { $text += $out.Result }
  if ($err.Wait(5000)) { $text += $err.Result }
  return @{ code = $p.ExitCode; text = $text }
}

# What the stand-in was asked to open, or $null if it was never started.
function Get-Opened($waitMs) {
  $deadline = [DateTime]::UtcNow.AddMilliseconds($waitMs)
  while ([DateTime]::UtcNow -lt $deadline) {
    if (Test-Path -LiteralPath $capture) {
      try { $line = [IO.File]::ReadAllText($capture).Trim() } catch { $line = '' }
      if ($line) { return $line }
    }
    Start-Sleep -Milliseconds 200
  }
  return $null
}

# The address in a browser's command line, and whether a browser following it
# would arrive at a file with this text in it.
function Get-Address($commandLine) {
  if ($commandLine -match '--app="?(file:[^"\r\n]*)"?') { return $Matches[1] }
  return $null
}
# What is wrong with the address in a command line; nothing if it is right.
function Get-AddressProblem($commandLine, $marker) {
  $url = Get-Address $commandLine
  if (-not $url) { return "no file address in: $commandLine" }
  if ($url -notmatch '^file:///[A-Za-z]:/') { return "the address does not start file:///X:/  $url" }
  $rest = $url.Substring(8)
  if (($rest -match '[ #?\\]') -or ($rest -match '%(?![0-9A-Fa-f]{2})')) { return "a bare space, #, ?, backslash or stray % in  $url" }
  $path = [Uri]::UnescapeDataString($rest).Replace('/', '\')
  if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return "$url  leads to no file ($path)" }
  $found = [IO.File]::ReadAllText($path).Trim()
  if ($found -cne $marker) { return "$url  leads to another page: $found" }
  return ''
}
function Test-Address($label, $commandLine, $marker) {
  $problem = Get-AddressProblem $commandLine $marker
  if ($problem) { Bad "${label}: the browser is sent to the very page" $problem }
  else { Ok "${label}: the browser is sent to the very page" }
}

# A folder laid out like the download: the launcher with app\ beside it.
function New-Download($folder, $marker) {
  $dir = Join-Path $T $folder
  [IO.Directory]::CreateDirectory((Join-Path $dir 'app')) | Out-Null
  Copy-Item -LiteralPath $bat -Destination (Join-Path $dir 'AutoOPTICS Stage.bat')
  [IO.File]::WriteAllText((Join-Path $dir 'app\index.html'), $marker)
  return (Join-Path $dir 'AutoOPTICS Stage.bat')
}
# A folder laid out like the repository: Windows\<launcher>, with app\ one folder up.
function New-Checkout($folder, $marker) {
  $dir = Join-Path $T $folder
  [IO.Directory]::CreateDirectory((Join-Path $dir 'app')) | Out-Null
  [IO.Directory]::CreateDirectory((Join-Path $dir 'Windows')) | Out-Null
  Copy-Item -LiteralPath $bat -Destination (Join-Path $dir 'Windows\AutoOPTICS Stage.bat')
  [IO.File]::WriteAllText((Join-Path $dir 'app\index.html'), $marker)
  return (Join-Path $dir 'Windows\AutoOPTICS Stage.bat')
}

try {
  $env:PATH = "$stubs;$realPath"

  Write-Host 'a download, in folders with awkward names'
  $accents = "$([char]0xC9)tage pr$([char]0xE9)par$([char]0xE9) $([char]0x77F3)"
  $folders = @(
    @('a plain folder',                    'AutoOPTICS Stage'),
    @('a second copy, "(1)"',              'Downloads\AutoOPTICS Stage (1)'),
    @('# and % in the name',               'Stage #2 100% done'),
    @('exclamation marks',                 'Wow! It works!'),
    @('& and an apostrophe',               "R&D, Smith's lab"),
    @('^ ; = and +',                       'a^b; c=d + e'),
    @('accents and a Chinese character',   $accents)
  )
  $n = 0
  foreach ($f in $folders) {
    $n++
    $marker = "download page $n"
    $launcher = New-Download $f[1] $marker
    $r = Start-Launcher $launcher
    $opened = Get-Opened 10000
    if ($r.code -ne 0) { Bad "$($f[0]): the launcher finishes without an error" "exit code $($r.code); it said: $($r.text.Trim())" }
    if (-not $opened) { Bad "$($f[0]): a browser is started" "nothing was started; the launcher said: $($r.text.Trim())"; continue }
    Test-Address $f[0] $opened $marker
  }
  if ($opened -match '(msedge|chrome)') { Write-Host "  note  the browser this machine's launcher chooses: $($Matches[1])" }

  Write-Host 'a copy of the repository'
  $r = Start-Launcher (New-Checkout 'checkout' 'checkout page')
  Is 'from the Windows folder: exit code' $r.code 0
  Test-Address 'from the Windows folder, app\ one folder up' (Get-Opened 10000) 'checkout page'
  $r = Start-Launcher (New-Checkout 'check out (2) 100% #1!' 'awkward checkout page')
  Test-Address 'the same in a folder with ( ) % # !' (Get-Opened 10000) 'awkward checkout page'

  # app\ beside the launcher comes before app\ one folder up.
  $both = Join-Path $T 'both'
  [IO.Directory]::CreateDirectory((Join-Path $both 'app')) | Out-Null
  [IO.File]::WriteAllText((Join-Path $both 'app\index.html'), 'one folder up')
  $r = Start-Launcher (New-Download 'both\Windows' 'beside the launcher')
  Test-Address 'with app\ in both places it opens the one beside it' (Get-Opened 10000) 'beside the launcher'

  Write-Host 'when the screen is missing'
  $alone = Join-Path $T 'alone'
  [IO.Directory]::CreateDirectory($alone) | Out-Null
  Copy-Item -LiteralPath $bat -Destination (Join-Path $alone 'AutoOPTICS Stage.bat')
  $r = Start-Launcher (Join-Path $alone 'AutoOPTICS Stage.bat')
  Is 'the launcher alone in a folder exits with an error' $r.code 1
  if ($r.text -match 'Cannot find the screen' -and $r.text -match 'Extract All') { Ok 'and explains that the zip has to be extracted' }
  else { Bad 'and explains that the zip has to be extracted' $r.text.Trim() }
  Is 'and starts no browser' (Get-Opened 2000) ''

  $realPage = [IO.File]::ReadAllText((Join-Path $repo 'app\index.html')).Trim()
  $unzipped = $null
  if ($env:AUTOOPTICS_TEST_ZIP) {
    Write-Host 'the download itself'
    $zip = Get-Item -Path $env:AUTOOPTICS_TEST_ZIP -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $zip) { Bad 'the Windows zip is there to test' "nothing at $($env:AUTOOPTICS_TEST_ZIP)" }
    else {
      $downloads = Join-Path $T 'Downloads\AutoOPTICS-Stage-Windows'
      Expand-Archive -LiteralPath $zip.FullName -DestinationPath $downloads
      $unzipped = Join-Path $downloads 'AutoOPTICS Stage\AutoOPTICS Stage.bat'
      if (-not (Test-Path -LiteralPath $unzipped)) { Bad 'extracted, the launcher is in the "AutoOPTICS Stage" folder' (Get-ChildItem -Recurse -Name $downloads | Out-String); $unzipped = $null }
      else {
        Ok "extracted, the launcher is in the `"AutoOPTICS Stage`" folder ($($zip.Name))"
        if (Test-Path -LiteralPath (Join-Path $downloads 'AutoOPTICS Stage\READ ME FIRST.txt')) { Ok 'with the read-me beside it' } else { Bad 'with the read-me beside it' $null }
        $r = Start-Launcher $unzipped
        Is 'the extracted launcher: exit code' $r.code 0
        Test-Address 'the extracted launcher, and the real screen packed beside it' (Get-Opened 10000) $realPage
      }
    }
  }

  Write-Host 'a launcher broken on purpose is caught'
  $text = [IO.File]::ReadAllText($bat)
  $breaks = @(
    @('without the line that encodes #',      'set "URL=!URL:#=%%23!"',  'Broken #1'),
    @('without the line that encodes spaces', 'set "URL=!URL: =%%20!"',  'Broken space'),
    @('without the line that encodes %',      'set "URL=!URL:%%=%%25!"', 'Broken 100%41')
  )
  foreach ($b in $breaks) {
    if ($text.IndexOf($b[1]) -lt 0) { Bad "$($b[0]): that line is in the launcher" "not found: $($b[1])"; continue }
    $launcher = New-Download $b[2] 'broken page'
    [IO.File]::WriteAllText($launcher, $text.Replace($b[1], 'rem'))
    $r = Start-Launcher $launcher
    $problem = Get-AddressProblem (Get-Opened 10000) 'broken page'
    if ($problem) { Ok "$($b[0]), this test objects" } else { Bad "$($b[0]), this test objects" 'it saw nothing wrong' }
  }

  $real = if ($unzipped) { $unzipped } else { $bat }
  Write-Host "the real browser, $(if ($unzipped) { 'from the extracted download' } else { 'from the repository as checked out' })"
  $env:PATH = $realPath
  $names = "Name='msedge.exe' OR Name='chrome.exe'"
  $before = @(Get-CimInstance Win32_Process -Filter $names | ForEach-Object { $_.ProcessId })
  # No redirection here: this goes through the shell, like a double-click in Explorer.
  $p = Start-Process -FilePath $real -WorkingDirectory (Split-Path -Parent $real) -PassThru
  $null = $p.Handle
  if ($p.WaitForExit(30000)) { Is 'double-clicked: exit code' $p.ExitCode 0 }
  else { Bad 'double-clicked: the launcher finishes' 'still running after 30 s'; try { $p.Kill() } catch { } }
  $found = $null
  $deadline = [DateTime]::UtcNow.AddSeconds(45)
  while (-not $found -and [DateTime]::UtcNow -lt $deadline) {
    Start-Sleep -Milliseconds 500
    $found = Get-CimInstance Win32_Process -Filter $names |
      Where-Object { $before -notcontains $_.ProcessId -and $_.CommandLine -like '*--app=*file:*' } | Select-Object -First 1
  }
  if ($found) {
    Ok "a real browser is running: $($found.Name)"
    Test-Address 'the real browser' $found.CommandLine $realPage
    # The window is first named after the address, then after the page once
    # the page has loaded: its own title is proof that it did.
    $want = if ($realPage -match '<title>([^<]+)</title>') { $Matches[1] } else { 'AutoOPTICS' }
    $titles = @()
    $deadline = [DateTime]::UtcNow.AddSeconds(30)
    while ($titles -notcontains $want -and [DateTime]::UtcNow -lt $deadline) {
      Start-Sleep -Milliseconds 500
      $titles = @(Get-Process -Name ($found.Name -replace '\.exe$', '') -ErrorAction SilentlyContinue |
        Where-Object { $_.MainWindowTitle } | ForEach-Object { $_.MainWindowTitle })
    }
    if ($titles -contains $want) { Ok "the page loads: the window takes its title, `"$want`"" }
    else { Bad "the page loads: the window takes its title, `"$want`"" "window titles seen: $($titles -join ' | ')" }
  } else {
    Bad 'a real browser is running with the page' 'no msedge.exe or chrome.exe with --app=file: appeared within 45 s'
  }
  Get-CimInstance Win32_Process -Filter $names | Where-Object { $before -notcontains $_.ProcessId } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}
finally {
  $env:PATH = $realPath
  Remove-Item Env:AUTOOPTICS_TEST_CAPTURE -ErrorAction SilentlyContinue
  try { Remove-Item -LiteralPath $T -Recurse -Force -ErrorAction SilentlyContinue } catch { }
}

Write-Host ''
if ($script:fail -eq 0) { Write-Host 'Windows launcher tests passed' } else { Write-Host 'WINDOWS LAUNCHER TESTS FAILED' }
exit $script:fail
