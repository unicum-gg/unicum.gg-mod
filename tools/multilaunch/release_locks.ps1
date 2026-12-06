<#
    Release the two WGC locks that stop a second World of Tanks client from
    starting, from OUTSIDE the game process.

    WHY THIS IS NOT A MOD. The locks are named mutants created by
    `win64/wgc_api.dll`, which is loaded INTO `WorldOfTanks.exe`, so the
    process that holds them is the one a mod runs in. Measured on 2026-12-06,
    client 2.4.2.1: each lock had exactly one handle open on it besides the
    measurement's own, and it belonged to the game; `wgc.exe` and its five
    renderer hosts held neither, and neither handle is protected from close.
    One CloseHandle each, from inside, would have been the whole job.

    It cannot be done from inside. The client's Python 2.7 ships no ctypes
    (`No module named _ctypes`) and no win32api, so a mod cannot call a single
    Win32 entry point in its own process. What it does have is `subprocess`,
    and a spawned child reaches the lock by name -- measured in the client the
    same day. So the work has to happen out here, with the same
    PROCESS_DUP_HANDLE right the external tools use, and a mod can at most
    spawn this.

    WHAT IT DOES. Enumerates the system handle table, keeps the mutant handles
    belonging to each WorldOfTanks.exe, names them by duplicating them in
    (a copy, the source keeps its own), and -- only with -Release -- closes
    the matching ones in the game with DUPLICATE_CLOSE_SOURCE. Every handle it
    duplicates for itself, it closes.

    Without -Release it changes nothing and only reports, which is the default
    on purpose.

    -Launch starts another client afterwards. The client takes no arguments at
    all (measured: its command line is the bare executable), so there is no
    credential to reproduce; WGC must be running, as it is what the client
    authenticates through. BE AWARE that a second client signing in on the
    same account makes the server drop the first session.

    Needs no elevation: both processes belong to the same user. It does need
    the game to be running, since a lock nobody holds is already released.
#>
[CmdletBinding()]
param(
    [switch]$Release,
    [switch]$Launch,
    [string]$GameDir = 'C:/Games/World_of_Tanks_EU'
)

$ErrorActionPreference = 'Stop'

$source = @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;

public static class Multilaunch
{
    [StructLayout(LayoutKind.Sequential)]
    struct UnicodeString
    {
        public ushort Length;
        public ushort MaximumLength;
        public IntPtr Buffer;
    }

    // SYSTEM_HANDLE_TABLE_ENTRY_INFO_EX. Object comes back zero unless the
    // caller is elevated, which is why nothing here matches on it.
    [StructLayout(LayoutKind.Sequential)]
    struct HandleEntry
    {
        public IntPtr Object;
        public IntPtr UniqueProcessId;
        public IntPtr HandleValue;
        public uint GrantedAccess;
        public ushort CreatorBackTraceIndex;
        public ushort ObjectTypeIndex;
        public uint HandleAttributes;
        public uint Reserved;
    }

    [DllImport("ntdll.dll")]
    static extern int NtQuerySystemInformation(int cls, IntPtr buffer, int length, out int needed);

    [DllImport("ntdll.dll")]
    static extern int NtQueryObject(IntPtr handle, int cls, IntPtr buffer, int length, out int needed);

    [DllImport("kernel32.dll", SetLastError = true)]
    static extern IntPtr OpenProcess(uint access, bool inherit, int pid);

    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool DuplicateHandle(IntPtr sourceProcess, IntPtr sourceHandle,
        IntPtr targetProcess, out IntPtr targetHandle, uint access, bool inherit, uint options);

    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool CloseHandle(IntPtr handle);

    [DllImport("kernel32.dll")]
    static extern IntPtr GetCurrentProcess();

    [DllImport("kernel32.dll", SetLastError = true)]
    static extern int GetCurrentProcessId();

    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    static extern IntPtr CreateMutexW(IntPtr attributes, bool owner, string name);

    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    static extern IntPtr OpenMutexW(uint access, bool inherit, string name);

    const int SystemExtendedHandleInformation = 0x40;
    const int ObjectNameInformation = 1;
    const int StatusWrongLength = unchecked((int)0xC0000004);

    const uint ProcessDupHandle = 0x0040;
    const uint ProcessQueryInformation = 0x0400;
    const uint DuplicateCloseSource = 0x0001;
    const uint DuplicateSameAccess = 0x0002;
    const uint Synchronize = 0x00100000;

    static readonly string[] Wanted = { "wgc_game_mtx_", "wgc_running_games_mtx" };

    static HandleEntry[] Table()
    {
        int size = 1 << 22;
        while (true)
        {
            IntPtr buffer = Marshal.AllocHGlobal(size);
            try
            {
                int needed;
                int status = NtQuerySystemInformation(SystemExtendedHandleInformation, buffer, size, out needed);
                if (status == StatusWrongLength)
                {
                    size = size * 2;
                    continue;
                }
                if (status != 0)
                    throw new Exception("NtQuerySystemInformation: 0x" + status.ToString("X8"));
                long count = Marshal.ReadIntPtr(buffer).ToInt64();
                int stride = Marshal.SizeOf(typeof(HandleEntry));
                long first = buffer.ToInt64() + IntPtr.Size * 2;
                HandleEntry[] entries = new HandleEntry[count];
                for (long i = 0; i < count; i++)
                    entries[i] = (HandleEntry)Marshal.PtrToStructure(
                        new IntPtr(first + i * stride), typeof(HandleEntry));
                return entries;
            }
            finally
            {
                Marshal.FreeHGlobal(buffer);
            }
        }
    }

