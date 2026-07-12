Set-Location $PSScriptRoot

if (-not (Test-Path .venv)) {
    & 'C:\Users\rbharad1\AppData\Local\Microsoft\WindowsApps\python.exe' -m venv .venv
}

$indexUrl = $env:HSIE_PYPI_INDEX_URL
if ([string]::IsNullOrWhiteSpace($indexUrl)) {
    $indexCandidates = @(
        'https://pypi.tuna.tsinghua.edu.cn/simple',
        'https://mirrors.aliyun.com/pypi/simple',
        'https://pypi.org/simple'
    )
} else {
    $indexCandidates = @($indexUrl)
}

& '.\.venv\Scripts\python.exe' -m pip install --upgrade pip setuptools wheel

$installed = $false
foreach ($candidate in $indexCandidates) {
    try {
        & '.\.venv\Scripts\python.exe' -m pip install --default-timeout 60 --retries 3 --index-url $candidate -r requirements.txt
        $installed = $true
        break
    } catch {
        Write-Host "Package install failed for index: $candidate"
    }
}

if (-not $installed) {
    throw 'Unable to install project dependencies from the available package indexes.'
}
