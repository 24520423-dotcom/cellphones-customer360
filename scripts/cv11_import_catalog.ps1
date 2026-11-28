# CV11.1 - Safe WooCommerce catalog importer (localhost, HTTP OAuth 1.0a)
# PowerShell 5.1+ / PowerShell 7+. DRY RUN unless -Apply is provided.
# FIX: Keep a persistent tag catalog separate from each product's tag references.
# Safe to re-run: existing products are skipped by SKU.
param(
    [string]$CsvPath = (Join-Path $HOME 'Downloads\CV11_25_dien_thoai_import_WooCommerce.csv'),
    [string]$StoreUrl = 'http://localhost/shopdongho',
    [switch]$Apply
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

if (-not (Test-Path -LiteralPath $CsvPath)) {
    throw "CSV not found: $CsvPath. Download the CSV into Downloads or use -CsvPath."
}
if ($StoreUrl -notmatch '^http://(localhost|127\.0\.0\.1)(:\d+)?(/|$)') {
    throw "Safety guard: only a local HTTP WordPress site is allowed."
}

$rows = @(Import-Csv -LiteralPath $CsvPath -Encoding UTF8)
if ($rows.Count -ne 25) { throw "Expected 25 rows, found $($rows.Count). Stop." }
$skus = @($rows | ForEach-Object { $_.SKU.Trim() })
if (($skus | Select-Object -Unique).Count -ne 25 -or @($skus | Where-Object { -not $_ }).Count -gt 0) {
    throw 'CSV contains blank or duplicate SKUs. Stop.'
}
foreach ($r in $rows) {
    if ($r.'Loại' -ne 'simple') { throw "Only simple products supported: $($r.SKU)" }
    if ($r.'Giá thông thường' -notmatch '^\d+$' -or $r.'Giá khuyến mãi' -notmatch '^\d+$' -or $r.'Tồn kho' -notmatch '^\d+$') {
        throw "Invalid price/stock for $($r.SKU)"
    }
    if ([decimal]$r.'Giá khuyến mãi' -gt [decimal]$r.'Giá thông thường') {
        throw "Sale price exceeds regular price for $($r.SKU)"
    }
}
Write-Host "CSV OK: $($rows.Count) products; unique SKUs."
$rows | Select-Object SKU, 'Tên', 'Giá khuyến mãi', 'Tồn kho' | Format-Table -AutoSize

if (-not $Apply) {
    Write-Host ''
    Write-Host 'DRY RUN ONLY - no changes made.'
    Write-Host 'To import: run this script with -Apply (you will need a WooCommerce Read/Write API key).'
    exit 0
}

$confirmation = Read-Host 'Type IMPORT25 to create missing SKUs on local WooCommerce'
if ($confirmation -cne 'IMPORT25') {
    Write-Host 'Cancelled: no changes made.'
    exit 0
}

function Get-SecretText([string]$prompt) {
    $secure = Read-Host $prompt -AsSecureString
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
}

$script:consumerKey = Get-SecretText 'WooCommerce Consumer Key (ck_...)'
$script:consumerSecret = Get-SecretText 'WooCommerce Consumer Secret (cs_...)'
if ($script:consumerKey -notmatch '^ck_[a-fA-F0-9]+' -or $script:consumerSecret -notmatch '^cs_[a-fA-F0-9]+') {
    throw 'Invalid WooCommerce API key format.'
}

function Encode-OAuth([string]$s) {
    return [Uri]::EscapeDataString($s).Replace('%7E', '~')
}

function Invoke-Woo([string]$Method, [string]$Endpoint, [hashtable]$Params = @{}, $Data = $null) {
    $baseUrl = $StoreUrl.TrimEnd('/') + '/wp-json/wc/v3/' + $Endpoint.TrimStart('/')
    $signatureParams = [ordered]@{
        oauth_consumer_key     = $script:consumerKey
        oauth_nonce            = [guid]::NewGuid().ToString('N')
        oauth_signature_method = 'HMAC-SHA1'
        oauth_timestamp        = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds().ToString()
        oauth_version          = '1.0'
    }
    foreach ($k in $Params.Keys) { $signatureParams[[string]$k] = [string]$Params[$k] }

    $encoded = @(
        foreach ($k in $signatureParams.Keys) {
            (Encode-OAuth ([string]$k)) + '=' + (Encode-OAuth ([string]$signatureParams[$k]))
        }
    )
    [Array]::Sort($encoded, [StringComparer]::Ordinal)
    $parameterString = $encoded -join '&'
    $baseString = $Method.ToUpperInvariant() + '&' + (Encode-OAuth $baseUrl) + '&' + (Encode-OAuth $parameterString)
    $signingKey = (Encode-OAuth $script:consumerSecret) + '&'

    $hmac = [System.Security.Cryptography.HMACSHA1]::new([Text.Encoding]::ASCII.GetBytes($signingKey))
    try { $sig = [Convert]::ToBase64String($hmac.ComputeHash([Text.Encoding]::UTF8.GetBytes($baseString))) }
    finally { $hmac.Dispose() }

    # The HTTP request contains the consumer key and signature, NEVER consumer secret.
    $queryParts = @(
        foreach ($k in $signatureParams.Keys) {
            (Encode-OAuth ([string]$k)) + '=' + (Encode-OAuth ([string]$signatureParams[$k]))
        }
    )
    $queryParts += 'oauth_signature=' + (Encode-OAuth $sig)
    $url = $baseUrl + '?' + ($queryParts -join '&')

    try {
        if ($null -eq $Data) {
            return (Invoke-RestMethod -Uri $url -Method $Method -TimeoutSec 30)
        }
        $body = $Data | ConvertTo-Json -Depth 14 -Compress
        $utf8Body = [Text.Encoding]::UTF8.GetBytes($body)
        return (Invoke-RestMethod -Uri $url -Method $Method -Body $utf8Body -ContentType 'application/json; charset=utf-8' -TimeoutSec 45)
    }
    catch {
        $message = $_.Exception.Message
        if ($_.ErrorDetails -and $_.ErrorDetails.Message) {
            try {
                $decoded = $_.ErrorDetails.Message | ConvertFrom-Json
                if ($decoded.message) { $message = $decoded.message }
            } catch {}
        }
        throw "WooCommerce API $Method $Endpoint failed: $message"
    }
}

Write-Host 'Checking WooCommerce API authentication...'
$null = Invoke-Woo 'GET' 'products' @{ per_page = 1 }

$script:categories = @()
for ($page=1; $page -le 10; $page++) {
    $chunk = @(Invoke-Woo 'GET' 'products/categories' @{per_page=100;page=$page})
    $script:categories += $chunk
    if ($chunk.Count -lt 100) { break }
}
function Ensure-Category([string]$Name, [int]$Parent = 0) {
    $c = @($script:categories | Where-Object { $_.name -ceq $Name -and [int]$_.parent -eq $Parent } | Select-Object -First 1)
    if ($c.Count -gt 0) { return [int]$c[0].id }
    $created = Invoke-Woo 'POST' 'products/categories' @{} @{ name=$Name; parent=$Parent }
    $script:categories += $created
    Write-Host "CREATED CATEGORY: $Name (parent $Parent)"
    return [int]$created.id
}

$script:tagCatalog = @()
for ($page=1; $page -le 10; $page++) {
    $chunk = @(Invoke-Woo 'GET' 'products/tags' @{per_page=100;page=$page})
    $script:tagCatalog += $chunk
    if ($chunk.Count -lt 100) { break }
}
function Ensure-Tag([string]$Name) {
    $t = @($script:tagCatalog | Where-Object { $_.name -ieq $Name } | Select-Object -First 1)
    if ($t.Count -gt 0) { return [int]$t[0].id }
    $created = Invoke-Woo 'POST' 'products/tags' @{} @{name=$Name}
    $script:tagCatalog += $created
    return [int]$created.id
}

$rootId = Ensure-Category 'Điện thoại' 0
$createdCount = 0
$skippedCount = 0
$errors = @()

foreach ($r in $rows) {
    $sku = [string]$r.SKU
    try {
        $found = @(Invoke-Woo 'GET' 'products' @{sku=$sku;per_page=10})
        if ($found.Count -gt 0) {
            $skippedCount++
            Write-Host "SKIP EXISTS: $sku"
            continue
        }

        $brands = @()
        foreach ($part in ([string]$r.'Danh mục').Split(',')) {
            $part = $part.Trim()
            if ($part.Contains('>')) {
                $brand = $part.Split('>')[-1].Trim()
                if ($brand -and $brands -notcontains $brand) { $brands += $brand }
            }
        }
        $cats = @(@{id=$rootId})
        foreach ($brand in $brands) { $cats += @{id=(Ensure-Category $brand $rootId)} }

        $productTags = @()
        foreach ($label in ([string]$r.'Thẻ').Split(',')) {
            $tag = $label.Trim()
            if ($tag) { $productTags += @{id=(Ensure-Tag $tag)} }
        }

        $attrs = @()
        for ($n=1; $n -le 4; $n++) {
            $nm = [string]$r.("Tên thuộc tính $n")
            $val = [string]$r.("Giá trị thuộc tính $n")
            if ($nm -and $val) {
                $attrs += @{
                    name=$nm
                    visible=($r.("Thuộc tính hiển thị $n") -eq '1')
                    variation=$false
                    options=@($val)
                }
            }
        }

        $data = @{
            name                = [string]$r.'Tên'
            type                = 'simple'
            status              = 'publish'
            catalog_visibility  = 'visible'
            sku                 = $sku
            description         = [string]$r.'Mô tả'
            short_description   = [string]$r.'Mô tả ngắn'
            regular_price       = [string]$r.'Giá thông thường'
            sale_price          = [string]$r.'Giá khuyến mãi'
            manage_stock        = $true
            stock_quantity      = [int]$r.'Tồn kho'
            featured            = ($r.'Là sản phẩm nổi bật?' -eq '1')
            reviews_allowed     = ($r.'Cho phép khách hàng đánh giá?' -eq '1')
            categories          = $cats
            tags                = $productTags
            attributes          = $attrs
            virtual             = $false
            downloadable        = $false
        }
        $created = Invoke-Woo 'POST' 'products' @{} $data
        if (-not $created.id -or $created.sku -ne $sku) {
            throw 'API response did not confirm the new product SKU.'
        }
        $createdCount++
        Write-Host "CREATED $createdCount : $sku | ID $($created.id)"
    }
    catch {
        $errors += "$sku : $($_.Exception.Message)"
        Write-Warning "FAILED: $sku (no overwrite attempted)"
    }
}

Write-Host ''
Write-Host '=== IMPORT SUMMARY ==='
Write-Host "CREATED: $createdCount"
Write-Host "SKIPPED EXISTING: $skippedCount"
Write-Host "ERRORS: $($errors.Count)"
if ($errors.Count -gt 0) {
    $errors | ForEach-Object { Write-Host $_ }
    exit 1
}
Write-Host 'DONE. Existing watches were not modified. Check Products > All Products in WordPress.'
