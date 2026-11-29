# 释放项目目录锁 —— 排查 "文件夹正在使用 / 操作无法完成" 用
#
#   powershell -ExecutionPolicy Bypass -File scripts\release-dir-lock.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\release-dir-lock.ps1 -Target D:\Code
#
# 为什么需要它：
#   进程只要把某个目录设成"当前工作目录(CWD)"，就会持有该目录的句柄，
#   该目录在进程存活期间就删不掉、改不了名。Windows 上最常见的元凶是
#   mysqld.exe —— 旧版 scripts/start-dev.ps1 用 Start-Process 拉起它，
#   子进程继承了调用方的 CWD，于是 mysqld 的工作目录变成了项目根目录。
#
# 这个脚本做什么：
#   1. 扫描当前用户可见的进程，找出 CWD 落在目标目录下的进程
#      （读 PEB 的 RTL_USER_PROCESS_PARAMETERS.CurrentDirectory）。
#   2. 把这些进程列出来；-Stop 时结束它们，从而释放目录句柄。
#   3. 最后做一次重命名测试，验证锁确实已经松开。

[CmdletBinding()]
param(
    # 要检查/释放的目录，默认本仓库根目录
    [string]$Target = '',
    # 结束占用进程（确认无用后再用）
    [switch]$Stop,
    # 只看，不结束任何进程
    [switch]$WhatIfOnly
)

$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
if (-not $Target) { $Target = $root }
$Target = (Resolve-Path $Target).Path.TrimEnd('\')

function Write-Step($message) { Write-Host "[lock] $message" -ForegroundColor Cyan }

if (-not ('Purin.CwdProbe' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;

namespace Purin {
    public class CwdEntry { public int PID; public string Name; public string Cwd; }

    public static class CwdProbe {
        [StructLayout(LayoutKind.Sequential)]
        struct PBI {
            public IntPtr ExitStatus; public IntPtr PebBaseAddress; public IntPtr AffinityMask;
            public IntPtr BasePriority; public IntPtr UniqueProcessId; public IntPtr InheritedFromUniqueProcessId;
        }
        [DllImport("ntdll.dll")] static extern int NtQueryInformationProcess(IntPtr h, int c, ref PBI i, int l, out int r);
        [DllImport("kernel32.dll", SetLastError=true)] static extern IntPtr OpenProcess(uint a, bool inh, int pid);
        [DllImport("kernel32.dll", SetLastError=true)] static extern bool ReadProcessMemory(IntPtr h, IntPtr a, byte[] b, int s, out IntPtr r);
        [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);

        public static CwdEntry[] GetAll() {
            var list = new List<CwdEntry>();
            foreach (var p in System.Diagnostics.Process.GetProcesses()) {
                try {
                    int pid = p.Id; string name = p.ProcessName;
                    IntPtr h = OpenProcess(0x0400 | 0x0010, false, pid);
                    if (h == IntPtr.Zero) continue;
                    try {
                        var pbi = new PBI(); int rl;
                        if (NtQueryInformationProcess(h, 0, ref pbi, Marshal.SizeOf(pbi), out rl) != 0) continue;
                        if (pbi.PebBaseAddress == IntPtr.Zero) continue;
                        byte[] b8 = new byte[8]; IntPtr rd;
                        if (!ReadProcessMemory(h, IntPtr.Add(pbi.PebBaseAddress, 0x20), b8, 8, out rd)) continue;
                        IntPtr pp = new IntPtr(BitConverter.ToInt64(b8, 0));
                        if (pp == IntPtr.Zero) continue;
                        byte[] cd = new byte[16];
                        // RTL_USER_PROCESS_PARAMETERS.CurrentDirectory 在 x64 上偏移 0x38
                        // (UNICODE_STRING: Length/MaximumLength/Buffer, 共 16 字节)
                        // 注意：曾经写成 0x3c，会读到下一个字段导致永远扫不出结果。
                        if (!ReadProcessMemory(h, IntPtr.Add(pp, 0x38), cd, 16, out rd)) continue;
                        ushort len = BitConverter.ToUInt16(cd, 0);
                        long bp = BitConverter.ToInt64(cd, 8);
                        if (len == 0 || bp == 0) continue;
                        byte[] s = new byte[len];
                        if (!ReadProcessMemory(h, new IntPtr(bp), s, len, out rd)) continue;
                        list.Add(new CwdEntry { PID = pid, Name = name, Cwd = Encoding.Unicode.GetString(s) });
                    } finally { CloseHandle(h); }
                } catch {} finally { try { p.Dispose(); } catch {} }
            }
            return list.ToArray();
        }
    }
}
'@
}

Write-Step "目标目录：$Target"

$entries = [Purin.CwdProbe]::GetAll()
$prefix = $Target.TrimEnd('\') + '\'
$holders = @($entries | Where-Object {
    $_.Cwd -and (
        $_.Cwd.TrimEnd('\').Equals($Target, [StringComparison]::OrdinalIgnoreCase) -or
        $_.Cwd.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)
    )
})

if ($holders.Count -eq 0) {
    Write-Step '没有进程把该目录设为当前工作目录，锁应该已经解除'
}
else {
    Write-Host ''
    Write-Host 'PID      进程名                当前工作目录' -ForegroundColor Yellow
    Write-Host '------  --------------------  ------------------------------'
    foreach ($h in ($holders | Sort-Object PID)) {
        Write-Host ("{0,-7} {1,-20} {2}" -f $h.PID, $h.Name, $h.Cwd)
    }
    Write-Host ''

    if ($Stop -and -not $WhatIfOnly) {
        foreach ($h in $holders) {
            # 不要把自己也杀了（当前 shell 的 CWD 可能就是目标目录）
            if ($h.PID -eq $PID) { continue }
            Write-Step "结束 PID $($h.PID) ($($h.Name))"
            taskkill /PID $h.PID /T /F 2>&1 | Out-Null
        }
        Start-Sleep -Seconds 1
    }
    else {
        Write-Step '加 -Stop 参数可结束上面这些进程以释放锁'
    }
}

# --- 验证：重命名再改回来 -----------------------------------------------
$probe = "$Target.__locktest__"
try {
    Rename-Item -LiteralPath $Target -NewName (Split-Path -Leaf $probe) -ErrorAction Stop
    Rename-Item -LiteralPath $probe -NewName (Split-Path -Leaf $Target) -ErrorAction Stop
    Write-Step '验证通过：该目录现在可以重命名 / 删除'
}
catch {
    Write-Warning "仍然无法重命名（锁未释放）：$($_.Exception.Message)"
    Write-Host '排查建议：'
    Write-Host '  1. 用 Sysinternals Handle 精确找出持锁者：'
    Write-Host '     handle64.exe -nobanner "D:\Code"'
    Write-Host '  2. 检查是否有 IDE / 资源管理器窗口停在该目录'
    Write-Host '  3. 检查计划任务：Get-ScheduledTask | Where-Object { $_.Actions.Execute -like "*mysqld*" }'
}
