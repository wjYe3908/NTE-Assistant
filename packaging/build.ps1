$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $compiler = Join-Path $PWD 'build\nsis\Bin\makensis.exe'
    if (-not (Test-Path -LiteralPath $compiler)) {
        $compiler = (Get-Command makensis.exe).Source
    }
    New-Item -ItemType Directory -Force -Path 'release' | Out-Null
    python -m PyInstaller --noconfirm --distpath build/dist --workpath build/work packaging/Coffee.spec
    if ($LASTEXITCODE) { throw 'PyInstaller failed' }
    python tests/check_exe.py build/dist/Coffee/Coffee.exe
    if ($LASTEXITCODE) { throw 'Self-test failed' }
    python packaging/manifest.py
    if ($LASTEXITCODE) { throw 'Manifest failed' }
    & $compiler /INPUTCHARSET UTF8 /V3 packaging/setup.nsi
    if ($LASTEXITCODE) { throw 'NSIS failed' }
    python tests/check_package.py
    if ($LASTEXITCODE) { throw 'Installation test failed' }
    python packaging/archive.py
    if ($LASTEXITCODE) { throw 'ZIP verification failed' }
} finally {
    Pop-Location
}
