# Validates resolved nonsecret configuration. Does not deploy or print secrets.
[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$ProjectRoot,[Parameter(Mandatory=$true)][string]$ProductionEnv)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$ProjectRoot=(Resolve-Path -LiteralPath $ProjectRoot).Path
$ProductionEnv=(Resolve-Path -LiteralPath $ProductionEnv).Path
if ([IO.Path]::GetFileName($ProductionEnv) -eq '.env' -or $ProductionEnv -eq (Join-Path $ProjectRoot '.env')) { throw 'Use a dedicated production environment file, never the development .env.' }
Set-Location -LiteralPath $ProjectRoot
$dc=@('compose','-p','noctyrax-production','--env-file',$ProductionEnv,'-f','compose.yaml','-f','compose.production.yaml','--profile','mail')
# Never print the resolved configuration because it contains credentials.
$config=(docker @dc config --format json | Out-String | ConvertFrom-Json)
try {
    $api=$config.services.api.environment
    $mail=$config.services.mail.environment
    $web=$config.services.web.environment
    $hostName=[string]$config.services.gateway.environment.NOCTYRAX_PUBLIC_HOST
    if ($hostName -notmatch '^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$' -or $hostName.EndsWith('.localhost') -or $hostName.EndsWith('.invalid') -or $hostName.EndsWith('.test')) { throw 'A valid public DNS hostname is required.' }
    $origin="https://$hostName"
    if ($config.name -ne 'noctyrax-production' -or $api.NOCTYRAX_AUTH_ORIGIN -cne $origin -or $web.NOCTYRAX_WEB_ORIGIN -cne $origin -or $mail.NOCTYRAX_AUTH_ORIGIN -cne $origin -or [string]$api.NOCTYRAX_AUTH_LOCAL_DEV -ne 'false' -or [string]$mail.NOCTYRAX_AUTH_LOCAL_DEV -ne 'false' -or $mail.NOCTYRAX_AUTH_MAIL_DIRECTORY) { throw 'HTTPS origin or production authentication configuration is invalid.' }
    foreach ($service in @('api','postgres','redis','web','mail')) { if ($config.services.$service.ports) { throw "Unexpected published port on $service." } }
    if ($config.volumes.'postgres-data'.name -ne 'noctyrax-production_postgres-data') { throw 'Production volume isolation failed.' }
    if (!$api.NOCTYRAX_AUTH_MAIL_KEY -or !$api.NOCTYRAX_AUTH_MFA_KEY -or $api.NOCTYRAX_AUTH_MAIL_KEY -eq $api.NOCTYRAX_AUTH_MFA_KEY -or $mail.NOCTYRAX_AUTH_MAIL_KEY -ne $api.NOCTYRAX_AUTH_MAIL_KEY) { throw 'Separate, consistent mail and MFA keys are required.' }
    $passwords=@($config.services.postgres.environment.POSTGRES_PASSWORD,$config.services.postgres.environment.NOCTYRAX_OWNER_PASSWORD,$config.services.postgres.environment.NOCTYRAX_RUNTIME_PASSWORD,$config.services.redis.environment.REDIS_PASSWORD)
    if (@($passwords | Where-Object { !$_.Length -or $_.Length -lt 24 }).Count -or @($passwords | Select-Object -Unique).Count -ne 4) { throw 'Four unique database/Redis secrets of at least 24 characters are required.' }
    if (!$mail.NOCTYRAX_AUTH_SMTP_HOST -or !$mail.NOCTYRAX_AUTH_SMTP_USER -or !$mail.NOCTYRAX_AUTH_SMTP_PASSWORD -or !$mail.NOCTYRAX_AUTH_SMTP_SENDER) { throw 'SMTP configuration is incomplete.' }
    $tls=@($config.services.gateway.volumes | Where-Object { $_.target -eq '/etc/noctyrax/tls' })
    if ($tls.Count -ne 1 -or !$tls[0].read_only) { throw 'Read-only TLS mount required.' }
    foreach ($file in @('fullchain.pem','privkey.pem')) { if (!(Test-Path -LiteralPath (Join-Path $tls[0].source $file) -PathType Leaf)) { throw "TLS file missing: $file" } }
    Write-Host 'PRODUCTION CONFIGURATION PREFLIGHT PASSED (no secrets displayed).'
    Write-Host 'No services started. Certificate trust, image pinning, live HTTPS, client attribution, CSP, restore, load and security acceptance remain required.'
} finally { Remove-Variable config,api,mail,web,passwords -ErrorAction SilentlyContinue }
