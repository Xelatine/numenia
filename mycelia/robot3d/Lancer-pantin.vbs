Option Explicit

Dim fso, sh, root, pythonw, branch, cmd, arg
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")

root = fso.GetParentFolderName(fso.GetParentFolderName(fso.GetParentFolderName(WScript.ScriptFullName)))
pythonw = root & "\.venv\Scripts\pythonw.exe"
branch = root & "\data\lab\s44\motor\branch_s44.pt"

If Not fso.FileExists(pythonw) Then
  Report "Environnement Python introuvable: " & pythonw
  WScript.Quit 2
End If

If Not fso.FileExists(branch) Then
  Report "Branche motrice S44 introuvable: " & branch
  WScript.Quit 3
End If

sh.CurrentDirectory = root
cmd = Chr(34) & pythonw & Chr(34) & " -m mycelia.robot3d.puppet_app"
For Each arg In WScript.Arguments
  cmd = cmd & " " & Chr(34) & arg & Chr(34)
Next
sh.Run cmd, 0, False
WScript.Quit 0

Sub Report(text)
  If LCase(fso.GetFileName(WScript.FullName)) = "cscript.exe" Then
    WScript.Echo "ERREUR: " & text
  Else
    MsgBox text, 16, "Numenia"
  End If
End Sub
