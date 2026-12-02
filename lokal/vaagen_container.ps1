# Hold Windows vågen (ingen dvale), indtil Docker-containeren med navnet $args[0] er startet og færdig. Bruges ved
# lange kørsler, der fortsætter i en container (fx raa.py for hele Aalborg). Windows regner ikke arbejde i Docker
# eller på grafikkortet som aktivitet. Venter højst 3 timer på, at containeren starter. Startes skjult:
#   Start-Process powershell -WindowStyle Hidden -ArgumentList '-File','lokal\vaagen_container.ps1','raa-stor'
$navn = $args[0]
Add-Type -Namespace Levendekort -Name Strom2 -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint flags);
'@
[Levendekort.Strom2]::SetThreadExecutionState([uint32]"0x80000001") | Out-Null
$frist = (Get-Date).AddHours(3)
while (-not (docker ps -q --filter "name=^$navn$") -and (Get-Date) -lt $frist) { Start-Sleep -Seconds 60 }
while (docker ps -q --filter "name=^$navn$") { Start-Sleep -Seconds 60 }
[Levendekort.Strom2]::SetThreadExecutionState([uint32]"0x80000000") | Out-Null
