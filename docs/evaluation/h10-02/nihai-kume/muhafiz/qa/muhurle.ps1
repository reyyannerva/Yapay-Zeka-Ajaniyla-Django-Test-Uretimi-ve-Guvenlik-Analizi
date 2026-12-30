# Mühürleme (kılavuz §7 + nihai iş akışı kuralları). Muhafız kendi terminalinde çalıştırır:
#   powershell -ExecutionPolicy Bypass -File qa\muhurle.ps1
# Önce qa/muhur_oncesi.py başarıyla tamamlanmış olmalıdır.
# Parola bu betik tarafından gizli olarak iki kez sorulur (ekrana yazılmaz). 7-Zip'e yalnızca standart girdi
# kanalından verilir; komut satırına, dosyaya, komut geçmişine veya günlüğe yazılmaz.
# Parola kuralı: en az 20 karakter, boşluksuz yazdırılabilir ASCII (klavye düzeni/kodlama farkı olmasın diye).
# Arşiv açılıp manifestle birebir doğrulanmadan işlem tamamlanmış sayılmaz. Herhangi bir adım başarısız olursa
# doğrulanmamış arşiv silinir ve hazırlık klasörü korunur; komut olduğu gibi yeniden çalıştırılabilir.
# Not (S10): 7-Zip 23.01'de "x -p" boş parola anlamına gelir ve parola sormaz; bu yüzden açmada -p kullanılmaz.
param([System.Security.SecureString]$Parola)   # yalnızca otomatik sınama içindir; normal kullanımda verilmez
$ErrorActionPreference = "Stop"
$Kok = Split-Path -Parent $PSScriptRoot
$SevenZip = "C:\Program Files\7-Zip\7z.exe"
$Py = Join-Path $Kok "_venv\Scripts\python.exe"
$Hazirlik = Join-Path $Kok "_calisma\muhur"
$Acilan = Join-Path $Hazirlik "acilan"
$Cikti = Join-Path $Kok "muhur"
$Arsiv = Join-Path $Cikti "nihai-kume.7z"
$HashDosyasi = Join-Path $Kok "paylasim\nihai-kume-hash.json"

if (-not (Test-Path $SevenZip)) { throw "7-Zip bulunamadı: $SevenZip" }
if (-not (Test-Path (Join-Path $Hazirlik "hash-taslak.json"))) { throw "Önce qa/muhur_oncesi.py çalıştırılmalı." }
if (-not ((Test-Path (Join-Path $Hazirlik "INSAN-ONAYI-TAMAM")) -or (Test-Path (Join-Path $Hazirlik "YZ-DOGRULAMA-TAMAM")))) { throw "Etiket doğrulaması tamamlanmamış: qa/muhur_oncesi.py başarıyla çalışmalı." }
if (Test-Path $Arsiv) { throw "$Arsiv zaten var; üzerine yazılmaz." }
if (Test-Path $HashDosyasi) { throw "$HashDosyasi zaten var; üzerine yazılmaz." }
if (Test-Path $Acilan) { Remove-Item -Recurse -Force $Acilan }
New-Item -ItemType Directory -Force $Cikti | Out-Null

function Get-DuzMetin([System.Security.SecureString]$s) {
    $b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
    try { [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b) }
}

if (-not $Parola) {
    Write-Host "`n=== Arşiv parolası (en az 20 karakter, boşluksuz ASCII; ekrana yazılmaz) ===" -ForegroundColor Cyan
    $Parola = Read-Host "Parola" -AsSecureString
    $Tekrar = Read-Host "Parola (tekrar)" -AsSecureString
    $a = Get-DuzMetin $Parola; $b = Get-DuzMetin $Tekrar
    $ayni = [string]::Equals($a, $b, [StringComparison]::Ordinal)
    $a = $null; $b = $null; $Tekrar.Dispose()
    if (-not $ayni) { throw "İki parola aynı değil. Hiçbir dosya oluşturulmadı; komutu yeniden çalıştırın." }
}
$pw = Get-DuzMetin $Parola
$basarili = $false
$eskiKodlama = $OutputEncoding
try {
    if ($pw.Length -lt 20 -or $pw -notmatch '^[\x21-\x7E]+$') {
        throw "Parola kuralı sağlanmadı (en az 20 karakter, boşluksuz yazdırılabilir ASCII). Hiçbir dosya oluşturulmadı."
    }
    $OutputEncoding = [System.Text.Encoding]::ASCII

    Write-Host "`n=== nihai-kume.7z oluşturuluyor (AES-256, başlık şifreli) ===" -ForegroundColor Cyan
    Push-Location $Hazirlik
    try {
        $pw | & $SevenZip a -t7z -mx=9 -mhe=on -p -bd $Arsiv "nihai-kume"
        if ($LASTEXITCODE -ne 0) { throw "7-Zip arşiv oluşturma hatası ($LASTEXITCODE)" }
    } finally { Pop-Location }

    Write-Host "=== Parolasız açma denemesi reddedilmeli (başlık şifrelemesi denetimi) ===" -ForegroundColor Cyan
    "" | & $SevenZip l -bso1 -bse1 -bsp0 $Arsiv | Out-Null
    if ($LASTEXITCODE -eq 0) { throw "Arşiv parolasız listelenebildi: başlık şifrelemesi yok." }

    Write-Host "=== Arşiv aynı parolayla açılarak doğrulanıyor ===" -ForegroundColor Cyan
    $pw | & $SevenZip x -bd "-o$Acilan" $Arsiv
    if ($LASTEXITCODE -ne 0) { throw "7-Zip açma hatası ($LASTEXITCODE)" }
    $pw = $null

    & $Py (Join-Path $PSScriptRoot "muhur_sonrasi.py")
    if ($LASTEXITCODE -ne 0) { throw "Arşiv-manifest doğrulaması başarısız." }
    if (-not (Test-Path $HashDosyasi)) { throw "Hash dosyası oluşmadı." }
    $basarili = $true
} finally {
    $pw = $null
    $OutputEncoding = $eskiKodlama
    if ($Parola) { $Parola.Dispose() }
    if (-not $basarili) {
        if (Test-Path $Arsiv) { Remove-Item -Force $Arsiv }
        if (Test-Path $Acilan) { Remove-Item -Recurse -Force $Acilan }
        Write-Host "`nMÜHÜRLEME TAMAMLANMADI. Doğrulanmamış arşiv silindi; hazırlık klasörü korunuyor. Komutu yeniden çalıştırabilirsiniz." -ForegroundColor Red
    }
}
Write-Host "`nTamam. Arşiv: $Arsiv  |  Depoya eklenecek dosya: paylasim\nihai-kume-hash.json" -ForegroundColor Green
