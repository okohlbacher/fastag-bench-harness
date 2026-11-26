param([int]$Max = 100000)
# Stage the PXD079630 wiff/wiff.scan files on flash: keep files whose MD5 matches PRIDE (relayed from the
# mirror), download the rest from PRIDE HTTPS with curl.exe (one at a time), verify MD5 again. Rerun-safe.
$B = 'C:\Users\user\fastag-bench-sciex'; $W = "$B\wiff"
$rows = Get-Content "$B\urls.tsv" | ForEach-Object { $f = $_ -split "`t"; [pscustomobject]@{name=$f[0]; md5=$f[1]; url=$f[2]} }
$need = @()
foreach ($r in $rows) {
  $p = "$W\$($r.name)"
  if ((Test-Path $p) -and ((Get-FileHash $p -Algorithm MD5).Hash.ToLower() -eq $r.md5)) { continue }
  $need += $r
}
"$(Get-Date -Format s) present+verified: $($rows.Count - $need.Count), to download: $($need.Count)"
# one at a time (PRIDE reset 6 parallel connections from this host), resumable, at most $Max files this pass
$need = @($need | Select-Object -First $Max)
foreach ($r in $need) {
  & curl.exe -sS -f --retry 10 --retry-all-errors --retry-delay 20 -C - -o "$W\$($r.name)" $r.url
  if ($LASTEXITCODE -ne 0) { "curl exit $LASTEXITCODE for $($r.name)" }
}
$bad = 0
foreach ($r in $need) {
  $p = "$W\$($r.name)"
  if (-not (Test-Path $p) -or (Get-FileHash $p -Algorithm MD5).Hash.ToLower() -ne $r.md5) { "BAD $($r.name)"; $bad++ }
}
"$(Get-Date -Format s) FETCH_END bad=$bad"
