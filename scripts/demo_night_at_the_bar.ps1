# Demo smoke — night at the bar (requires Django + Reverie running)
param(
  [string]$Base = "http://localhost:8000"
)
Write-Host "Starting detective session..."
$new = Invoke-RestMethod -Method Post -Uri "$Base/api/detective/new/" -ContentType "application/json" -Body '{"agent_count":25,"scenario_id":"night_at_the_bar"}'
Write-Host "sim_code:" $new.sim_code
Start-Sleep -Seconds 3
$state = Invoke-RestMethod -Uri "$Base/api/detective/state/?sim_code=$($new.sim_code)"
Write-Host "state:" ($state.state | ConvertTo-Json -Compress)
$body = '{"sim_code":"' + $new.sim_code + '","cmd_type":"greet","npc_name":"Arthur Burton"}'
$greet = Invoke-RestMethod -Method Post -Uri "$Base/api/detective/action/" -ContentType "application/json" -Body $body
Write-Host "greet ok:" $greet.ok
