' ytdlp-gui.vbs — запуск YouTube Downloader без окна консоли.
' Ищет Python 3 (через py.exe, затем через PATH) и запускает pythonw.
Option Explicit

Dim shell, fso, appDir, py, msg

Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
appDir = fso.GetParentFolderName(WScript.ScriptFullName)

py = FindPython()

If py = "" Then
    MsgBox "Не найден Python 3." & vbCrLf & vbCrLf & _
           "Скачайте и установите Python с https://www.python.org/downloads/windows/" & vbCrLf & _
           "(при установке оставьте галочку «Add python.exe to PATH»).", _
           16, "YouTube Downloader"
    OpenUrl "https://www.python.org/downloads/windows/"
    WScript.Quit 1
End If

If Not HasTkinter(py) Then
    MsgBox "В установленном Python нет модуля tkinter, поэтому окно не открыть." & vbCrLf & vbCrLf & _
           "Переустановите Python с python.org (в стандартном установщике tkinter есть).", _
           16, "YouTube Downloader"
    OpenUrl "https://www.python.org/downloads/windows/"
    WScript.Quit 1
End If

shell.CurrentDirectory = appDir
shell.Run """" & py & """ """ & appDir & "\youtube_downloader.py""", 0, False

' ---------------------------------------------------------------- функции

' Возвращает путь к pythonw.exe или пустую строку.
Function FindPython()
    Dim exe
    FindPython = ""

    exe = QueryPython("py -3")
    If exe = "" Then exe = QueryPython("python")
    If exe = "" Then exe = QueryPython("python3")

    ' последняя попытка: где лежит pythonw.exe
    If exe = "" Then
        exe = QueryWhere("pythonw.exe")
        If exe <> "" And fso.FileExists(exe) Then FindPython = exe
        Exit Function
    End If

    If fso.FileExists(exe) Then FindPython = exe
End Function

' Запускает "<команда> -c print(sys.executable)" и возвращает pythonw.exe.
Function QueryPython(command)
    Dim exec, line, result
    QueryPython = ""
    result = ""
    On Error Resume Next
    Set exec = shell.Exec("cmd /c " & command & " -c ""import sys;print(sys.executable)""")
    If Err.Number <> 0 Then
        Err.Clear
        Exit Function
    End If
    Do While Not exec.StdOut.AtEndOfStream
        line = Trim(exec.StdOut.ReadLine())
        If line <> "" Then result = line
    Loop
    On Error GoTo 0
    If result = "" Then Exit Function
    result = Replace(result, "python.exe", "pythonw.exe")
    result = Replace(result, "python3.exe", "pythonw.exe")
    If fso.FileExists(result) Then QueryPython = result
End Function

' Возвращает результат "where <файл>" (первую строку).
Function QueryWhere(fileName)
    Dim exec, line, result
    QueryWhere = ""
    result = ""
    On Error Resume Next
    Set exec = shell.Exec("cmd /c where " & fileName)
    If Err.Number <> 0 Then
        Err.Clear
        Exit Function
    End If
    Do While Not exec.StdOut.AtEndOfStream
        line = Trim(exec.StdOut.ReadLine())
        If line <> "" And result = "" Then result = line
    Loop
    On Error GoTo 0
    If fso.FileExists(result) Then QueryWhere = result
End Function

' Проверяет, что в этом Python есть tkinter.
Function HasTkinter(pyExe)
    Dim py, code
    py = Replace(Replace(pyExe, "pythonw.exe", "python.exe"), "pythonw3.exe", "python3.exe")
    On Error Resume Next
    code = shell.Run("""" & py & """ -c ""import tkinter""", 0, True)
    If Err.Number <> 0 Then
        Err.Clear
        HasTkinter = False
        Exit Function
    End If
    On Error GoTo 0
    HasTkinter = (code = 0)
End Function

Sub OpenUrl(url)
    On Error Resume Next
    shell.Run url, 1, False
    On Error GoTo 0
End Sub
