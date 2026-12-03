# Capture real Windows Terminal screenshots of the TaskFlow CLI.
#
# Requirements: Windows 10/11 with Windows Terminal (`wt.exe`) and an
# interactive desktop session. Run from the project root:
#
#   powershell -ExecutionPolicy Bypass -File scripts/capture_cli_screenshots.ps1
#
# The script drives the real application with piped keystrokes, keeps stdin
# open so the menu stays on screen, and captures the full-screen terminal.
# It is intentionally Windows-only; the PNGs it produces are committed to
# docs/screenshots/.

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public class TaskFlowCapture {
    public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc callback, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr hWnd, StringBuilder text, int count);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT rect);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int command);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr hWnd, IntPtr after, int x, int y, int cx, int cy, uint flags);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left; public int Top; public int Right; public int Bottom; }

    public static IntPtr LargestTerminal() {
        IntPtr best = IntPtr.Zero;
        int bestArea = 0;
        EnumWindows((hWnd, lParam) => {
            var name = new StringBuilder(256);
            GetClassName(hWnd, name, 256);
            if (IsWindowVisible(hWnd) && name.ToString() == "CASCADIA_HOSTING_WINDOW_CLASS") {
                RECT rect;
                GetWindowRect(hWnd, out rect);
                int area = (rect.Right - rect.Left) * (rect.Bottom - rect.Top);
                if (area > bestArea) { bestArea = area; best = hWnd; }
            }
            return true;
        }, IntPtr.Zero);
        return best;
    }
}
"@

$root = Split-Path $PSScriptRoot -Parent
$screenshots = Join-Path $root 'docs\screenshots'
$jobs = @(
    @{ File = 'cli_tasks.png'; Answers = @('3', 'SQL') },
    @{ File = 'cli_focus_today.png'; Answers = @('9') },
    @{ File = 'cli_task_details.png'; Answers = @('5', 'T-0007') },
    @{ File = 'cli_analytics.png'; Answers = @('10') },
    @{ File = 'cli_charts.png'; Answers = @('11') }
)
$topmost = [IntPtr](-1)

foreach ($job in $jobs) {
    Get-Process | Where-Object { $_.ProcessName -match 'WindowsTerminal' } |
        Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 1

    # Feed the answers, then keep the pipe open so the menu stays on screen.
    $echoes = ($job.Answers | ForEach-Object { "echo $_" }) -join ' & '
    $driver = Join-Path $env:TEMP ($job.File + '.bat')
    @(
        '@echo off'
        'title TaskFlow CLI'
        "cd /d `"$root`""
        'mode con cols=132 lines=56'
        "($echoes & ping -n 90 127.0.0.1 >nul) | python app.py"
    ) | Set-Content $driver -Encoding ascii

    Start-Process wt.exe -ArgumentList @('-F', 'cmd', '/k', "`"$driver`"") | Out-Null
    Start-Sleep -Seconds 15

    $handle = [TaskFlowCapture]::LargestTerminal()
    if ($handle -eq [IntPtr]::Zero) { throw "No Windows Terminal window found for $($job.File)" }

    $rect = New-Object TaskFlowCapture+RECT
    [TaskFlowCapture]::GetWindowRect($handle, [ref]$rect) | Out-Null
    if (($rect.Right - $rect.Left) -lt 600) {
        [TaskFlowCapture]::ShowWindow($handle, 9) | Out-Null
        Start-Sleep -Seconds 3
        [TaskFlowCapture]::GetWindowRect($handle, [ref]$rect) | Out-Null
    }

    [TaskFlowCapture]::SetForegroundWindow($handle) | Out-Null
    [TaskFlowCapture]::SetWindowPos($handle, $topmost, 0, 0, 0, 0, 0x0003) | Out-Null
    try {
        $shell = New-Object -ComObject WScript.Shell
        $shell.AppActivate('TaskFlow CLI') | Out-Null
    } catch { }
    Start-Sleep -Seconds 3

    [TaskFlowCapture]::GetWindowRect($handle, [ref]$rect) | Out-Null
    $width = $rect.Right - $rect.Left
    $height = $rect.Bottom - $rect.Top
    if ($width -lt 600) { throw "Terminal window too small for $($job.File): ${width}x${height}" }

    $bitmap = New-Object System.Drawing.Bitmap $width, $height
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    $graphics.CopyFromScreen($rect.Left, $rect.Top, 0, 0, $bitmap.Size)
    $graphics.Dispose()

    $target = Join-Path $screenshots $job.File
    $bitmap.Save($target, [System.Drawing.Imaging.ImageFormat]::Png)
    $bitmap.Dispose()
    Write-Output "saved $target (${width}x${height})"

    Get-Process | Where-Object { $_.ProcessName -match 'WindowsTerminal' } |
        Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 1
}
