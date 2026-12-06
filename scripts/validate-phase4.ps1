[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) {
    throw 'Use PowerShell 7: pwsh -NoProfile -File .\scripts\validate-phase4.ps1'
}
$PSNativeCommandUseErrorActionPreference = $false
$repo = Split-Path -Parent $PSScriptRoot
$api = Join-Path $repo 'apps/api'
$stack = @('compose','-p','noctyrax-phase3-test','-f','compose.yaml','-f','compose.test.yaml','--profile','test')
$image = 'noctyrax-api:test'
$cache = Join-Path $repo '.cache/phase4-validation'
$results = [ordered]@{}
$secrets = @()

function Hide-Secrets([string]$Line) {
    foreach ($secret in $secrets) { $Line = $Line.Replace($secret, '[redacted]') }
    return $Line -replace '(?i)(postgresql(?:\+psycopg)?|redis|rediss)://[^\s@]+@', '$1://[redacted]@'
}

function Invoke-Checked([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments 2>&1 | ForEach-Object { Write-Host (Hide-Secrets "$_") }
    if ($LASTEXITCODE -ne 0) { throw "$Program exited with code $LASTEXITCODE." }
}

function Test-Step([string]$Name, [scriptblock]$Action, [string[]]$Requires = @()) {
    foreach ($check in $Requires) {
        if ($results[$check] -ne 'PASS') {
            $results[$Name] = 'BLOCKED'
            Write-Host "BLOCKED $Name (requires $check)"
            return
        }
    }
    Write-Host "--- $Name ---"
    try {
        & $Action
        $results[$Name] = 'PASS'
    } catch {
        $results[$Name] = 'FAIL'
        Write-Host (Hide-Secrets $_.Exception.Message)
    }
}

function Get-Fingerprint([string[]]$Paths) {
    return (($Paths | Sort-Object -Unique | ForEach-Object {
        if (Test-Path -LiteralPath $_ -PathType Leaf) {
            "$_ $((Get-FileHash -LiteralPath $_).Hash)"
        }
    }) -join '|')
}

function Get-ImageIdentity {
    $ids = & docker image inspect --format '{{.Id}}' $image noctyrax-api:local 2>$null
    if ($LASTEXITCODE -eq 0) { return ($ids -join '|') }
    return ''
}

function Assert-FrontendStopped {
    $properties = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties()
    if ($properties.GetActiveTcpListeners().Port -contains 8731) {
        throw 'Port 8731 is active. Stop the NocTyraX frontend before npm ci.'
    }
    $running = Get-CimInstance Win32_Process -Filter "Name = 'node.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -like "*$repo\apps\web*" -or
                       $_.CommandLine -like "*$($repo.Replace('\','/'))/apps/web*" }
    if ($running) { throw 'Stop the running NocTyraX frontend before npm ci.' }
}

