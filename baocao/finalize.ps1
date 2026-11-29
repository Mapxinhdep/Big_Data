# Mo bao cao bang Microsoft Word that, cap nhat muc luc + danh muc hinh/bang + so thu tu, luu lai va xuat PDF.
#   powershell -ExecutionPolicy Bypass -File baocao\finalize.ps1 -Docx <duong dan .docx> -Pdf <duong dan .pdf>
# Luu y: ProgID "Word.Application" tren may nay tro toi WPS Office, nen script tu khoi dong WINWORD.EXE
# roi gan vao tien trinh do thay vi dung New-Object -ComObject.
param(
    [Parameter(Mandatory = $true)][string]$Docx,
    [string]$Pdf = ""
)
$ErrorActionPreference = "Stop"
$Docx = (Resolve-Path $Docx).Path

$exe = @(
    "C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE",
    "C:\Program Files (x86)\Microsoft Office\root\Office16\WINWORD.EXE"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $exe) { throw "Khong tim thay Microsoft Word (WINWORD.EXE)." }

$started = $false
if (@(Get-Process WINWORD -ErrorAction SilentlyContinue).Count -eq 0) {
    Start-Process $exe -ArgumentList "/automation", "/q" -WindowStyle Minimized | Out-Null
    $started = $true
}
$word = $null
foreach ($i in 1..20) {
    Start-Sleep -Seconds 1
    try { $word = [Runtime.InteropServices.Marshal]::GetActiveObject("Word.Application") } catch { $word = $null }
    if ($word -and $word.Name -eq "Microsoft Word") { break }
    $word = $null
}
if (-not $word) { throw "Khong gan duoc vao Microsoft Word." }

$oldAlerts = $word.DisplayAlerts
$word.DisplayAlerts = 0
try {
    # Open(FileName, ConfirmConversions, ReadOnly, AddToRecentFiles)
    $doc = $word.Documents.Open($Docx, $false, $false, $false)
    foreach ($pass in 1..2) {
        # 2 luot: so trang thay doi sau khi muc luc duoc dien day du
        $doc.Fields.Update() | Out-Null
        foreach ($t in $doc.TablesOfContents) { $t.Update() }
        foreach ($t in $doc.TablesOfFigures) { $t.Update() }
        $doc.Repaginate()
    }
    $pages = $doc.ComputeStatistics(2)   # wdStatisticPages
    $tocs = $doc.TablesOfContents.Count
    $doc.Save()
    if ($Pdf) {
        $Pdf = [System.IO.Path]::GetFullPath($Pdf)
        $doc.ExportAsFixedFormat($Pdf, 17)   # wdExportFormatPDF
    }
    $doc.Close([ref]0)
    $doc = $null
    "OK: $pages trang; muc luc=$tocs"
} catch {
    try { if ($doc) { $doc.Close([ref]0) } } catch {}
    throw
} finally {
    # Word do script mo: thoat luon khi van tat hop thoai (neu bat lai, Word co the hoi luu Normal.dotm o che do an va treo).
    if ($started) { $word.Quit([ref]0) } else { $word.DisplayAlerts = $oldAlerts }
}
