param(
    [string]$Version = '',
    [string]$Notes = 'VietDroid hỗ trợ máy ảo Android 14 & 16, 122 dòng máy Điện thoại/Tablet/TV, giao diện Liquid Glass, điều khiển nhanh và lắc điện thoại.',
    [switch]$SkipSign
)

$ErrorActionPreference = 'Stop'

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PywFile = Join-Path $ProjectRoot 'VietDroid.pyw'
$BuildDir = Join-Path $ProjectRoot '.installer-build'
$VersionFile = Join-Path $PSScriptRoot 'version_info.txt'
$IssFile = Join-Path $PSScriptRoot 'VietDroid.iss'
$OutputDir = Join-Path $BuildDir 'dist\VietDroid'
$OutputExe = Join-Path $OutputDir 'VietDroid.exe'
$SetupExe = Join-Path $ProjectRoot 'VietDroid-Setup.exe'
$WebDir = Join-Path $ProjectRoot 'website'
$DownloadsDir = Join-Path $WebDir 'downloads'

$PywText = Get-Content -Path $PywFile -Raw -Encoding UTF8
if (-not $Version) {
    if ($PywText -match "APP_VERSION\s*=\s*'([^']+)'") {
        $Version = $Matches[1]
    } else {
        throw 'Khong doc duoc APP_VERSION trong VietDroid.pyw'
    }
} else {
    $UpdatedPyw = [regex]::Replace($PywText, "APP_VERSION\s*=\s*'[^']+'", "APP_VERSION = '$Version'", 1)
    [System.IO.File]::WriteAllText($PywFile, $UpdatedPyw, (New-Object System.Text.UTF8Encoding($false)))
}

$NumericParts = @([regex]::Matches($Version, '\d+') | ForEach-Object { [int]$_.Value })
while ($NumericParts.Count -lt 4) { $NumericParts += 0 }
$WinTuple = ($NumericParts[0..3] | ForEach-Object { [Math]::Min($_, 65535) })
$WinVerStr = ($WinTuple -join '.')
$WinVerPy = ($WinTuple -join ', ')

Write-Host "=== Phien ban dong goi: $Version (PE Binary: $WinVerStr) ==="

$VersionContent = @"
# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=($WinVerPy),
    prodvers=($WinVerPy),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo(
      [
        StringTable(
          '040904B0',
          [
            StringStruct('CompanyName', 'Vietdroid.com'),
            StringStruct('FileDescription', 'VietDroid'),
            StringStruct('FileVersion', '$Version'),
            StringStruct('InternalName', 'VietDroid'),
            StringStruct('LegalCopyright', '© 2026 Vietdroid.com'),
            StringStruct('OriginalFilename', 'VietDroid.exe'),
            StringStruct('ProductName', 'VietDroid'),
            StringStruct('ProductVersion', '$Version'),
          ]
        )
      ]
    ),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"@
[System.IO.File]::WriteAllText($VersionFile, $VersionContent, (New-Object System.Text.UTF8Encoding($false)))

# Ensure UTF-8 BOM for Inno Setup files so Vietnamese renders cleanly.
foreach ($BomFile in @((Join-Path $PSScriptRoot 'LICENSE_VI.txt'), (Join-Path $PSScriptRoot 'Vietnamese.isl'), $IssFile)) {
    $Bytes = [System.IO.File]::ReadAllBytes($BomFile)
    if ($Bytes.Length -lt 3 -or $Bytes[0] -ne 0xEF -or $Bytes[1] -ne 0xBB -or $Bytes[2] -ne 0xBF) {
        $WithBom = New-Object byte[] ($Bytes.Length + 3)
        $WithBom[0] = 0xEF; $WithBom[1] = 0xBB; $WithBom[2] = 0xBF
        [System.Array]::Copy($Bytes, 0, $WithBom, 3, $Bytes.Length)
        [System.IO.File]::WriteAllBytes($BomFile, $WithBom)
    }
}

