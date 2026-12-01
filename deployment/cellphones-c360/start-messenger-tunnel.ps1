[CmdletBinding()]
param(
    [string]$CloudflaredExe = 'cloudflared.exe',
    [string]$PythonExe = 'python.exe',
    [string]$StateDirectory = (Join-Path $env:LOCALAPPDATA 'CellphoneSC360\MessengerTunnel'),
    [ValidateRange(30, 300)][int]$StartupTimeoutSeconds = 120,
    [switch]$Restart
)

$ErrorActionPreference = 'Stop'
$proxyPort = 8765
$metricsPort = 20242
$origin = "http://127.0.0.1:$proxyPort"
$metrics = "http://127.0.0.1:$metricsPort"
$callbackPath = '/api/method/cellphones_c360.api.messenger_webhook.facebook_webhook'
$proxyScript = Join-Path $PSScriptRoot 'messenger_webhook_proxy.py'
$curl = (Get-Command curl.exe -CommandType Application).Source

function Get-LoopbackListener([int]$Port) {
    $listeners = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
    if ($listeners.Count -eq 0) { return }
    if ($listeners.Count -ne 1 -or $listeners[0].LocalAddress -ne '127.0.0.1') {
        throw "Port $Port must have a single loopback-only listener."
    }
    Get-CimInstance Win32_Process -Filter ('ProcessId = ' + $listeners[0].OwningProcess)
}

function Get-HttpStatus([string]$Url) {
    & $curl --silent --max-time 4 --output NUL --write-out '%{http_code}' $Url
}

function Test-Proxy([string]$BaseUrl) {
    foreach ($path in @('/crm', '/login', '/api/resource/User')) {
        if ((Get-HttpStatus ($BaseUrl + $path)) -ne '404') { return $false }
    }
    # This probe uses a random non-credential and checks that the request reaches Frappe.
    $probe = [guid]::NewGuid().ToString('N')
    $query = "?hub.mode=subscribe&hub.verify_token=$probe&hub.challenge=001234"
    return (Get-HttpStatus ($BaseUrl + $callbackPath + $query)) -eq '403'
}

function Get-CallbackUrl {
    try {
        $ready = Invoke-RestMethod "$metrics/ready" -TimeoutSec 2
        if ($ready.readyConnections -lt 1) { return }
        $hostName = (Invoke-RestMethod "$metrics/quicktunnel" -TimeoutSec 2).hostname
    } catch { return }
    if ($hostName -match '^(?:https://)?([a-z0-9-]+\.trycloudflare\.com)/?$') {
        return 'https://' + $Matches[1] + $callbackPath
    }
}

$state = New-Item -ItemType Directory -Path $StateDirectory -Force
$lockPath = Join-Path $state.FullName 'start.lock'
try { $lock = [IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None') }
catch [IO.IOException] { throw 'Another Messenger tunnel startup is in progress.' }

$startedTunnel = $null
try {
    $cloudflared = (Get-Command $CloudflaredExe -CommandType Application).Source
    $proxy = Get-LoopbackListener $proxyPort
    if ($proxy -and $proxy.CommandLine -notmatch '[/\\]messenger_webhook_proxy\.py(?:"|\s|$)') {
        throw "Port $proxyPort is in use by a different service."
    }
    if (-not $proxy) {
        $python = (Get-Command $PythonExe -CommandType Application).Source
        $diagnostics = Join-Path $state.FullName 'webhook-diagnostic.jsonl'
        $proxyArgs = '"{0}" --port {1} --frappe-port 8000 --site crm.localhost --diagnostic-log "{2}"' -f $proxyScript, $proxyPort, $diagnostics
        Start-Process -FilePath $python -ArgumentList $proxyArgs -WindowStyle Hidden
        foreach ($attempt in 1..20) {
            Start-Sleep -Milliseconds 250
            $proxy = Get-LoopbackListener $proxyPort
            if ($proxy) { break }
        }
    }
    if (-not $proxy -or $proxy.CommandLine -notmatch '[/\\]messenger_webhook_proxy\.py(?:"|\s|$)' -or -not (Test-Proxy $origin)) {
        throw 'The Messenger proxy or crm.localhost failed its local checks.'
    }

    $connector = Get-LoopbackListener $metricsPort
    if ($connector) {
        $expectedArgs = "\btunnel --url $([regex]::Escape($origin)) --metrics 127\.0\.0\.1:$metricsPort(?:\s|$)"
        if ($connector.ExecutablePath -ne $cloudflared -or $connector.CommandLine -notmatch $expectedArgs) {
            throw "Port $metricsPort is in use by a different service."
        }
        if ($Restart -or -not (Get-CallbackUrl)) {
            $process = Get-Process -Id $connector.ProcessId
            Stop-Process -InputObject $process
            if (-not $process.WaitForExit(5000)) { throw 'The previous Messenger tunnel did not stop.' }
            $connector = $null
        }
    }
    if (-not $connector) {
        # Cloudflared can log full request URLs on origin errors at lower log levels.
        $tunnelArgs = "tunnel --url $origin --metrics 127.0.0.1:$metricsPort --protocol http2 --loglevel fatal --no-autoupdate"
        $startedTunnel = Start-Process -FilePath $cloudflared -ArgumentList $tunnelArgs -WindowStyle Hidden -PassThru
    }

    $deadline = (Get-Date).AddSeconds($StartupTimeoutSeconds)
    do {
        if ($startedTunnel -and $startedTunnel.HasExited) { throw 'Cloudflared exited before the tunnel was ready.' }
        $callback = Get-CallbackUrl
        if ($callback) {
            $publicBase = ([uri]$callback).GetLeftPart([System.UriPartial]::Authority)
            if (Test-Proxy $publicBase) { break }
        }
        $callback = $null
        Start-Sleep -Seconds 2
    } while ((Get-Date) -lt $deadline)
    if (-not $callback) { throw 'The public Messenger callback failed its HTTPS checks.' }

    $callbackFile = Join-Path $state.FullName 'callback-url.txt'
    $previousUrl = Get-Content -LiteralPath $callbackFile -ErrorAction SilentlyContinue
    Set-Content -LiteralPath $callbackFile -Value $callback -Encoding Ascii
    if ($previousUrl -and $previousUrl -ne $callback) {
        Write-Host 'Callback URL changed. Update it in the existing Meta app and verify again.'
    }
    Write-Output $callback
} catch {
    if ($startedTunnel -and -not $startedTunnel.HasExited) { Stop-Process -InputObject $startedTunnel }
    throw
} finally {
    $lock.Dispose()
}
