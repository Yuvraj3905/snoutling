# Runs the real program on a Windows desktop: renders, live window, clicks, replacement, tray settings, quit.
param([string]$Dir)
$ErrorActionPreference = 'Stop'
Add-Type -ReferencedAssemblies System.Drawing @'
using System; using System.Runtime.InteropServices; using System.Drawing;
public static class U {
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string c, string t);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindowEx(IntPtr p, IntPtr a, string c, string t);
  [DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr h, int x, int y, int w, int hh, bool r);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, int x, int y, int d, IntPtr e);
  [DllImport("user32.dll")] public static extern IntPtr WindowFromPoint(POINT p);
  [DllImport("dwmapi.dll")] public static extern int DwmFlush();
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  public struct RECT { public int L, T, R, B; } public struct POINT { public int X, Y; }
}
'@
[void][U]::SetProcessDPIAware()
$exe = Join-Path $Dir 'snoutling.exe'; $out = Join-Path $Dir 'out'; New-Item -Force -ItemType Directory $out | Out-Null
function Check($ok, $what) { if ($ok) { "PASS  $what" } else { "FAIL  $what"; $script:failed = $true } }
function Pet { [U]::FindWindow('SnoutlingPet', [NullString]::Value) }
function Box { $r = New-Object U+RECT; [void][U]::GetWindowRect((Pet), [ref]$r); $r }
function Named($n) { [U]::FindWindow('SnoutlingPet', $n) }
function Aim {  # a point on the body, wherever it is now: lying, sitting or standing
  foreach ($try in 1..20) {
    $r = Box; $w = $r.R - $r.L; $h = $r.B - $r.T; $q = New-Object U+POINT; $q.X = $r.L + [int]($w * .5)
    foreach ($f in .6, .7, .78, .85) { $q.Y = $r.T + [int]($h * $f); [void][U]::SetCursorPos($q.X, $q.Y); Start-Sleep -Milliseconds 120; if ([U]::WindowFromPoint($q) -eq (Pet)) { return $q } }
  }; $q
}
function Snap($name) {
  $s = [System.Windows.Forms.SystemInformation]::VirtualScreen; $i = New-Object Drawing.Bitmap $s.Width, $s.Height
  $g = [Drawing.Graphics]::FromImage($i); $g.CopyFromScreen($s.Left, $s.Top, 0, 0, $i.Size); $i.Save("$out\$name.png"); $g.Dispose(); $i.Dispose()
}
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
function Start-Pet($a, $log) { $s = Start-Process $exe -ArgumentList $a -PassThru -RedirectStandardError "$out\$log.txt"; $null = $s.Handle; $s }  # touching Handle keeps the exit code readable
function Click($x, $y) { [void][U]::SetCursorPos($x, $y); Start-Sleep -Milliseconds 300; [U]::mouse_event(2,0,0,0,0); Start-Sleep -Milliseconds 40; [U]::mouse_event(4,0,0,0,0) }

