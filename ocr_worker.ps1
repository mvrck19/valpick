# Persistent Windows WinRT OCR worker for VALPICK Auto-Scan.
# Captures two surgical regions of the primary monitor (DPI-aware):
#   1. Top-left map banner  (x: 0%..26%, y: 8%..22%)
#   2. Bottom-center 5 teammate cards (x: 28%..72%, y: 82%..97%)
# Masks out the VALPICK overlay rectangle and runs Windows.Media.Ocr locally.

$ErrorActionPreference = "SilentlyContinue"

Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Runtime.WindowsRuntime

# Enable DPI awareness so Screen.PrimaryScreen.Bounds uses true physical pixels
Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class ValPickDpi {
    [DllImport("user32.dll")]
    public static extern bool SetProcessDPIAware();
}
"@
[ValPickDpi]::SetProcessDPIAware() | Out-Null

[void][Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
[void][Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Foundation, ContentType = WindowsRuntime]
[void][Windows.Storage.Streams.DataWriter, Windows.Foundation, ContentType = WindowsRuntime]

$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and
    $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]

function Await-WinRT($WinRtTask, $ResultType) {
    $netTask = $asTaskGeneric.MakeGenericMethod($ResultType).Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    return $netTask.Result
}

$ocrEngine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (-not $ocrEngine) {
    [Console]::Out.WriteLine("ERR|NO_OCR_ENGINE")
    [Console]::Out.Flush()
    exit 1
}

function Run-OcrOnBitmap([System.Drawing.Bitmap]$bmp, [double]$scale) {
    $pad = 20
    $upW = [int]($bmp.Width * $scale)
    $upH = [int]($bmp.Height * $scale)
    $upBmp = New-Object System.Drawing.Bitmap(($upW + $pad * 2), ($upH + $pad * 2))
    $upGfx = [System.Drawing.Graphics]::FromImage($upBmp)
    $upGfx.Clear([System.Drawing.Color]::FromArgb(20, 24, 28))
    $upGfx.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $upGfx.DrawImage($bmp, $pad, $pad, $upW, $upH)
    $upGfx.Dispose()

    $ms = New-Object System.IO.MemoryStream
    $upBmp.Save($ms, [System.Drawing.Imaging.ImageFormat]::Bmp)
    $upBmp.Dispose()
    $bytes = $ms.ToArray()
    $ms.Dispose()

    $ras = New-Object Windows.Storage.Streams.InMemoryRandomAccessStream
    $writer = New-Object Windows.Storage.Streams.DataWriter($ras)
    $writer.WriteBytes($bytes)
    Await-WinRT ($writer.StoreAsync()) ([uint32]) | Out-Null
    Await-WinRT ($writer.FlushAsync()) ([bool]) | Out-Null
    $writer.DetachStream() | Out-Null
    $writer.Dispose()
    $ras.Seek(0)

    $decoder = Await-WinRT ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($ras)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $softBmp = Await-WinRT ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $ocrRes = Await-WinRT ($ocrEngine.RecognizeAsync($softBmp)) ([Windows.Media.Ocr.OcrResult])
    $softBmp.Dispose()
    $ras.Dispose()

    $lines = @()
    foreach ($line in $ocrRes.Lines) {
        if ($line.Text) {
            $lines += $line.Text
        }
    }
    return ($lines -join "`t").Replace("`r", " ").Replace("`n", " ")
}

function Capture-Crop([int]$x, [int]$y, [int]$w, [int]$h, [int]$maskX, [int]$maskY, [int]$maskW, [int]$maskH) {
    $bmp = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $gfx = [System.Drawing.Graphics]::FromImage($bmp)
    $gfx.CopyFromScreen($x, $y, 0, 0, $bmp.Size, [System.Drawing.CopyPixelOperation]::SourceCopy)
    if ($maskW -gt 0 -and $maskH -gt 0) {
        $gfx.FillRectangle([System.Drawing.Brushes]::Black, $maskX - $x, $maskY - $y, $maskW, $maskH)
    }
    $gfx.Dispose()
    return $bmp
}

[Console]::Out.WriteLine("READY")
[Console]::Out.Flush()