Write-Host '=== 1. Build VietDroid (--onedir) voi PyInstaller ==='
Push-Location $ProjectRoot
try {
    python -m PyInstaller `
        --noconfirm `
        --clean `
        --onedir `
        --windowed `
        --noupx `
        --name VietDroid `
        --icon (Join-Path $ProjectRoot 'VietDroid.ico') `
        --version-file $VersionFile `
        --hidden-import liquid_glass_ui `
        --hidden-import keymapper `
        --hidden-import i18n `
        --hidden-import multi_sync `
        --hidden-import mcp_server `
        --hidden-import PIL `
        --hidden-import PIL.Image `
        --hidden-import PIL.ImageDraw `
        --hidden-import PIL.ImageTk `
        --collect-all webview `
        --collect-all clr_loader `
        --collect-all pythonnet `
        --add-data "$(Join-Path $ProjectRoot 'VietDroid.ico');." `
        --add-data "$(Join-Path $ProjectRoot 'VietDroid.png');." `
        --add-data "$(Join-Path $ProjectRoot 'VietDroid-ui.png');." `
        --add-data "$(Join-Path $ProjectRoot 'VietDroid-glow.png');." `
        --add-data "$(Join-Path $ProjectRoot 'README.md');." `
        --workpath (Join-Path $BuildDir 'work') `
        --specpath $BuildDir `
        --distpath (Join-Path $BuildDir 'dist') `
        (Join-Path $ProjectRoot 'VietDroid.pyw')
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller that bai voi ma loi $LASTEXITCODE"
    }
} finally {
    Pop-Location
}

Write-Host '=== 2. Tim trinh bien dich Inno Setup 6 (ISCC.exe) ==='
$IsccCandidates = @(
    (Get-Command ISCC.exe -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source),
    (Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe'),
    'C:\Program Files (x86)\Inno Setup 6\ISCC.exe',
    'C:\Program Files\Inno Setup 6\ISCC.exe'
) | Where-Object { $_ -and (Test-Path $_) }

$Iscc = $IsccCandidates | Select-Object -First 1
if (-not $Iscc) {
    throw 'Khong tim thay ISCC.exe (Inno Setup 6). Hay cai bang: winget install JRSoftware.InnoSetup'
}
Write-Host "Su dung: $Iscc"

Write-Host '=== 3. Dong goi bo cai dat VietDroid-Setup.exe ==='
& $Iscc "/DMyAppVersion=$Version" "/DMyAppWinVersion=$WinVerStr" $IssFile
if ($LASTEXITCODE -ne 0) {
    throw "ISCC.exe that bai voi ma loi $LASTEXITCODE"
}

Write-Host '=== 4. Xuat ban phat hanh cho website (downloads + update.json) ==='
$SetupHash = (Get-FileHash -Path $SetupExe -Algorithm SHA256).Hash.ToLowerInvariant()
$SetupSize = (Get-Item $SetupExe).Length
$VersionedName = "VietDroid-Setup-$Version.exe"

New-Item -ItemType Directory -Force -Path $DownloadsDir | Out-Null
Copy-Item -Path $SetupExe -Destination (Join-Path $DownloadsDir $VersionedName) -Force
Copy-Item -Path $SetupExe -Destination (Join-Path $DownloadsDir 'VietDroid-Setup.exe') -Force

$UpdateJsonPath = Join-Path $WebDir 'update.json'
$ExistingPlatforms = $null
if (Test-Path $UpdateJsonPath) {
    try {
        $PrevJson = Get-Content -Path $UpdateJsonPath -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($PrevJson.PSObject.Properties['platforms']) {
            $ExistingPlatforms = $PrevJson.platforms
        }
    } catch {}
}
$ReleasePayload = [ordered]@{
    version    = $Version
    url        = "https://vietdroid.com/downloads/$VersionedName"
    latest_url = 'https://vietdroid.com/downloads/VietDroid-Setup.exe'
    sha256     = $SetupHash
    size_bytes = $SetupSize
    released   = (Get-Date -Format 'yyyy-MM-dd')
    notes      = $Notes
    mandatory  = $false
}
if ($ExistingPlatforms) {
    $ReleasePayload['platforms'] = $ExistingPlatforms
}
$UpdateJson = $ReleasePayload | ConvertTo-Json -Depth 6
[System.IO.File]::WriteAllText($UpdateJsonPath, $UpdateJson + "`n", (New-Object System.Text.UTF8Encoding($false)))

if (-not $SkipSign) {
    Write-Host '=== 4b. Ky so Ed25519 cho update.json ==='
    python (Join-Path $PSScriptRoot 'sign_release.py') sign $UpdateJsonPath
    if ($LASTEXITCODE -ne 0) {
        throw "Ky so Ed25519 that bai voi ma loi $LASTEXITCODE"
    }
}

$IndexFile = Join-Path $WebDir 'index.html'
if (Test-Path $IndexFile) {
    $SizeMb = ('{0:F2} MB' -f ($SetupSize / 1MB))
    $Html = Get-Content -Path $IndexFile -Raw -Encoding UTF8
    $Html = [regex]::Replace($Html, 'VietDroid-Setup-[0-9A-Za-z._-]+\.exe', $VersionedName)
    $Html = [regex]::Replace($Html, 'v[0-9]+(?:\.[0-9]+){2,}', "v$Version")
    $Html = [regex]::Replace($Html, '(Phiên bản\s*(?:<strong>)?|Tải xuống VietDroid\s*<span class="cyan-text">|<span>Phiên bản</span><strong>|"softwareVersion":\s*")[0-9]+(?:\.[0-9]+){2,}', "`${1}$Version")
    $Html = [regex]::Replace($Html, '(Tải cho Windows \()[0-9]+\.[0-9]{2} MB(\))', "`${1}$SizeMb`${2}")
    [System.IO.File]::WriteAllText($IndexFile, $Html, (New-Object System.Text.UTF8Encoding($false)))
}
$LlmsFile = Join-Path $WebDir 'llms.txt'
if (Test-Path $LlmsFile) {
    $Llms = Get-Content -Path $LlmsFile -Raw -Encoding UTF8
    $Llms = [regex]::Replace($Llms, 'VietDroid-Setup-[0-9A-Za-z._-]+\.exe', $VersionedName)
    $Llms = [regex]::Replace($Llms, '(Phiên bản mới nhất:\s*)[0-9]+(?:\.[0-9]+){2,}', "`${1}$Version")
    [System.IO.File]::WriteAllText($LlmsFile, $Llms, (New-Object System.Text.UTF8Encoding($false)))
}

Write-Host '=== 5. Kiem tra thong tin ban quyen va phien ban ==='
foreach ($File in @($OutputExe, $SetupExe)) {
    $Item = Get-Item $File
    $Info = $Item.VersionInfo
    Write-Host ("{0} ({1:N2} MB) | Product={2} | Company={3} | Version={4} | Copyright={5}" -f `
        $Item.Name, ($Item.Length / 1MB), $Info.ProductName.Trim(), $Info.CompanyName.Trim(), $Info.ProductVersion.Trim(), $Info.LegalCopyright.Trim())
}
Write-Host "SHA-256: $SetupHash"
Write-Host "update.json: $(Join-Path $WebDir 'update.json')"