$p = Start-Process $exe -ArgumentList '--selftest' -PassThru -Wait -RedirectStandardOutput "$out\selftest.txt"; Check ($p.ExitCode -eq 0) "self-test (exit $($p.ExitCode))"; if ($p.ExitCode) { Get-Content "$out\selftest.txt"; exit 1 }
$pets = Get-ChildItem (Join-Path $Dir 'pets') -Filter *.pet | ForEach-Object BaseName; Check ($pets.Count -ge 8) "$($pets.Count) pets installed"
foreach ($pet in $pets) { $bad = foreach ($do in 'walk', 'sit', 'sleep', 'jump') { $p = Start-Process $exe -ArgumentList "--pet $pet --do $do --at 1 --shot `"$out\$pet-$do.ppm`"" -PassThru -Wait -RedirectStandardError "$out\shot.txt"; if ($p.ExitCode) { "$do exit $($p.ExitCode)" } }; Check (-not $bad) "render $pet $bad" }

$n = foreach ($i in 1..60) { $c = [Diagnostics.Stopwatch]::StartNew(); [void][U]::DwmFlush(); $c.Elapsed.TotalMilliseconds }; "INFO  this machine's own refresh without any pet: median $(($n | Sort-Object)[30]) ms"
$env:SNOUTLING_LOG = '1'
$a = Start-Pet '--pet maine-coon --do walk' 'walk'; Start-Sleep 3; $b1 = Box; Snap 'walk'; Start-Sleep 1; $b2 = Box
Check ((Pet) -ne 0 -and [U]::IsWindowVisible((Pet))) 'window shows'
Check ($b1.L -ne $b2.L) "walks ($($b1.L) -> $($b2.L))"
# small enough to draw quickly without a graphics card, so this shows the pacing itself
$s = Start-Pet '--pet rottweiler --size 80 --do walk' 'small'; Start-Sleep 5
$b = Start-Pet '--pet rottweiler --do sit' 'sit'; Start-Sleep 2
Check ($a.HasExited -and -not $b.HasExited) 'new copy replaces the old one'
$r = Box; $w = $r.R - $r.L; $h = $r.B - $r.T; $x = $r.L + [int]($w * .5); $y = $r.T + [int]($h * .6)
[void][U]::SetCursorPos($x, $y); Start-Sleep -Milliseconds 400; [U]::mouse_event(8,0,0,0,0); [U]::mouse_event(16,0,0,0,0); Start-Sleep -Milliseconds 700; Snap 'pet-menu'
[System.Windows.Forms.SendKeys]::SendWait('{DOWN}{DOWN}{ENTER}'); Start-Sleep -Milliseconds 500  # Stay here
[void][U]::SetCursorPos($r.L + 4, $r.T + 4); Start-Sleep -Milliseconds 400; $q = New-Object U+POINT; $q.X = $r.L + 4; $q.Y = $r.T + 4
Check ([U]::WindowFromPoint($q) -ne (Pet)) 'empty corner lets clicks through'
[void][U]::SetCursorPos($x, $y); Start-Sleep -Milliseconds 400; $q.X = $x; $q.Y = $y
Check ([U]::WindowFromPoint($q) -eq (Pet)) 'body catches clicks'
Click $x $y; Start-Sleep -Milliseconds 900; Snap 'tap'
Start-Sleep 3
foreach ($try in 1..3) {  # it may lie down or get up while being aimed at, so grab again after a miss
  $r = Box; $q = Aim; $x = $q.X; $y = $q.Y; [U]::mouse_event(2,0,0,0,0); Start-Sleep -Milliseconds 60
  foreach ($i in 1..15) { [void][U]::SetCursorPos($x, $y - 15 * $i); Start-Sleep -Milliseconds 25 }
  Start-Sleep -Milliseconds 300; $up = Box; Snap 'drag'; [U]::mouse_event(4,0,0,0,0); Start-Sleep 2; $down = Box
  if ($up.T -lt $r.T - 100) { break }
}
Check ($up.T -lt $r.T - 100) "drag lifts it ($($r.T) -> $($up.T))"; Check ([math]::Abs($down.T - $r.T) -le 2) "falls back to the floor ($($down.T))"
[void][U]::PostMessage((Pet), 0x8002, [IntPtr]1, [IntPtr]0x0202); Start-Sleep 1; Snap 'tray-menu'
[System.Windows.Forms.SendKeys]::SendWait('{DOWN}{ENTER}'); Start-Sleep 1
Check (-not [U]::IsWindowVisible((Pet)) -and -not $b.HasExited) 'tray menu switches the pet off'
Check ((Get-ItemProperty HKCU:\Software\Snoutling).Off -eq 1) 'off is remembered'
$c = Start-Pet '--login' 'login'; Start-Sleep 2; Check (-not $c.HasExited -and -not [U]::IsWindowVisible((Pet))) 'stays off at login'
$t0 = $c.TotalProcessorTime.TotalMilliseconds; Start-Sleep 3; $c.Refresh(); Check (($c.TotalProcessorTime.TotalMilliseconds - $t0) -lt 60) 'uses no CPU while off'
$e = Start-Pet '--do sleep' 'sleep'; Start-Sleep 2; Check ([U]::IsWindowVisible((Pet))) 'starting it by hand switches it on'
# reminders: the command line, the window, and the bubble
$file = "$env:APPDATA\Snoutling\reminders.txt"; Remove-Item $file -ErrorAction SilentlyContinue
$p = Start-Process $exe -ArgumentList "--remind Call Zo$([char]0xeb) in 30 min" -PassThru -Wait -RedirectStandardOutput "$out\remind.txt"; $rows = @([IO.File]::ReadAllLines($file)); Check ($p.ExitCode -eq 0 -and $rows.Count -eq 1 -and $rows[0].EndsWith(" 0 Call Zo$([char]0xeb)")) "remind: added from the command line ($rows)"
$p = Start-Process $exe -ArgumentList '--remind Call mom' -PassThru -Wait -RedirectStandardError "$out\remind-bad.txt"; Check ($p.ExitCode -eq 2) 'remind: without a time it is refused'
$many = 1..12 | ForEach-Object { $q = Start-Process $exe -ArgumentList "--remind thing $_ in $(60 + $_) min" -PassThru -RedirectStandardOutput "$out\many-$_.txt"; $null = $q.Handle; $q }; $many | ForEach-Object { [void]$_.WaitForExit(20000) }; Check (@([IO.File]::ReadAllLines($file)).Count -eq 13) "remind: 12 added at the same moment, none lost ($(@([IO.File]::ReadAllLines($file)).Count))"
$w = Start-Pet '--remind' 'window'; Start-Sleep 3; $h = [U]::FindWindow('SnoutlingPetReminders', [NullString]::Value); Check ($h -ne 0) 'remind: the window opens'
[void][U]::SetForegroundWindow($h); Start-Sleep -Milliseconds 300; [System.Windows.Forms.SendKeys]::SendWait('Tea in 20 min'); Start-Sleep -Milliseconds 700; Snap 'reminders'; [System.Windows.Forms.SendKeys]::SendWait('{ENTER}'); Start-Sleep 1
Check (@([IO.File]::ReadAllLines($file) -like '* 0 Tea').Count -eq 1) 'remind: typed and added'; [System.Windows.Forms.SendKeys]::SendWait('{ESC}'); Check ($w.WaitForExit(4000)) 'remind: Escape closes the window'
$t = [DateTimeOffset]::Now.ToUnixTimeSeconds(); [IO.File]::WriteAllText($file, "7 $($t - 5) $($t - 5) 0 Stretch your legs`n"); $b = 0
foreach ($i in 1..80) { $b = [U]::FindWindow('SnoutlingPetBubble', [NullString]::Value); if ($b -ne 0) { break }; Start-Sleep -Milliseconds 200 }
Start-Sleep 1; Snap 'reminder'; $r = New-Object U+RECT; [void][U]::GetWindowRect($b, [ref]$r); Check ($b -ne 0 -and $r.L -ge 0 -and $r.T -ge 0) "remind: the bubble shows ($($r.L),$($r.T))"
Click ($r.L + [int](($r.R - $r.L) / 4)) ($r.B - 14); Start-Sleep 1; Check ([U]::FindWindow('SnoutlingPetBubble', [NullString]::Value) -eq 0 -and (Get-Item $file).Length -eq 0) 'remind: Done closes it and clears the reminder'
# focus timer and sound, from the pet's menu
foreach ($keys in '{UP}{UP}{ENTER}', '{UP}{UP}{UP}{ENTER}') { Start-Sleep 3; $q = Aim; [U]::mouse_event(8,0,0,0,0); [U]::mouse_event(16,0,0,0,0); Start-Sleep -Milliseconds 700; [System.Windows.Forms.SendKeys]::SendWait($keys); Start-Sleep 1 }
$said = Get-Content "$out\sleep.txt"; Check ($said -contains 'does sound') 'menu: sound on'; Check ($said -contains 'does focus') 'menu: focus timer starts'; Start-Sleep 1; Check (@((Get-Content "$out\sleep.txt") -like 'state *')[-1] -eq 'state sleep') 'naps while you focus'
Start-Sleep 1; $q = Aim; [U]::mouse_event(8,0,0,0,0); [U]::mouse_event(16,0,0,0,0); Start-Sleep -Milliseconds 700; Snap 'menu-focus'; [System.Windows.Forms.SendKeys]::SendWait('{UP}{UP}{UP}{ENTER}'); Start-Sleep 1; Check ((Get-Content "$out\sleep.txt") -contains 'does focus over') 'menu: focus timer stops'
# two pets, a window to climb on, and the pet menu's Hide
$f = Start-Pet '--join --pet maine-coon --do sit' 'join'; Start-Sleep 3
Check (-not $e.HasExited -and (Named 'maine-coon') -ne 0 -and (Named 'rottweiler') -ne 0) 'two pets run together'; Snap 'two'
Check ((Get-ItemProperty HKCU:\Software\Snoutling).Pets -eq 'maine-coon;rottweiler;') 'both are remembered'
(New-Object -ComObject Shell.Application).MinimizeAll(); Start-Sleep 1  # other windows would cover it
$box = [U]::FindWindow([NullString]::Value, 'System Properties'); if ($box -ne 0) { [void][U]::PostMessage($box, 0x10, 0, 0); Start-Sleep -Milliseconds 500 }  # this machine sometimes shows a message
$form = New-Object Windows.Forms.Form; $form.Text = 'Ledge'; $form.StartPosition = 'Manual'; $form.SetBounds(150, 420, 700, 260); $form.TopMost = $true; $form.Show(); [Windows.Forms.Application]::DoEvents()
$g = Start-Pet '--join --pet dachshund --do sit --drop' 'perch'
foreach ($i in 1..25) { [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 100 }
$at = New-Object U+RECT; [void][U]::GetWindowRect((Named 'dachshund'), [ref]$at); $form.Location = New-Object Drawing.Point 210, 440
foreach ($i in 1..8) { [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 100 }; Snap 'perch'
$to = New-Object U+RECT; [void][U]::GetWindowRect((Named 'dachshund'), [ref]$to); Check ($to.T - $at.T -eq 20) "rides along when the window moves ($($at.L),$($at.T) -> $($to.L),$($to.T))"
$form.Close(); foreach ($i in 1..20) { [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 100 }
$g0 = $to; [void][U]::GetWindowRect((Named 'dachshund'), [ref]$to); Check ($to.T -gt $g0.T + 60) "falls when the window closes ($($g0.T) -> $($to.T))"
[void][U]::PostMessage((Named 'maine-coon'), 0x8001, 0, 0); [void][U]::PostMessage((Named 'dachshund'), 0x8001, 0, 0); [void]$f.WaitForExit(3000); [void]$g.WaitForExit(3000); Start-Sleep -Milliseconds 500
Check ($f.HasExited -and $g.HasExited -and -not $e.HasExited -and (Get-ItemProperty HKCU:\Software\Snoutling).Pets -eq 'rottweiler;') 'the others can leave on their own'
$e.Refresh(); "INFO  private memory $([int]($e.PrivateMemorySize64 / 1MB)) MB, working set $([int]($e.WorkingSet64 / 1MB)) MB"
[void][U]::PostMessage((Pet), 0x10, 0, 0); [void]$e.WaitForExit(3000); Check ($e.HasExited -and $e.ExitCode -eq 0) "closes cleanly (exited $($e.HasExited), code $($e.ExitCode))"
foreach ($l in 'small', 'walk', 'sit') { foreach ($c in 1, 2) {
  $n = @(Get-Content "$out\$l.txt" | Where-Object { $_ -match '^\S+ [\d.]+ [\d.]+ ' } | ForEach-Object { [double]($_.Split(' ')[$c]) } | Sort-Object)
  if ($n.Count) { "INFO  $l $(('', 'drawing', 'whole frame')[$c]): median $($n[[int]($n.Count/2)]) ms of $($n.Count) frames" }
} }
$did = Get-Content "$out\sit.txt" | Where-Object { $_ -like 'state *' } | ForEach-Object { $_.Substring(6) }; "INFO  the pet did: $did"
Check ($did -contains 'held') 'drag was felt as being picked up'; Check ($did.Count -ge 4) 'tap started something'
if ($script:failed) { exit 1 }
