[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$runtimePath = Join-Path $projectRoot 'backend\data\qdrant-runtime'
$dataPath = Join-Path $projectRoot 'backend\data\qdrant'
$binaryPath = Join-Path $runtimePath 'qdrant.exe'
$serverUrl = 'http://127.0.0.1:6333'
$version = 'v1.20.4'
$archiveHash = 'ed34c8209086a91829e1315bb8771611ada1ea6ac92d5a3d81630dad3e33d0a0'

function Test-QdrantReady {
    try {
        $response = Invoke-RestMethod -Uri "$serverUrl/readyz" -TimeoutSec 2
        return $response -eq 'all shards are ready'
    } catch {
        return $false
    }
}

if (Test-QdrantReady) {
    Write-Output "Qdrant is already ready at $serverUrl"
    return
}

New-Item -ItemType Directory -Path $runtimePath, $dataPath -Force | Out-Null

if (-not (Test-Path -LiteralPath $binaryPath)) {
    $archivePath = Join-Path $runtimePath 'qdrant-x86_64-pc-windows-msvc.zip'
    $releaseUrl = "https://github.com/qdrant/qdrant/releases/download/$version/qdrant-x86_64-pc-windows-msvc.zip"
    Invoke-WebRequest -UseBasicParsing -Uri $releaseUrl -OutFile $archivePath
    $actualHash = (Get-FileHash -LiteralPath $archivePath -Algorithm SHA256).Hash
    if ($actualHash.ToLowerInvariant() -ne $archiveHash) {
        throw 'Qdrant archive checksum mismatch; server was not started.'
    }
    Expand-Archive -LiteralPath $archivePath -DestinationPath $runtimePath -Force
}

# Bind only to this computer and keep all database files inside the project.
$storagePath = (Join-Path $dataPath 'storage').Replace('\', '/')
$snapshotsPath = (Join-Path $dataPath 'snapshots').Replace('\', '/')
$configPath = Join-Path $runtimePath 'local.yaml'
@"
log_level: INFO
telemetry_disabled: true
storage:
  storage_path: "$storagePath"
  snapshots_path: "$snapshotsPath"
service:
  host: "127.0.0.1"
  http_port: 6333
  grpc_port: 6334
cluster:
  enabled: false
"@ | Set-Content -LiteralPath $configPath -Encoding UTF8

$process = Start-Process -FilePath $binaryPath `
    -ArgumentList @('--config-path', ('"{0}"' -f $configPath)) `
    -WorkingDirectory $runtimePath -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $runtimePath 'stdout.log') `
    -RedirectStandardError (Join-Path $runtimePath 'stderr.log')
$process.Id | Set-Content -LiteralPath (Join-Path $runtimePath 'qdrant.pid')

for ($attempt = 0; $attempt -lt 20; $attempt++) {
    if (Test-QdrantReady) {
        Write-Output "Qdrant is ready at $serverUrl (PID $($process.Id))"
        Write-Output "Persistent data: $dataPath"
        return
    }
    $process.Refresh()
    if ($process.HasExited) {
        throw "Qdrant exited. Check logs in $runtimePath"
    }
    Start-Sleep -Milliseconds 500
}
throw "Qdrant did not become ready. Check logs in $runtimePath"
