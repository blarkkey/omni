' OMNI — lance la fenêtre native (WebView2) ou, à défaut, le serveur Python.
Option Explicit

Dim fso, shell, baseDir, exePath, appPath, command, style
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

baseDir = fso.GetParentFolderName(WScript.ScriptFullName)
exePath = fso.BuildPath(baseDir, "OMNI.exe")
appPath = fso.BuildPath(baseDir, "app.py")

If Not fso.FileExists(appPath) Then
  MsgBox "Le fichier app.py est introuvable dans : " & baseDir, vbCritical, "OMNI"
  WScript.Quit 1
End If

shell.CurrentDirectory = baseDir

If fso.FileExists(exePath) Then
  command = """" & exePath & """"
  style = 1
Else
  command = """pythonw.exe"" """ & appPath & """"
  style = 0
End If

On Error Resume Next
shell.Run command, style, False
If Err.Number <> 0 Then
  MsgBox "Impossible de démarrer OMNI." & vbCrLf & vbCrLf & _
         "Vérifie que OMNI.exe est présent, ou que Python est installé et accessible dans le PATH." & vbCrLf & _
         "Détail : " & Err.Description, vbCritical, "OMNI"
  WScript.Quit 1
End If
On Error GoTo 0
