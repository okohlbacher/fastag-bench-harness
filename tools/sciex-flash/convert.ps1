# PXD079630: convert the mirrored SCIEX wiff runs with ProteoWizard msconvert 3.0.26175 (installed, per-user).
# Per run: check wiff + wiff.scan MD5 against PRIDE (md5.tsv), convert, log. Rerun-safe (skips runs with DONE).
$ErrorActionPreference = 'Continue'
$B  = 'C:\Users\user\fastag-bench-sciex'
$mc = 'C:\Users\user\AppData\Local\Apps\ProteoWizard 3.0.26175.31fd1ca 64-bit\msconvert.exe'
$opts = @('--mzML', '--ignoreUnknownInstrumentError', '--filter', 'peakPicking vendor msLevel=1-')
$md5 = @{}; Get-Content "$B\md5.tsv" | ForEach-Object { $f = $_ -split "`t"; $md5[$f[0]] = $f[1] }
$log = "$B\convert.log"
"=== $(Get-Date -Format s) msconvert: $mc" | Out-File $log -Append
(& $mc --help 2>&1 | Select-String 'ProteoWizard' | Select-Object -First 2) | Out-File $log -Append
"options: $($opts -join ' ')" | Out-File $log -Append
foreach ($w in Get-ChildItem "$B\wiff" -Filter *.wiff) {
  $base = $w.BaseName; $od = "$B\mzml\$base"
  if (Test-Path "$od\DONE") { continue }
  $ok = $true
  foreach ($f in @($w.Name, "$($w.Name).scan")) {
    $p = "$B\wiff\$f"
    if (-not (Test-Path $p)) { "$base MISSING $f" | Out-File $log -Append; $ok = $false; continue }
    $h = (Get-FileHash $p -Algorithm MD5).Hash.ToLower()
    if ($h -ne $md5[$f]) { "$base MD5 MISMATCH $f $h vs $($md5[$f])" | Out-File $log -Append; $ok = $false }
  }
  if (-not $ok) { continue }
  Remove-Item $od -Recurse -Force -EA SilentlyContinue; New-Item -ItemType Directory -Force -Path $od | Out-Null
  $t0 = Get-Date
  $o = & $mc $w.FullName @opts -o $od 2>&1
  $rc = $LASTEXITCODE; $s = [int]((Get-Date) - $t0).TotalSeconds
  ($o | Select-Object -Last 8) | Out-File "$od\msconvert.log"
  $n = (Get-ChildItem $od -Filter *.mzML).Count
  "$base exit=$rc mzML=$n seconds=$s" | Out-File $log -Append
  if ($rc -eq 0 -and $n -ge 1) { "ok" | Out-File "$od\DONE" }
}
"=== END $(Get-Date -Format s)" | Out-File $log -Append
