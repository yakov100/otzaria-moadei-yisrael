<#
  Minimal read-only SQLite access through the sqlite3.dll that ships with
  Otzaria, so the library catalogue (seforim.db) can be queried without
  installing anything. Dot-source this file to get [Sq]::Query().

  There is no sqlite3.exe on this machine and no Python or Node, so P/Invoke
  against the app's own DLL is the shortest path to the real book titles.
  Close Otzaria before querying.
#>

$script:SqliteDll = "$env:LOCALAPPDATA\Programs\Otzaria\sqlite3.dll"
$script:SeforimDb = "$env:APPDATA\otzaria\books\seforim.db"

if (-not ('Sq' -as [type])) {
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

    static IntPtr Open(string path) {
        IntPtr db;
        // SQLITE_OPEN_READONLY | SQLITE_OPEN_URI
        int rc = open_v2(Utf8("file:///" + path.Replace('\\', '/') + "?mode=ro"), out db, 0x01 | 0x40, IntPtr.Zero);
        if (rc != 0) throw new Exception("open failed rc=" + rc + " " + Str(errmsg(db)));
        return db;
    }

    /// <summary>Rows as lists of cell strings; the header row is not included.</summary>
    public static List<List<string>> Rows(string path, string sql) {
        IntPtr db = Open(path);
        IntPtr stmt;
        int rc = prepare_v2(db, Utf8(sql), -1, out stmt, IntPtr.Zero);
        if (rc != 0) { string m = Str(errmsg(db)); close(db); throw new Exception("prepare failed: " + m + " | " + sql); }

        int cols = column_count(stmt);
        var rows = new List<List<string>>();
        while (step(stmt) == 100) {
            var cells = new List<string>();
            for (int i = 0; i < cols; i++) cells.Add(Str(column_text(stmt, i)));
            rows.Add(cells);
        }
        finalize_(stmt);
        close(db);
        return rows;
    }

    /// <summary>Same, flattened to " | " joined lines with a header line first.</summary>
    public static List<string> Query(string path, string sql) {
        IntPtr db = Open(path);
        IntPtr stmt;
        int rc = prepare_v2(db, Utf8(sql), -1, out stmt, IntPtr.Zero);
        if (rc != 0) { string m = Str(errmsg(db)); close(db); throw new Exception("prepare failed: " + m); }

        int cols = column_count(stmt);
        var head = new List<string>();
        for (int i = 0; i < cols; i++) head.Add(Str(column_name(stmt, i)));
        var lines = new List<string>();
        lines.Add(string.Join(" | ", head.ToArray()));
        while (step(stmt) == 100) {
            var cells = new List<string>();
            for (int i = 0; i < cols; i++) cells.Add(Str(column_text(stmt, i)));
            lines.Add(string.Join(" | ", cells.ToArray()));
        }
        finalize_(stmt);
        close(db);
        return lines;
    }
}
"@.Replace('SQLITEDLL', $script:SqliteDll.Replace('\', '\\'))
}

function Write-Utf8Lines([string]$Path, $Lines) {
    [IO.File]::WriteAllLines($Path, [string[]]$Lines, (New-Object Text.UTF8Encoding $false))
}
