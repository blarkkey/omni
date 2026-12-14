param(
  [Parameter(Mandatory = $true)][string]$Jobs,
  [Parameter(Mandatory = $true)][string]$OutDir
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

Add-Type -TypeDefinition @'
using System;
using System.Drawing;
using System.Runtime.InteropServices;

public class OmniIconExtractor
{
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    private struct SHFILEINFO
    {
        public IntPtr hIcon;
        public int iIcon;
        public uint dwAttributes;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 260)] public string szDisplayName;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 80)] public string szTypeName;
    }

    [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
    private static extern IntPtr SHGetFileInfo(string pszPath, uint dwFileAttributes, ref SHFILEINFO psfi, uint cbFileInfo, uint uFlags);

    [DllImport("shell32.dll")]
    private static extern int SHGetImageList(int iImageList, ref Guid riid, out IntPtr ppv);

    [DllImport("comctl32.dll")]
    private static extern IntPtr ImageList_GetIcon(IntPtr himl, int i, uint flags);

    [DllImport("user32.dll")]
    private static extern bool DestroyIcon(IntPtr hIcon);

    public static string Extract(string path, string outPath)
    {
        var info = new SHFILEINFO();
        SHGetFileInfo(path, 0, ref info, (uint)Marshal.SizeOf(info), 0x4000);

        Guid iid = new Guid("46EB5926-582E-4017-9FDF-E8998DAA0950");
        IntPtr himl;
        int hr = SHGetImageList(4, ref iid, out himl);

        if (hr == 0 && himl != IntPtr.Zero)
        {
            IntPtr hIcon = ImageList_GetIcon(himl, info.iIcon, 0);
            if (hIcon != IntPtr.Zero)
            {
                string size;
                using (var icon = Icon.FromHandle(hIcon))
                using (var bmp = icon.ToBitmap())
                {
                    bmp.Save(outPath, System.Drawing.Imaging.ImageFormat.Png);
                    size = bmp.Width + "x" + bmp.Height;
                }
                DestroyIcon(hIcon);
                return size;
            }
        }

        using (var icon = Icon.ExtractAssociatedIcon(path))
        {
            if (icon == null) return "no icon";
            using (var bmp = icon.ToBitmap())
            {
                bmp.Save(outPath, System.Drawing.Imaging.ImageFormat.Png);
                return bmp.Width + "x" + bmp.Height;
            }
        }
    }
}
'@ -ReferencedAssemblies System.Drawing

$jobsList = Get-Content -LiteralPath $Jobs -Raw -Encoding UTF8 | ConvertFrom-Json
if ($null -eq $jobsList) { $jobsList = @() }
if ($jobsList -isnot [System.Array]) { $jobsList = @($jobsList) }

$results = New-Object System.Collections.ArrayList

foreach ($job in $jobsList) {
    $id = [string]$job.id
    $source = [string]$job.path
    $target = [string]$job.target
    if ([string]::IsNullOrWhiteSpace($target)) {
        $target = Join-Path $OutDir ($id + '.png')
    }
    try {
        if (-not (Test-Path -LiteralPath $source)) {
            [void]$results.Add([pscustomobject]@{ id = $id; ok = $false; error = 'source introuvable'; bytes = 0 })
            continue
        }
        $folder = Split-Path -Parent $target
        if (-not (Test-Path -LiteralPath $folder)) {
            New-Item -ItemType Directory -Force -Path $folder | Out-Null
        }
        $tmp = $target + '.tmp.png'
        if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Force }
        $dimensions = [OmniIconExtractor]::Extract($source, $tmp)
        if (-not (Test-Path -LiteralPath $tmp)) {
            [void]$results.Add([pscustomobject]@{ id = $id; ok = $false; error = 'aucune icone produite'; bytes = 0 })
            continue
        }
        $bytes = (Get-Item -LiteralPath $tmp).Length
        if ($bytes -lt 64) {
            Remove-Item -LiteralPath $tmp -Force
            [void]$results.Add([pscustomobject]@{ id = $id; ok = $false; error = 'icone vide'; bytes = 0 })
            continue
        }
        Move-Item -LiteralPath $tmp -Destination $target -Force
        [void]$results.Add([pscustomobject]@{ id = $id; ok = $true; size = $dimensions; bytes = $bytes; path = $target })
    }
    catch {
        [void]$results.Add([pscustomobject]@{ id = $id; ok = $false; error = $_.Exception.Message; bytes = 0 })
    }
}

$json = ConvertTo-Json -InputObject @($results) -Compress -Depth 4
[System.IO.File]::WriteAllText(($Jobs + '.result.json'), $json, (New-Object System.Text.UTF8Encoding($false)))
