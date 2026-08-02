[CmdletBinding()]
param(
    [string]$CodexHome = (Join-Path $HOME ".codex")
)

$ErrorActionPreference = "Stop"

$repositoryBase = "https://raw.githubusercontent.com/JayziLi/-codex-/main"
$petId = "little-remielle"
$target = Join-Path $CodexHome "pets\$petId"
$staging = Join-Path $target (".installing-" + [guid]::NewGuid().ToString("N"))

New-Item -ItemType Directory -Force -Path $staging | Out-Null

try {
    $publishedFiles = "codex-pet/pet.json", "codex-pet/spritesheet.webp"
    foreach ($publishedFile in $publishedFiles) {
        $name = Split-Path -Leaf $publishedFile
        & curl.exe --fail --location --silent --show-error `
            --output (Join-Path $staging $name) `
            "$repositoryBase/$publishedFile"
        if ($LASTEXITCODE -ne 0) {
            throw "Download failed for $name"
        }
    }

    $manifest = Get-Content -Raw -Encoding utf8 (Join-Path $staging "pet.json") |
        ConvertFrom-Json
    if ($manifest.id -ne $petId) {
        throw "Unexpected pet ID: $($manifest.id)"
    }

    $spritesheet = [System.IO.File]::ReadAllBytes(
        (Join-Path $staging "spritesheet.webp")
    )
    $header = [System.Text.Encoding]::ASCII
    if (
        $spritesheet.Length -lt 12 -or
        $header.GetString($spritesheet, 0, 4) -ne "RIFF" -or
        $header.GetString($spritesheet, 8, 4) -ne "WEBP"
    ) {
        throw "Downloaded spritesheet is not a WebP file"
    }

    New-Item -ItemType Directory -Force -Path $target | Out-Null
    foreach ($name in "pet.json", "spritesheet.webp") {
        $incoming = Join-Path $target "$name.installing"
        Move-Item -Force -LiteralPath (Join-Path $staging $name) -Destination $incoming
        Move-Item -Force -LiteralPath $incoming -Destination (Join-Path $target $name)
    }

    Write-Output "Installed Little-Remielle to $target"
    Write-Output "Restart Codex or reselect the pet to load it."
}
finally {
    if (Test-Path -LiteralPath $staging) {
        Remove-Item -Force -Recurse -LiteralPath $staging
    }
}
