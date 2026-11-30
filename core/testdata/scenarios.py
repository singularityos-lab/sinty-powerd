#!/usr/bin/env python3
# usage: scenarios.py <dir>   writes machine trees and, beside each, the script of steps to run on it
import os, shutil, sys
out = sys.argv[1]
shutil.rmtree(out, ignore_errors=True)
scripts = {}

def put(case, path, value):
    p = os.path.join(out, case, "tree", path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(value + "\n")

def link(case, path, target):
    p = os.path.join(out, case, "tree", path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    os.symlink(target, p)

def step(case, line):
    scripts.setdefault(case, []).append(line)

# ---- devices
c = "01-devices"
pci = "sys/bus/pci/devices/"
def pcidev(addr, driver, control, status="active", vendor="0x8086", cls="0x060000"):
    os.makedirs(os.path.join(out, c, "tree/sys/devices/pci0000:00", addr), exist_ok=True)
    put(c, pci + addr + "/power/control", control)
    put(c, pci + addr + "/power/runtime_status", status)
    put(c, pci + addr + "/vendor", vendor)
    put(c, pci + addr + "/class", cls)
    if driver:
        link(c, pci + addr + "/driver", "../../../bus/pci/drivers/" + driver)
pcidev("0000:00:00.0", "", "on")
pcidev("0000:00:02.0", "i915", "on", cls="0x030000")
pcidev("0000:00:14.0", "xhci_hcd", "on")
pcidev("0000:00:1c.0", "pcieport", "on")
pcidev("0000:00:1f.3", "snd_hda_intel", "auto", status="suspended")
pcidev("0000:01:00.0", "nvidia", "on", vendor="0x10de", cls="0x030200")
pcidev("0000:01:00.1", "snd_hda_intel", "on", vendor="0x10de", cls="0x040300")
pcidev("0000:02:00.0", "iwlwifi", "auto")
usb = "sys/bus/usb/devices/"
def usbdev(name, cls, control, ifaces):
    put(c, usb + name + "/bDeviceClass", cls)
    if control is not None:
        put(c, usb + name + "/power/control", control)
    for i, ic in enumerate(ifaces):
        put(c, usb + f"{name}/{name}:1.{i}/bInterfaceClass", ic)
        put(c, usb + f"{name}:1.{i}/bInterfaceClass", ic)
usbdev("usb1", "09", "on", ["09"])
usbdev("1-1", "00", "on", ["03"])
usbdev("1-2", "00", "on", ["08"])
usbdev("1-3", "ef", "on", ["0e", "01"])
usbdev("1-4", "00", None, ["ff"])
usbdev("1-5", "e0", "on", ["e0", "e0"])
put(c, "proc/sys/vm/dirty_writeback_centisecs", "500")
put(c, "proc/sys/kernel/nmi_watchdog", "1")
put(c, "sys/module/snd_hda_intel/parameters/power_save", "0")
put(c, "sys/class/scsi_host/host0/link_power_management_policy", "max_performance")
put(c, "sys/class/scsi_host/host1/link_power_management_policy", "medium_power")
put(c, "sys/module/pcie_aspm/parameters/policy", "[default] performance powersave powersupersave")
put(c, "sys/devices/pci0000:00/0000:00:14.0/usb1/1-5/power/wakeup", "disabled")
os.makedirs(os.path.join(out, c, "tree/sys/devices/pci0000:00/0000:00:14.0/usb1/1-5/1-5:1.0/bluetooth/hci0"))
link(c, "sys/class/bluetooth/hci0/device", "../../../devices/pci0000:00/0000:00:14.0/usb1/1-5/1-5:1.0")
put(c, "sys/devices/platform/encoder/power/control", "auto")
T = "tree sys/bus/pci/devices|tree sys/bus/usb/devices|tree proc|tree sys/module|tree sys/class/scsi_host|tree sys/devices/pci0000:00/0000:00:14.0|tree sys/devices/platform"
for line in ["dev list", "dev apply 0 0 0", T, "dev apply 1 0 0", T, "dev list", "dev apply 1 1 0", T, "dev links 1", T,
             "dev apply 1 1 1", T, "dev awake 1", "dev apply 1 1 1", T, "dev awake 0", "dev apply 1 0 0", T,
             "dev hold sys/devices/platform/encoder", "dev apply 1 1 0", T, "dev hold sys/bus/pci/devices/0000:00:14.0", "dev apply 1 1 0", T,
             "write sys/bus/pci/devices/0000:00:14.0/power/control on", "dev apply 1 1 0", T, "dev hold -", "dev links 0", T,
             "dev apply 0 0 0", T, "dev links 1", "dev apply 1 1 1", "dev restore", T, "dev list"]:
    for part in line.split("|"):
        step(c, part)

# ---- thermal
def zone(case, n, kind, temp, trips=(), cdev=False):
    z = f"sys/class/thermal/thermal_zone{n}/"
    put(case, z + "type", kind); put(case, z + "temp", str(temp))
    for i, (tk, tt) in enumerate(trips):
        put(case, z + f"trip_point_{i}_type", tk); put(case, z + f"trip_point_{i}_temp", str(tt))
    if cdev:
        put(case, z + "cdev0/type", "Processor")
c = "02-thermal-rapl"
zone(c, 0, "acpitz", 40000, [("critical", 105000)])
zone(c, 1, "x86_pkg_temp", 50000, [("passive", 0), ("critical", 100000)])
zone(c, 10, "iwlwifi_1", 45000)
put(c, "sys/class/powercap/intel-rapl:0/constraint_0_power_limit_uw", "28000000")
put(c, "sys/devices/system/cpu/intel_pstate/max_perf_pct", "100")
S = "guard show|tree sys/class/powercap|tree sys/devices/system/cpu"
seq = ["guard detect", S, "guard step", S]
for t in (86000, 90000, 91000, 95000, 80000, 76000, 70000, 60000, 60000, 60000, 60000, 60000):
    seq += [f"write sys/class/thermal/thermal_zone1/temp {t}", "guard step", S]
seq += ["guard ceiling 15", S, "write sys/class/thermal/thermal_zone1/temp 99000", "guard step", "guard step", S, "guard ceiling 6", S,
        "guard ceiling 0", S, "write sys/class/thermal/thermal_zone1/temp 30000"] + ["guard step"] * 12 + [S, "guard ceiling 500", S,
        "write sys/class/thermal/thermal_zone1/temp junk", "guard step", S, "guard reapply", "guard restore", S]
for line in seq:
    for part in line.split("|"):
        step(c, part)
c = "03-thermal-pct"
zone(c, 0, "TCPU", 96000, [("critical", 99000)])
put(c, "sys/devices/system/cpu/intel_pstate/max_perf_pct", "100")
seq = ["guard detect", S] + ["guard step"] * 9 + [S, "guard ceiling 10", S, "write sys/class/thermal/thermal_zone0/temp 20000"] + ["guard step"] * 3 + [S, "guard restore", S]
for line in seq:
    for part in line.split("|"):
        step(c, part)
c = "04-thermal-soc"
zone(c, 0, "cpu-thermal", 60000); zone(c, 1, "gpu-thermal", 99000); zone(c, 2, "cluster1-thermal", 71000)
zone(c, 3, "battery", 99000); zone(c, 4, "soc_pmic", 99000); zone(c, 5, "CORE-big", 97000)
for n, f in ((0, 1800000), (4, 2400000), (7, 0)):
    put(c, f"sys/devices/system/cpu/cpufreq/policy{n}/scaling_max_freq", str(f))
seq = ["guard detect", S, "guard step", "guard step", S, "write sys/class/thermal/thermal_zone5/temp 50000", "guard step", S, "guard restore", S]
for line in seq:
    for part in line.split("|"):
        step(c, part)
c = "05-thermal-none"
zone(c, 0, "acpitz", 40000)
for part in ["guard detect", "guard show", "guard step", "guard ceiling 5", "guard restore", "guard show"]:
    step(c, part)
c = "06-thermal-nozone"
put(c, "sys/class/powercap/intel-rapl:0/constraint_0_power_limit_uw", "15000000")
for part in ["guard detect", "guard show"]:
    step(c, part)

# ---- usage with unified control groups
c = "07-usage-cgroups"
cg = "sys/fs/cgroup/"
def group(case, rel, usec, procs=None, io=None):
    base = cg + (rel + "/" if rel else "")
    put(case, base + "cpu.stat", f"usage_usec {usec}\nuser_usec 1\nsystem_usec 2")
    if procs is not None:
        put(case, base + "cgroup.procs", "\n".join(str(p) for p in procs))
    if io is not None:
        put(case, base + "io.stat", f"8:0 rbytes={io[0]} wbytes={io[1]} rios=1 wios=2\n259:0 rbytes=10 wbytes=20")
def proc(case, pid, name, ticks, start=1000, flags=4194304, cgroup=None):
    half = ticks // 2
    fields = ["S", "1", "1", "1", "0", "-1", str(flags), "0", "0", "0", "0", str(half), str(ticks - half), "0", "0", "20", "0", "1", "0", str(start), "1000", "100"]
    put(case, f"proc/{pid}/stat", f"{pid} ({name}) " + " ".join(fields))
    if cgroup is not None:
        put(case, f"proc/{pid}/cgroup", "0::" + cgroup)
files = "user.slice/user-1000.slice/user@1000.service/app.slice/app-org.sinty.Files-4242.scope"
browser = "user.slice/user-1000.slice/user@1000.service/app.slice/app-cpak-9f3a-org.sinty.Browser.scope"
group(c, "", 1000000, [2])
group(c, "init.scope", 5000, [1])
group(c, "system.slice", 300000, [])
group(c, "system.slice/sshd.service", 100000, [300])
group(c, "system.slice/sinty-powerd.service", 150000, [310, 311])
group(c, "system.slice/system-getty.slice", 2000, [])
group(c, "system.slice/system-getty.slice/getty@tty1.service", 1500, [320])
group(c, "user.slice", 600000, [])
group(c, "user.slice/user-1000.slice", 590000, [])
group(c, "user.slice/user-1000.slice/session-2.scope", 80000, [400, 401], (1000, 2000))
group(c, "user.slice/user-1000.slice/user@1000.service", 500000, [])
group(c, "user.slice/user-1000.slice/user@1000.service/app.slice", 480000, [])
group(c, files, 200000, [500], (5000, 5000))
group(c, files + "/sub", 1000, [501])
group(c, browser, 250000, [600, 601, 602], (0, 0))
group(c, "machine.slice", 0, [])
os.makedirs(os.path.join(out, c, "tree", cg, "nostat.slice"))
proc(c, 1, "sinit", 50); proc(c, 2, "kthreadd", 10, flags=0x00200000 | 0x40)
proc(c, 300, "sshd", 20); proc(c, 310, "sinty-powerd", 30); proc(c, 311, "sinty-powerd", 5); proc(c, 320, "agetty", 1)
proc(c, 400, "labwc", 800); proc(c, 401, "singularity shell (x)", 900)
proc(c, 500, "files", 100); proc(c, 501, "files-helper", 10)
proc(c, 600, "fotone", 1000); proc(c, 601, "fotone-gpu", 500); proc(c, 602, "fotone-render", 700)
link(c, "proc/601/fd/5", "/dev/dri/renderD128"); link(c, "proc/601/fd/6", "/dev/null"); link(c, "proc/601/fd/9", "/dev/dri/card1")
put(c, "proc/601/fdinfo/5", "pos:\t0\ndrm-driver:\ti915\ndrm-client-id:\t7\ndrm-engine-render:\t1000000000 ns\ndrm-engine-capacity-video:\t2\ndrm-engine-video:\t500000000 ns")
put(c, "proc/601/fdinfo/9", "pos:\t0\ndrm-driver:\ti915\ndrm-client-id:\t7\ndrm-engine-render:\t1000000000 ns\ndrm-engine-video:\t500000000 ns")
put(c, "proc/601/fdinfo/6", "pos:\t0")
A = "use apps|use hot|use procs org.sinty.Browser|use procs system/sshd|use procs kernel"
def bump(rel, usec, io=None):
    lines = [f"write {cg}{rel + '/' if rel else ''}cpu.stat usage_usec {usec}"]
    if io:
        lines.append(f"write {cg}{rel}/io.stat 8:0 rbytes={io[0]} wbytes={io[1]}")
    return lines
def ticks(pid, name, t, start=1000, flags=4194304):
    half = t // 2
    fields = ["S", "1", "1", "1", "0", "-1", str(flags), "0", "0", "0", "0", str(half), str(t - half), "0", "0", "20", "0", "1", "0", str(start), "1000", "100"]
    return [f"write proc/{pid}/stat {pid} ({name}) " + " ".join(fields)]
seq = ["use new", "use sample 0", A]
seq += bump("", 21000000) + bump("user.slice", 15600000) + bump("user.slice/user-1000.slice", 15590000) + bump("user.slice/user-1000.slice/user@1000.service", 15500000)
seq += bump("user.slice/user-1000.slice/user@1000.service/app.slice", 15480000) + bump(browser, 12250000, (3000000, 1000000)) + bump(files, 2200000, (5000, 6000))
seq += bump("system.slice", 1300000) + bump("system.slice/sshd.service", 600000) + bump("user.slice/user-1000.slice/session-2.scope", 580000, (1000, 2000))
seq += ticks(600, "fotone", 1900) + ticks(601, "fotone-gpu", 600) + ticks(602, "fotone-render", 900)
seq += ["write proc/601/fdinfo/5 drm-client-id:\\t7\\ndrm-engine-render:\\t4000000000 ns\\ndrm-engine-video:\\t500000000 ns",
        "write proc/601/fdinfo/9 drm-client-id:\\t7\\ndrm-engine-render:\\t4000000000 ns\\ndrm-engine-video:\\t500000000 ns"]
seq += ["use sample 10", A]
seq += bump("", 41500000) + bump("user.slice", 35000000) + bump("user.slice/user-1000.slice", 34900000) + bump("user.slice/user-1000.slice/user@1000.service", 34800000)
seq += bump("user.slice/user-1000.slice/user@1000.service/app.slice", 34700000) + bump(browser, 30250000, (3000000, 9000000)) + bump("system.slice/sshd.service", 100)
seq += ticks(600, "fotone", 3700) + ticks(601, "fotone-gpu", 650) + ticks(602, "fotone-render", 950) + ticks(310, "sinty-powerd", 31)
seq += ["use sample 20", A, "use sample 20", A]
for t in range(30, 340, 10):
    k = (t - 20) // 10
    seq += bump("", 41500000 + 9500000 * k) + bump("user.slice", 35000000 + 9400000 * k) + bump("user.slice/user-1000.slice", 34900000 + 9400000 * k)
    seq += bump("user.slice/user-1000.slice/user@1000.service", 34800000 + 9400000 * k) + bump("user.slice/user-1000.slice/user@1000.service/app.slice", 34700000 + 9400000 * k)
    seq += bump(browser, 30250000 + 9300000 * k) + ticks(600, "fotone", 3700 + 900 * k) + [f"use sample {t}"]
seq += [A, "use save", "show state/usage.json", "remove proc/602/stat", "write proc/600/stat 600 (fotone) " + " ".join(["S"] * 22),
        "use sample 340", A, "use sample 345.5", A, "use sample 1000", A, "use sample 50000", A, "use save", "show state/usage.json",
        "use new", "use load 50010", "use apps", "use sample 50010", "use sample 50020", "use apps", "use new", "use load 99999", "use apps",
        "write state/usage.json {broken", "use new", "use load 50010", "use apps"]
for line in seq:
    for part in line.split("|"):
        step(c, part)

# ---- usage without unified control groups
c = "08-usage-procs"
proc(c, 1, "init", 10, cgroup="/init.scope")
proc(c, 2, "kworker/0:1", 400, flags=0x00200000)
proc(c, 100, "Xorg", 500, cgroup="/system.slice/display.service")
proc(c, 200, "editor", 100, cgroup="/user.slice/user-1000.slice/app-org.example.Editor-77.scope")
proc(c, 201, "game", 100, cgroup="/user.slice/user-1000.slice/session-3.scope")
proc(c, 300, "qemu", 50, cgroup="/machine.slice/vm1.scope")
put(c, "proc/self/stat", "x")
put(c, "proc/12abc/stat", "12 (x) S")
put(c, "proc/201/fdinfo/3", "drm-client-id: 1\ndrm-engine-gfx: 2000000000 ns")
put(c, "proc/201/fdinfo/4", "drm-client-id: 2\ndrm-engine-gfx: 500000000 ns")
put(c, "proc/100/fdinfo/1", "pos: 0")
put(c, cg + "user.slice/user-1000.slice/app-org.example.Editor-77.scope/cpu.stat", "usage_usec 1000000")
put(c, cg + "user.slice/user-1000.slice/app-org.example.Editor-77.scope/io.stat", "8:0 rbytes=100 wbytes=100")
put(c, cg + "user.slice/user-1000.slice/session-3.scope/cpu.stat", "usage_usec 500000")
put(c, cg + "user.slice/user-1000.slice/other.service/cpu.stat", "usage_usec 9")
put(c, cg + "machine.slice/cpu.stat", "nothing")
A = "use apps|use hot|use procs system/Xorg|use procs session|use procs kernel"
seq = ["use new", "use sample 0", A]
seq += ticks(2, "kworker/0:1", 900, flags=0x00200000) + ticks(100, "Xorg", 1500) + ticks(201, "game", 1100) + ticks(200, "editor", 150)
seq += [f"write {cg}user.slice/user-1000.slice/app-org.example.Editor-77.scope/cpu.stat usage_usec 4000000",
        f"write {cg}user.slice/user-1000.slice/app-org.example.Editor-77.scope/io.stat 8:0 rbytes=2000100 wbytes=100",
        f"write {cg}user.slice/user-1000.slice/session-3.scope/cpu.stat usage_usec 10500000",
        "write proc/201/fdinfo/3 drm-client-id: 1\\ndrm-engine-gfx: 7000000000 ns", "use sample 10", A]
seq += ticks(100, "Xorg", 2500) + ticks(100, "Xorg", 2500, start=2000) + ["use sample 20", A]
for t in range(30, 400, 10):
    k = (t - 20) // 10
    seq += ticks(100, "Xorg", 2500 + 950 * k, start=2000) + ticks(2, "kworker/0:1", 900 + 990 * k, flags=0x00200000) + [f"use sample {t}"]
seq += [A, "remove proc/300/stat", "use sample 400", A, "use save", "show state/usage.json"]
for line in seq:
    for part in line.split("|"):
        step(c, part)

# ---- what keeps the machine awake
c = "09-diagnose"
def status(pid, name, vol, nonvol):
    put(c, f"proc/{pid}/status", f"Name:\t{name}\nUmask:\t0022\nvoluntary_ctxt_switches:\t{vol}\nnonvoluntary_ctxt_switches:\t{nonvol}")
status(1, "sinit", 100, 5); status(20, "kworker/1:2", 4000, 0); status(300, "labwc", 9000, 400); status(301, "labwc", 10, 1); status(400, "shell", 50, 50)
put(c, "proc/999/status", "Umask: 0022"); put(c, "proc/self/status", "Name: x")
for cpu in (0, 1, 10):
    for st, (name, t) in enumerate((("POLL", 1000), ("C1E", 5000000), ("C10", 90000000))):
        put(c, f"sys/devices/system/cpu/cpu{cpu}/cpuidle/state{st}/name", name)
        put(c, f"sys/devices/system/cpu/cpu{cpu}/cpuidle/state{st}/time", str(t * (cpu + 1)))
put(c, "sys/devices/system/cpu/cpufreq/x", "1"); put(c, "sys/devices/system/cpu/cpuidle/low_power_idle_cpu_residency_us", "7000000")
for n, (name, count) in enumerate((("alarmtimer", 3), ("i2c-ELAN0001", 0), ("PNP0C0D:00", 40), ("alarmtimer", 2))):
    put(c, f"sys/class/wakeup/wakeup{n}/name", name); put(c, f"sys/class/wakeup/wakeup{n}/event_count", str(count))
put(c, "sys/power/mem_sleep", "[s2idle] deep"); put(c, "sys/power/suspend_stats/success", "12"); put(c, "sys/power/suspend_stats/fail", "")
seq = ["diag take a 0", "diag take b 0", "diag report", "diag take b 10", "diag report",
       "write proc/300/status Name:\\tlabwc\\nvoluntary_ctxt_switches:\\t9900\\nnonvoluntary_ctxt_switches:\\t500",
       "write proc/20/status Name:\\tkworker/1:2\\nvoluntary_ctxt_switches:\\t4000\\nnonvoluntary_ctxt_switches:\\t0",
       "write proc/1/status Name:\\tsinit\\nvoluntary_ctxt_switches:\\t90\\nnonvoluntary_ctxt_switches:\\t5",
       "write proc/400/status Name:\\tother\\nvoluntary_ctxt_switches:\\t5000\\nnonvoluntary_ctxt_switches:\\t50",
       "write proc/301/status Name:\\tlabwc\\nvoluntary_ctxt_switches:\\t1010\\nnonvoluntary_ctxt_switches:\\t1",
       "write proc/500/status Name:\\tnew\\nvoluntary_ctxt_switches:\\t77777\\nnonvoluntary_ctxt_switches:\\t1",
       "write sys/devices/system/cpu/cpu0/cpuidle/state2/time 95000000", "write sys/devices/system/cpu/cpu1/cpuidle/state2/time 189000000",
       "write sys/devices/system/cpu/cpu10/cpuidle/state1/time 1", "write sys/devices/system/cpu/cpuidle/low_power_idle_cpu_residency_us 12500000",
       "write sys/class/wakeup/wakeup2/event_count 45", "write sys/class/wakeup/wakeup1/event_count 9", "write sys/class/wakeup/wakeup3/event_count 1",
       "diag take b 10", "diag report", "diag take b 12.5", "diag report", "remove sys/power/mem_sleep", "diag report"]
for line in seq:
    step(c, line)

for case, lines in scripts.items():
    open(os.path.join(out, case, "script"), "w").write("\n".join(lines) + "\n")
print(len(scripts), "scenarios,", sum(len(v) for v in scripts.values()), "steps")
