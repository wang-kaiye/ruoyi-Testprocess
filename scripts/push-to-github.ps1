param(
    [string]$RepoUrl = "https://wang-kaiye@github.com/wang-kaiye/ruoyi-Testprocess.git"
)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

$existing = git remote get-url origin 2>$null
if ($LASTEXITCODE -eq 0 -and $existing) {
    git remote set-url origin $RepoUrl
    Write-Host "updated origin -> $RepoUrl"
} else {
    git remote add origin $RepoUrl
    Write-Host "added origin -> $RepoUrl"
}

git branch -M main
Write-Host "pushing to $RepoUrl ..."
git push -u origin main
if ($LASTEXITCODE -eq 0) {
    Write-Host "done: $RepoUrl"
} else {
    Write-Host "push failed. Check repository exists and you are authenticated."
    exit 1
}


