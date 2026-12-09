param([string]$Python = "./.venv/Scripts/python.exe")

$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
    $assets = Join-Path (Get-Location) 'visualizer/assets'
    & $Python -m PyInstaller --noconfirm --windowed --name ZDEM-Bond-Fracture --specpath build --add-data "${assets}:visualizer/assets" main.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    $release = 'dist/ZDEM-Bond-Fracture'
    Copy-Item LICENSE "$release/LICENSE.txt"
    @'
双击 ZDEM-Bond-Fracture.exe，再点击「打开示例」。
分析自己的数据时，点击「打开文件夹」，选择放有 ZDEM 导出文件的文件夹。
请先解压整个压缩包，并让程序和 _internal 文件夹放在一起。
'@ | Set-Content "$release/使用说明.txt" -Encoding utf8
    Compress-Archive -Path $release -DestinationPath 'dist/ZDEM-Bond-Fracture-Windows-x64.zip' -Force
    & $Python -m PyInstaller --noconfirm --onefile --windowed --name ZDEM-Bond-Fracture-Windows-x64 --specpath build --add-data "${assets}:visualizer/assets" main.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Pop-Location
}
