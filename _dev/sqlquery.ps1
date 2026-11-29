<#
  Reads Otzaria's library catalogue (seforim.db) through the sqlite3.dll that
  ships with the app, so the real book titles can be compared against the
  bookIds this plugin stores. Read-only, and the app must be closed.

  Hebrew does not survive the PowerShell console here, so every result is
  written to a UTF-8 file instead of printed.

  Usage: powershell -File _dev/sqlquery.ps1 -Sql "select ..." -Out _dev/out.txt
#>
param(
    [Parameter(Mandatory = $true)][string]$Sql,
    [string]$DbPath = "$env:APPDATA\otzaria\books\seforim.db",
    [string]$Dll = "$env:LOCALAPPDATA\Programs\Otzaria\sqlite3.dll",
    [string]$Out = "$PSScriptRoot\query-out.txt"
)

$ErrorActionPreference = 'Stop'

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
using System.Text;
using System.Collections.Generic;

public static class Sq {
    [DllImport("SQLITEDLL", EntryPoint = "sqlite3_open_v2", CallingConvention = CallingConvention.Cdecl)]
    static extern int open_v2(byte[] filename, out IntPtr db, int flags, IntPtr vfs);

    [DllImport("SQLITEDLL", EntryPoint = "sqlite3_prepare_v2", CallingConvention = CallingConvention.Cdecl)]
    static extern int prepare_v2(IntPtr db, byte[] sql, int n, out IntPtr stmt, IntPtr tail);

    [DllImport("SQLITEDLL", EntryPoint = "sqlite3_step", CallingConvention = CallingConvention.Cdecl)]
    static extern int step(IntPtr stmt);

    [DllImport("SQLITEDLL", EntryPoint = "sqlite3_column_count", CallingConvention = CallingConvention.Cdecl)]
    static extern int column_count(IntPtr stmt);

    [DllImport("SQLITEDLL", EntryPoint = "sqlite3_column_text", CallingConvention = CallingConvention.Cdecl)]
    static extern IntPtr column_text(IntPtr stmt, int i);

    [DllImport("SQLITEDLL", EntryPoint = "sqlite3_column_name", CallingConvention = CallingConvention.Cdecl)]
    static extern IntPtr column_name(IntPtr stmt, int i);

    [DllImport("SQLITEDLL", EntryPoint = "sqlite3_errmsg", CallingConvention = CallingConvention.Cdecl)]
    static extern IntPtr errmsg(IntPtr db);

    [DllImport("SQLITEDLL", EntryPoint = "sqlite3_finalize", CallingConvention = CallingConvention.Cdecl)]
    static extern int finalize_(IntPtr stmt);

    [DllImport("SQLITEDLL", EntryPoint = "sqlite3_close", CallingConvention = CallingConvention.Cdecl)]
    static extern int close(IntPtr db);

    static byte[] Utf8(string s) {
        byte[] b = Encoding.UTF8.GetBytes(s);
        byte[] z = new byte[b.Length + 1];
        Array.Copy(b, z, b.Length);
        return z;
    }

    static string Str(IntPtr p) {
        if (p == IntPtr.Zero) return "";
        int len = 0;
        while (Marshal.ReadByte(p, len) != 0) len++;
        byte[] b = new byte[len];
        Marshal.Copy(p, b, 0, len);
        return Encoding.UTF8.GetString(b);
    }

    // SQLITE_OPEN_READONLY | SQLITE_OPEN_URI
    public static List<string> Query(string path, string sql) {
        var rows = new List<string>();
        IntPtr db;
        int rc = open_v2(Utf8("file:///" + path.Replace('\\','/') + "?mode=ro"), out db, 0x00000001 | 0x00000040, IntPtr.Zero);
        if (rc != 0) throw new Exception("open failed rc=" + rc + " " + Str(errmsg(db)));

        IntPtr stmt;
        rc = prepare_v2(db, Utf8(sql), -1, out stmt, IntPtr.Zero);
        if (rc != 0) { string m = Str(errmsg(db)); close(db); throw new Exception("prepare failed: " + m); }

        int cols = column_count(stmt);
        var head = new List<string>();
        for (int i = 0; i < cols; i++) head.Add(Str(column_name(stmt, i)));
        rows.Add(string.Join(" | ", head.ToArray()));

        while (step(stmt) == 100) {
            var cells = new List<string>();
            for (int i = 0; i < cols; i++) cells.Add(Str(column_text(stmt, i)));
            rows.Add(string.Join(" | ", cells.ToArray()));
        }
        finalize_(stmt);
        close(db);
        return rows;
    }
}
"@.Replace('SQLITEDLL', $Dll.Replace('\', '\\'))

$rows = [Sq]::Query($DbPath, $Sql)
[IO.File]::WriteAllLines($Out, $rows, (New-Object Text.UTF8Encoding $false))
Write-Host "rows: $($rows.Count - 1) -> $Out"
