<#
.SYNOPSIS
    Move browser-downloaded MIMIC-IV files into the expected data layout.

.DESCRIPTION
    Companion to download_mimic_subset.ps1 for the browser-download fallback:
    you click the file links on PhysioNet while logged in, this script finds the
    files (Downloads, Desktop\Physcio, or -Source), moves them into
    C:\data\mimic-iv\ with the correct module structure, de-duplicates browser
    " (1)" suffixes, and prints exactly which files are still missing with the
    URL to click for each. Re-run after each batch of downloads.

.EXAMPLE
    .\organize_mimic_downloads.ps1
#>
param(
    [string[]]$Source = @("$env:USERPROFILE\Downloads", "$env:USERPROFILE\Desktop\Physcio"),
    [string]$Dest = 'C:\data\mimic-iv'
)

$CoreVer = '3.1'; $NoteVer = '2.2'
$Base = 'https://physionet.org/files'

# filename -> (relative target dir, source project path)
$Plan = @{}
foreach ($t in 'patients','admissions','labevents','d_labitems','diagnoses_icd',
              'procedures_icd','prescriptions','microbiologyevents') {
    $Plan["$t.csv.gz"] = @("mimiciv-$CoreVer\hosp", "mimiciv/$CoreVer/hosp")
}
foreach ($t in 'icustays','chartevents','inputevents','outputevents','d_items') {
    $Plan["$t.csv.gz"] = @("mimiciv-$CoreVer\icu", "mimiciv/$CoreVer/icu")
}
foreach ($t in 'discharge','radiology') {
    $Plan["$t.csv.gz"] = @("mimic-iv-note-$NoteVer\note", "mimic-iv-note/$NoteVer/note")
}

if ($Dest -like '*agentic-ai-clinical-decision-support*') {
    Write-Host 'REFUSING: destination is inside the git repository (R8).' -ForegroundColor Red; exit 1
}

$moved = 0
foreach ($name in $Plan.Keys) {
    $relDir = $Plan[$name][0]
    $target = Join-Path (Join-Path $Dest $relDir) $name
    if (Test-Path $target) { continue }
    # accept exact name or browser-dedup variants like "name (1).csv.gz"
    $stem = $name -replace '\.csv\.gz$', ''
    $found = $null
    foreach ($dir in $Source) {
        if (-not (Test-Path $dir)) { continue }
        $found = Get-ChildItem $dir -File |
            Where-Object { $_.Name -eq $name -or $_.Name -match ('^' + [regex]::Escape($stem) + ' \(\d+\)\.csv\.gz$') } |
            Sort-Object Length -Descending | Select-Object -First 1
        if ($found) { break }
    }
    if ($found -and $found.Length -gt 0) {
        New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
        Move-Item $found.FullName $target
        Write-Host ('  placed {0,-26} -> {1}  ({2:N1} MB)' -f $name, $relDir, ($found.Length / 1MB)) -ForegroundColor Green
        $moved++
    }
}

Write-Host ''
$missing = @()
foreach ($name in $Plan.Keys | Sort-Object) {
    $relDir, $proj = $Plan[$name]
    if (-not (Test-Path (Join-Path (Join-Path $Dest $relDir) $name))) {
        $missing += [pscustomobject]@{ File = $name; Url = "$Base/$proj/$name" }
    }
}

if ($missing.Count -eq 0) {
    $bytes = (Get-ChildItem $Dest -Recurse -File | Measure-Object Length -Sum).Sum
    Write-Host ('ALL 15 FILES IN PLACE — {0:N2} GB total at {1}' -f ($bytes / 1GB), $Dest) -ForegroundColor Green
    Write-Host 'Tell the assistant: cohort extraction (H3) can start.'
} else {
    Write-Host ("{0} file(s) still missing - click these while logged in to PhysioNet:" -f $missing.Count) -ForegroundColor Yellow
    $missing | ForEach-Object { Write-Host ('  ' + $_.Url) }
    Write-Host ''
    Write-Host 'Downloads land in your browser download folder; re-run this script after each batch.'
}
