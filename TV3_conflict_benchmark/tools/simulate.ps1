param(
    [string]$Instance = 'tests/data/tiny.inst',
    [ValidateSet('first', 'earliest', 'cardinal')][string]$Policy = 'cardinal',
    [string]$KhoaRoot = '../khoa_reference',
    [switch]$ExportOnly
)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    $viewerPython = '.venv-planviz/Scripts/python.exe'
    $exporter = Join-Path $KhoaRoot 'multi_agent_path/scripts/planviz.py'
    foreach ($required in @('build/cbs_tv3.exe', 'build/tv4/tv4_cli.exe', $exporter)) {
        if (!(Test-Path -LiteralPath $required)) { throw "Missing $required. See README PlanViz setup." }
    }
    $out = 'build/planviz'
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    & build/cbs_tv3.exe --instance $Instance --conflict $Policy --timeout 10 --output "$out/solution.json" --paths "$out/paths.txt"
    if ($LASTEXITCODE -ne 0) { throw 'CBS failed.' }
    $solution = Get-Content "$out/solution.json" -Raw | ConvertFrom-Json
    if ($solution.status -ne 'solved') { throw "CBS status: $($solution.status); no simulation exported." }
    # Current TV3 harness writes the common `agents K` / `id x,y ...` format,
    # called tv1 by the TV4 adapter (not its older `agent i: (x,y)` tv3 format).
    & python $exporter --cli build/tv4/tv4_cli.exe --instance $Instance --solution "$out/solution.json" --paths "$out/paths.txt" --paths-format tv1 --output-dir $out
    if ($LASTEXITCODE -ne 0) { throw 'Validation/export failed.' }
    if (!$ExportOnly) {
        & $viewerPython third_party/PlanViz/script/run.py --map "$out/map.map" --plan "$out/plan.json"
        if ($LASTEXITCODE -ne 0) { throw 'PlanViz failed.' }
    }
} finally { Pop-Location }
