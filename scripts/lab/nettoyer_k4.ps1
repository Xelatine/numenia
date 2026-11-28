# Nettoie les processus python orphelins des lots K4 (s22_rejeu / lance_rejeu).
# Ne touche a aucun autre python : le filtre porte sur la ligne de commande.
param([switch]$Kill)

$python = Get-CimInstance Win32_Process -Filter "Name='python.exe'"
$mine = $python | Where-Object { $_.CommandLine -match 's22_rejeu\.py|lance_rejeu\.py' }

Write-Output ("python total : {0} | K4 : {1}" -f @($python).Count, @($mine).Count)
$mine | Select-Object ProcessId, @{n='MB'; e={[int]($_.WorkingSetSize/1MB)}}, CommandLine |
    Format-Table -AutoSize -Wrap

if ($Kill) {
    foreach ($p in $mine) {
        Write-Output ("  stop {0} ({1} MB)" -f $p.ProcessId, [int]($p.WorkingSetSize/1MB))
        Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Seconds 3
    $rest = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'")
    $tot = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory
    Write-Output ("apres nettoyage : python {0} | memoire libre {1} Mo" -f $rest.Count, [int]($tot/1024))
}