while ($true) {
    $cmd = [Console]::In.ReadLine()
    if ($null -eq $cmd -or $cmd -eq "QUIT") {
        break
    }

    if ($cmd.StartsWith("TESTFILE ")) {
        # Offline test hook: TESTFILE <image_path>
        try {
            $imgPath = $cmd.Substring(9).Trim()
            $src = [System.Drawing.Bitmap]::FromFile($imgPath)
            $W = $src.Width; $H = $src.Height

            $mapRect = New-Object System.Drawing.Rectangle(0, [int]($H * 0.08), [int]($W * 0.26), [int]($H * 0.14))
            $mapBmp = $src.Clone($mapRect, $src.PixelFormat)
            $mapTxt = Run-OcrOnBitmap $mapBmp 2.0
            $mapBmp.Dispose()

            $teamRect = New-Object System.Drawing.Rectangle([int]($W * 0.28), [int]($H * 0.885), [int]($W * 0.44), [int]($H * 0.065))
            $teamBmp = $src.Clone($teamRect, $src.PixelFormat)
            # Mask out center Card 3 (the local player's own pick: x 46.5%..53.5%)
            $tg = [System.Drawing.Graphics]::FromImage($teamBmp)
            $selfX = [int]($W * 0.465) - $teamRect.X
            $selfW = [int]($W * 0.070)
            $tg.FillRectangle([System.Drawing.Brushes]::Black, $selfX, 0, $selfW, $teamBmp.Height)
            $tg.Dispose()
            $teamTxt = Run-OcrOnBitmap $teamBmp 3.0
            $teamBmp.Dispose()
            $src.Dispose()

            [Console]::Out.WriteLine("OK|" + $mapTxt + "||" + $teamTxt)
            [Console]::Out.Flush()
        }
        catch {
            [Console]::Out.WriteLine("ERR|" + $_.Exception.Message)
            [Console]::Out.Flush()
        }
        continue
    }

    if (-not $cmd.StartsWith("SCAN")) {
        continue
    }

    try {
        $parts = $cmd.Split(" ")
        $maskX = 0; $maskY = 0; $maskW = 0; $maskH = 0
        if ($parts.Length -ge 5) {
            $maskX = [int]$parts[1]
            $maskY = [int]$parts[2]
            $maskW = [int]$parts[3]
            $maskH = [int]$parts[4]
        }

        $bounds = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
        $W = $bounds.Width
        $H = $bounds.Height

        # 1. Top-left map banner (x: 0%..26%, y: 8%..22%)
        $mapBmp = Capture-Crop ($bounds.X) ($bounds.Y + [int]($H * 0.08)) ([int]($W * 0.26)) ([int]($H * 0.14)) $maskX $maskY $maskW $maskH
        $mapTxt = Run-OcrOnBitmap $mapBmp 2.0
        $mapBmp.Dispose()

        # 2. Bottom-center teammate text band (x: 28%..72%, y: 88.5%..95%)
        $teamX = $bounds.X + [int]($W * 0.28)
        $teamBmp = Capture-Crop $teamX ($bounds.Y + [int]($H * 0.885)) ([int]($W * 0.44)) ([int]($H * 0.065)) $maskX $maskY $maskW $maskH
        # Mask out center Card 3 (the local player's own pick: x 46.5%..53.5%)
        $tg = [System.Drawing.Graphics]::FromImage($teamBmp)
        $selfX = ($bounds.X + [int]($W * 0.465)) - $teamX
        $selfW = [int]($W * 0.070)
        $tg.FillRectangle([System.Drawing.Brushes]::Black, $selfX, 0, $selfW, $teamBmp.Height)
        $tg.Dispose()
        $teamTxt = Run-OcrOnBitmap $teamBmp 3.0
        $teamBmp.Dispose()

        [Console]::Out.WriteLine("OK|" + $mapTxt + "||" + $teamTxt)
        [Console]::Out.Flush()
    }
    catch {
        [Console]::Out.WriteLine("ERR|" + $_.Exception.Message)
        [Console]::Out.Flush()
    }
}
