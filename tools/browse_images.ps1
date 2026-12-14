param(
  [Parameter(Mandatory = $true)][string]$OutFile
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

$dialog = New-Object System.Windows.Forms.OpenFileDialog
$dialog.Title = "Choisir des photos de fond"
$dialog.Filter = "Images (*.jpg;*.jpeg;*.png;*.webp;*.gif;*.bmp)|*.jpg;*.jpeg;*.png;*.webp;*.gif;*.bmp|Tous les fichiers (*.*)|*.*"
$dialog.CheckFileExists = $true
$dialog.Multiselect = $true
$dialog.RestoreDirectory = $true

$owner = New-Object System.Windows.Forms.Form
$owner.Text = "OMNI"
$owner.TopMost = $true
$owner.ShowInTaskbar = $false
$owner.FormBorderStyle = [System.Windows.Forms.FormBorderStyle]::None
$owner.StartPosition = [System.Windows.Forms.FormStartPosition]::Manual
$owner.Size = New-Object System.Drawing.Size(1, 1)
$owner.Location = New-Object System.Drawing.Point(-32000, -32000)
$owner.Show()

try {
  $result = $dialog.ShowDialog($owner)
  $values = @()
  if ($result -eq [System.Windows.Forms.DialogResult]::OK) {
    $values = $dialog.FileNames
  }
  [System.IO.File]::WriteAllLines($OutFile, $values, (New-Object System.Text.UTF8Encoding($false)))
}
finally {
  $owner.Close()
  $owner.Dispose()
  $dialog.Dispose()
}
