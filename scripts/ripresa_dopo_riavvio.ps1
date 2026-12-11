# Ripresa automatica della serie dopo un riavvio del PC (es. riavvio forzato di Windows Update).
# Pensato per essere lanciato all'accesso dell'utente (attivita' pianificata, senza permessi elevati).
# 1) avvia Docker Desktop e aspetta il demone; 2) se la serie non e' finita e non e' gia' in esecuzione, la rilancia come processo indipendente
#    (le celle gia' complete vengono saltate da cella_fatta.py); 3) rilancia anche la ripetizione di fine serie.
$ErrorActionPreference = 'Continue'
$base = 'C:\Users\aless\Desktop\soup-plugin-based\soup-eval'
$logRipresa = Join-Path $base 'results\ripresa_dopo_riavvio.log'
function Log($m) { "{0:yyyy-MM-dd HH:mm:ss}  {1}" -f (Get-Date), $m | Add-Content -Path $logRipresa }
Log "accesso utente: controllo ripresa"

$serieFinita = (Test-Path "$base\results\serie_indipendente.log") -and ((Get-Content "$base\results\serie_indipendente.log" -ErrorAction SilentlyContinue) -match 'OCEAN_SCALA_DONE')
$ripFinita = (Test-Path "$base\results\ripetizioni_finali.log") -and ((Get-Content "$base\results\ripetizioni_finali.log" -ErrorAction SilentlyContinue) -match 'RIPETIZIONE-FINITA|pilota fallito')
if ($serieFinita -and $ripFinita) { Log "serie e ripetizione gia' finite: niente da fare"; exit 0 }

$attiva = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'run_ocean_scala|run_ripetizioni_finali|bench\.py' -and $_.Name -match 'bash|python' -and $_.CommandLine -notmatch 'Get-CimInstance' }
if ($attiva) { Log "serie gia' in esecuzione: niente da fare"; exit 0 }

# Docker Desktop
if (-not (Get-Process -Name 'Docker Desktop' -ErrorAction SilentlyContinue)) { Start-Process 'C:\Program Files\Docker\Docker\Docker Desktop.exe' }
$pronto = $false
for ($i = 0; $i -lt 120; $i++) { docker info --format '{{.ServerVersion}}' 2>$null | Out-Null; if ($LASTEXITCODE -eq 0) { $pronto = $true; break }; Start-Sleep 5 }
if (-not $pronto) { Log "Docker non e' partito entro 10 minuti: ripresa annullata"; exit 1 }
Log "Docker pronto"
Start-Sleep 20   # assestamento della VM dopo l'avvio

# celle interrotte dal riavvio: messe da parte, cosi' non si mescolano con le run nuove
& "$base\.venv-bench\Scripts\python.exe" "$base\scripts\pulisci_parziali.py" 2>&1 | ForEach-Object { Log "pulizia: $_" }

if (-not $serieFinita) {
  $c1 = '"C:\Program Files\Git\bin\bash.exe" -c "cd /c/Users/aless/Desktop/soup-plugin-based/soup-eval && bash scripts/matrix/run_ocean_scala.sh >> /c/Users/aless/Desktop/soup-plugin-based/soup-eval/results/serie_indipendente.log 2>&1"'
  $r1 = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $c1; CurrentDirectory = $base }
  Log "serie rilanciata: PID $($r1.ProcessId)"
}
if (-not $ripFinita) {
  $c2 = '"C:\Program Files\Git\bin\bash.exe" -c "cd /c/Users/aless/Desktop/soup-plugin-based/soup-eval && bash scripts/matrix/run_ripetizioni_finali.sh >> /c/Users/aless/Desktop/soup-plugin-based/soup-eval/results/ripetizioni_finali.log 2>&1"'
  $r2 = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $c2; CurrentDirectory = $base }
  Log "ripetizione finale rilanciata: PID $($r2.ProcessId)"
}
