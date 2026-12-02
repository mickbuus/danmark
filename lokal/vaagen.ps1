# Hold Windows vågen (ingen dvale), så længe processen med id $args[0] kører. Skærmen må gerne slukke.
# Windows regner ikke arbejde på grafikkortet som aktivitet: natten til 2/12 gik pc'en i dvale efter 47 min.
# tegning af Nørresundby og stod stille i 7 timer. Bruges af lokal/tegn_by.sh.
$vagt = $args[0]
Add-Type -Namespace Levendekort -Name Strom -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint flags);
'@
# ES_CONTINUOUS (0x80000000) | ES_SYSTEM_REQUIRED (0x1): gælder, til tråden slutter eller nulstiller
$forrige = [Levendekort.Strom]::SetThreadExecutionState([uint32]"0x80000001")
if ($forrige -eq 0) { Write-Output 'vaagen: Windows afviste at holde pc''en vaagen' } else { Write-Output 'vaagen: pc''en holdes vaagen under tegningen' }
while (Get-Process -Id $vagt -ErrorAction SilentlyContinue) { Start-Sleep -Seconds 30 }
[Levendekort.Strom]::SetThreadExecutionState([uint32]"0x80000000") | Out-Null