    // Learned, never hardcoded: the type index is not stable across Windows
    // builds, so a mutex made here is used to read it off the live table.
    static int MutantTypeIndex(HandleEntry[] entries)
    {
        IntPtr mine = CreateMutexW(IntPtr.Zero, false, null);
        if (mine == IntPtr.Zero)
            throw new Exception("CreateMutex failed: " + Marshal.GetLastWin32Error());
        try
        {
            HandleEntry[] now = Table();
            int me = GetCurrentProcessId();
            foreach (HandleEntry entry in now)
                if (entry.UniqueProcessId.ToInt64() == me && entry.HandleValue == mine)
                    return entry.ObjectTypeIndex;
            throw new Exception("could not find our own mutex in the handle table");
        }
        finally
        {
            CloseHandle(mine);
        }
    }

    static string NameOf(IntPtr handle)
    {
        int size = 2048;
        IntPtr buffer = Marshal.AllocHGlobal(size);
        try
        {
            int needed;
            if (NtQueryObject(handle, ObjectNameInformation, buffer, size, out needed) != 0)
                return null;
            UnicodeString text = (UnicodeString)Marshal.PtrToStructure(buffer, typeof(UnicodeString));
            if (text.Buffer == IntPtr.Zero || text.Length == 0)
                return "";
            return Marshal.PtrToStringUni(text.Buffer, text.Length / 2);
        }
        finally
        {
            Marshal.FreeHGlobal(buffer);
        }
    }

    static bool IsWanted(string leaf)
    {
        foreach (string want in Wanted)
            if (leaf.StartsWith(want, StringComparison.Ordinal))
                return true;
        return false;
    }

    /// <summary>Report, and with release true close, the locks each pid holds.</summary>
    public static List<string> Run(int[] pids, bool release)
    {
        List<string> said = new List<string>();
        HandleEntry[] entries = Table();
        int mutant = MutantTypeIndex(entries);
        said.Add("handle table: " + entries.Length + " handles, Mutant type index " + mutant);

        foreach (int pid in pids)
        {
            List<IntPtr> candidates = new List<IntPtr>();
            foreach (HandleEntry entry in entries)
                if (entry.UniqueProcessId.ToInt64() == pid && entry.ObjectTypeIndex == mutant)
                    candidates.Add(entry.HandleValue);

            IntPtr target = OpenProcess(ProcessDupHandle | ProcessQueryInformation, false, pid);
            if (target == IntPtr.Zero)
            {
                said.Add("pid " + pid + ": cannot open (error " + Marshal.GetLastWin32Error() + ")");
                continue;
            }
            try
            {
                said.Add("pid " + pid + ": " + candidates.Count + " mutant handles to look at");
                IntPtr me = GetCurrentProcess();
                foreach (IntPtr value in candidates)
                {
                    IntPtr copy;
                    // A plain copy first: the source keeps its handle, so naming
                    // one is free of consequence even when nothing is released.
                    if (!DuplicateHandle(target, value, me, out copy, 0, false, DuplicateSameAccess))
                        continue;
                    string name;
                    try
                    {
                        name = NameOf(copy);
                    }
                    finally
                    {
                        CloseHandle(copy);
                    }
                    if (string.IsNullOrEmpty(name))
                        continue;
                    int cut = name.LastIndexOf('\\');
                    string leaf = cut < 0 ? name : name.Substring(cut + 1);
                    if (!IsWanted(leaf))
                        continue;
                    if (!release)
                    {
                        said.Add("  holds " + leaf + " as handle 0x" + value.ToInt64().ToString("X")
                                 + " (not released: pass -Release)");
                        continue;
                    }
                    IntPtr closing;
                    if (DuplicateHandle(target, value, me, out closing, 0, false,
                                        DuplicateCloseSource | DuplicateSameAccess))
                    {
                        CloseHandle(closing);
                        said.Add("  RELEASED " + leaf + " (was handle 0x" + value.ToInt64().ToString("X") + ")");
                    }
                    else
                    {
                        said.Add("  failed to release " + leaf + ": error " + Marshal.GetLastWin32Error());
                    }
                }
            }
            finally
            {
                CloseHandle(target);
            }
        }
        return said;
    }

    /// <summary>Whether a named lock still exists, asked by name.</summary>
    public static string Check(string name)
    {
        IntPtr handle = OpenMutexW(Synchronize, false, name);
        if (handle == IntPtr.Zero)
            return name + ": GONE (error " + Marshal.GetLastWin32Error() + ")";
        CloseHandle(handle);
        return name + ": still there";
    }
}
'@

if (-not ('Multilaunch' -as [type])) {
    Add-Type -TypeDefinition $source -Language CSharp
}

$clients = @(Get-Process -Name 'WorldOfTanks' -ErrorAction SilentlyContinue)
if ($clients.Count -eq 0) {
    Write-Output 'no WorldOfTanks.exe running; there is no lock to release'
    exit 1
}
Write-Output ("clients running: " + (($clients | ForEach-Object { $_.Id }) -join ', '))

# Named before anything is touched, so the after-state can be compared to it.
$names = @('wgc_running_games_mtx')
foreach ($name in $names) { Write-Output ("before: " + [Multilaunch]::Check($name)) }

[Multilaunch]::Run(($clients | ForEach-Object { $_.Id }), $Release.IsPresent) |
    ForEach-Object { Write-Output $_ }

foreach ($name in $names) { Write-Output ("after : " + [Multilaunch]::Check($name)) }

if ($Launch) {
    if (-not $Release) {
        Write-Output 'refusing to launch: without -Release the locks are still held'
        exit 1
    }
    $exe = Join-Path $GameDir 'win64/WorldOfTanks.exe'
    if (-not (Test-Path $exe)) {
        Write-Output ("no client at " + $exe)
        exit 1
    }
    Write-Output ("launching " + $exe)
    Start-Process -FilePath $exe -WorkingDirectory $GameDir
}