Push-Location -LiteralPath $repo
try {
    if (Test-Path -LiteralPath '.env') {
        foreach ($line in Get-Content -LiteralPath '.env') {
            if ($line -match '^\s*(?:export\s+)?NOCTYRAX_[A-Z0-9_]*(?:PASSWORD|KEY|URL|SECRET)\s*=\s*(.+)$') {
                $value = $Matches[1].Trim()
                $secrets += $value.Trim('"', "'")
                $secrets += ($value -replace '\s+#.*$', '').Trim().Trim('"', "'")
            }
        }
    }
    $secrets += @(Get-ChildItem Env:NOCTYRAX_* | Where-Object Name -Match 'PASSWORD|KEY|URL|SECRET' |
        ForEach-Object Value)
    $secrets = @($secrets | Where-Object { $_ } | Sort-Object Length -Descending)

    Test-Step 'Docker engine' { Invoke-Checked docker @('info','--format','{{.ServerVersion}}') }
    Test-Step 'Compose files' {
        Invoke-Checked docker ($stack + @('config','--quiet'))
        Invoke-Checked docker @('compose','-p','noctyrax','-f','compose.yaml','--profile','mail','config','--quiet')
    }
    Test-Step 'Backend lockfile' {
        if (Test-Path -LiteralPath (Join-Path $api 'uv.lock')) {
            Write-Host 'Using existing uv.lock. Docker builds enforce locked sync.'
            return
        }
        $mount = @('--mount',"type=bind,source=$api,target=/project")
        if (Get-Command uv -ErrorAction SilentlyContinue) {
            Invoke-Checked uv @('lock','--project',$api)
            Invoke-Checked uv @('lock','--check','--project',$api)
        } else {
            if ($results['Docker engine'] -ne 'PASS') { throw 'No uv executable or accessible Docker engine.' }
            & docker image inspect $image *> $null
            if ($LASTEXITCODE -eq 0) {
                Invoke-Checked docker (@('run','--rm','--user','0:0') + $mount +
                    @($image,'uv','lock','--project','/project'))
            } else {
                $bootstrap = 'python -m pip install --disable-pip-version-check --no-cache-dir "uv>=0.8,<1" && uv lock --project /project'
                Invoke-Checked docker (@('run','--rm') + $mount +
                    @('python:3.12-slim','sh','-ec',$bootstrap))
            }
        }
        if (!(Test-Path -LiteralPath (Join-Path $api 'uv.lock'))) { throw 'uv.lock is missing.' }
    }
    Test-Step 'Backend images' {
        $files = & git ls-files --cached --others --exclude-standard -- apps/api
        if ($LASTEXITCODE -ne 0) { throw 'Could not enumerate backend build inputs.' }
        $fingerprint = Get-Fingerprint (@($files) + @('compose.yaml','compose.test.yaml'))
        $stamp = Join-Path $cache 'backend.txt'
        $ids = Get-ImageIdentity
        if ($ids -and (Test-Path -LiteralPath $stamp) -and
            (Get-Content -Raw -LiteralPath $stamp) -eq "$ids|$fingerprint") {
            Write-Host 'Reusing unchanged backend images.'
        } else {
            Invoke-Checked docker ($stack + @('build','migrate','test'))
            $ids = Get-ImageIdentity
            if (!$ids) { throw 'Expected backend images were not created.' }
            New-Item -ItemType Directory -Path $cache -Force | Out-Null
            Set-Content -LiteralPath $stamp -Value "$ids|$fingerprint" -NoNewline
        }
    } @('Docker engine','Compose files','Backend lockfile')
    Test-Step 'Ruff' {
        Invoke-Checked docker @('run','--rm',$image,'/app/.venv/bin/ruff','check','.')
    } @('Backend images')
    Test-Step 'Python audit' {
        Invoke-Checked docker @('run','--rm',$image,'/app/.venv/bin/pip-audit','--local')
    } @('Backend images')
    Test-Step 'Targeted Fernet fixture' {
        Invoke-Checked docker @('run','--rm',$image,'/app/.venv/bin/pytest',
            'tests/test_auth.py::test_existing_fernet_key_and_ciphertext_format')
    } @('Backend images')
    Test-Step 'Isolated stores' {
        Invoke-Checked docker ($stack + @('up','-d','--wait','postgres','redis'))
    } @('Backend images')
    Test-Step 'Migration and rollback' {
        $migration = $stack + @('run','--rm','--no-deps','migrate','/app/.venv/bin/alembic')
        Invoke-Checked docker ($migration + @('upgrade','head'))
        Invoke-Checked docker ($migration + @('downgrade','0001_foundation'))
        Invoke-Checked docker ($migration + @('upgrade','head'))
    } @('Isolated stores')
    Test-Step 'Targeted login regressions' {
        Invoke-Checked docker ($stack + @('run','--rm','--no-deps','test','/app/.venv/bin/pytest',
            'tests/test_auth.py::test_account_lifecycle',
            'tests/test_auth.py::test_secure_cookie_and_invitation_remains_unprivileged'))
    } @('Migration and rollback')
    Test-Step 'Full backend regression' {
        Invoke-Checked docker ($stack + @('run','--rm','--no-deps','test','/app/.venv/bin/pytest'))
    } @('Targeted Fernet fixture','Targeted login regressions')

    Push-Location -LiteralPath (Join-Path $repo 'apps/web')
    try {
        Test-Step 'Frontend dependencies' {
            $stamp = Join-Path $cache 'frontend.txt'
            $tools = "$(node --version)|$(npm.cmd --version)"
            $manifests = @('package.json','package-lock.json','node_modules/.package-lock.json')
            $fingerprint = "$tools|" + (Get-Fingerprint $manifests)
            if ((Test-Path 'node_modules/.bin/next.cmd') -and (Test-Path -LiteralPath $stamp) -and
                (Get-Content -Raw -LiteralPath $stamp) -eq $fingerprint) {
                Write-Host 'Reusing unchanged frontend dependencies.'
                return
            }
            Assert-FrontendStopped
            Invoke-Checked npm.cmd @('ci','--no-audit','--cache',(Join-Path $repo '.cache/npm'))
            New-Item -ItemType Directory -Path $cache -Force | Out-Null
            Set-Content -LiteralPath $stamp -Value ("$tools|" + (Get-Fingerprint $manifests)) -NoNewline
        }
        Test-Step 'Frontend audit' { Invoke-Checked npm.cmd @('audit') } @('Frontend dependencies')
        Test-Step 'Frontend tests' { Invoke-Checked npm.cmd @('test') } @('Frontend dependencies')
        Test-Step 'Frontend production build' {
            Invoke-Checked npm.cmd @('run','build')
        } @('Frontend dependencies')
    } finally {
        Pop-Location
    }
} finally {
    Pop-Location
}

Write-Host 'Validation summary'
foreach ($name in $results.Keys) { Write-Host "$($results[$name]) $name" }
Write-Host 'Interactive browser and external SMTP checks require a separately configured local stack.'
if ($results.Values -contains 'FAIL' -or $results.Values -contains 'BLOCKED') { exit 1 }
