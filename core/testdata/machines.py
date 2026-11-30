#!/usr/bin/env python3
# usage: machines.py <dir>   writes machine trees for profiles, GPU switch, energy and brightness
import os, shutil, sys
out = sys.argv[1]
shutil.rmtree(out, ignore_errors=True)

def put(case, path, value, raw=False):
    p = os.path.join(out, case, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if raw:
        open(p, "wb").write(value)
    else:
        open(p, "w").write(value + "\n")

def link(case, path, target):
    p = os.path.join(out, case, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    os.symlink(target, p)

cpu = "sys/devices/system/cpu/"
# Intel laptop: platform profile, energy preference, turbo, RAPL, idle counters.
c = "01-intel"
put(c, "sys/firmware/acpi/platform_profile_choices", "low-power balanced performance")
put(c, "sys/firmware/acpi/platform_profile", "balanced")
for n in (0, 1, 10, 2):
    put(c, cpu + f"cpufreq/policy{n}/energy_performance_preference", "balance_performance")
    put(c, cpu + f"cpufreq/policy{n}/energy_performance_available_preferences", "default performance balance_performance balance_power power")
    put(c, cpu + f"cpufreq/policy{n}/scaling_driver", "intel_pstate")
put(c, cpu + "intel_pstate/no_turbo", "0")
put(c, "sys/class/powercap/intel-rapl:0/energy_uj", "1000000")
put(c, "sys/class/powercap/intel-rapl:0/max_energy_range_uj", "262143328850")
put(c, cpu + "cpuidle/low_power_idle_cpu_residency_us", "123456789")
put(c, cpu + "cpuidle/low_power_idle_system_residency_us", "5000000")
# AMD desktop: energy preference without a list of choices, boost file, quiet platform.
c = "02-amd"
put(c, "sys/firmware/acpi/platform_profile_choices", "quiet balanced")
put(c, "sys/firmware/acpi/platform_profile", "balanced")
for n in (0, 1):
    put(c, cpu + f"cpufreq/policy{n}/energy_performance_preference", "performance")
put(c, cpu + "cpufreq/boost", "1")
put(c, "sys/class/powercap/intel-rapl:0/energy_uj", "500")
# ARM board: schedutil, energy aware scheduling, clamp, devfreq.
c = "03-arm"
for n in (0, 4):
    put(c, cpu + f"cpufreq/policy{n}/scaling_available_governors", "ondemand schedutil performance")
    put(c, cpu + f"cpufreq/policy{n}/scaling_governor", "ondemand")
    put(c, cpu + f"cpufreq/policy{n}/scaling_driver", "qcom-cpufreq-hw")
put(c, cpu + "cpufreq/policy7/scaling_available_governors", "ondemand performance")
put(c, cpu + "cpufreq/policy7/scaling_governor", "ondemand")
put(c, "proc/sys/kernel/sched_energy_aware", "0")
put(c, "proc/sys/kernel/sched_util_clamp_max", "1024")
put(c, "sys/class/devfreq/gpu/available_governors", "performance simple_ondemand powersave")
put(c, "sys/class/devfreq/gpu/governor", "powersave")
put(c, "sys/class/devfreq/bus/available_governors", "userspace")
put(c, "sys/class/devfreq/bus/governor", "userspace")
put(c, "sys/class/devfreq/empty/governor", "x")
put(c, cpu + "cpuidle/low_power_idle_system_residency_us", "x")
# Old machine with schedutil and no driver name, nothing else.
c = "04-plain"
put(c, cpu + "cpufreq/policy0/scaling_available_governors", "schedutil")
put(c, cpu + "cpufreq/policy0/scaling_governor", "schedutil")
# Nothing at all.
os.makedirs(os.path.join(out, "05-nothing"))
# Platform profile only, with cool.
c = "06-platform"
put(c, "sys/firmware/acpi/platform_profile_choices", "cool performance")
put(c, "sys/firmware/acpi/platform_profile", "cool")
# ASUS laptop with a GPU switch through the firmware attributes.
c = "07-mux"
put(c, "sys/class/firmware-attributes/asus-armoury/attributes/gpu_mux_mode/current_value", "1")
put(c, "sys/bus/pci/devices/0000:00:02.0/class", "0x030000")
put(c, "sys/bus/pci/devices/0000:00:02.0/boot_vga", "1")
link(c, "sys/bus/pci/devices/0000:00:02.0/driver", "../../../bus/pci/drivers/i915")
put(c, "sys/bus/pci/devices/0000:01:00.0/class", "0x030200")
put(c, "sys/bus/pci/devices/0000:01:00.0/boot_vga", "0")
link(c, "sys/bus/pci/devices/0000:01:00.0/driver", "../../../bus/pci/drivers/nvidia")
put(c, "sys/bus/pci/devices/0000:02:00.0/class", "0x020000")
# The older attribute, dedicated at start, dedicated GPU held by a stub.
c = "08-mux-old"
put(c, "sys/devices/platform/asus-nb-wmi/gpu_mux_mode", "0")
put(c, "sys/bus/pci/devices/0000:01:00.0/class", "0x030000")
link(c, "sys/bus/pci/devices/0000:01:00.0/driver", "../../../bus/pci/drivers/vfio-pci")
put(c, "sys/bus/pci/devices/0000:03:00.0/class", "0x030000")
# A switch that reads nonsense.
c = "09-mux-broken"
put(c, "sys/devices/platform/asus-nb-wmi/gpu_mux_mode", "7")
# Backlights: one known by EDID, one by connector name, one unknown, one broken.
c = "10-backlight"
edid = bytes(range(8)) + bytes([0x30, 0xAE, 0x12, 0x40, 0x01, 0x02, 0x03, 0x04, 0x10, 0x20]) + bytes(110)
put(c, "sys/class/drm/card1-eDP-1/edid", edid, raw=True)
put(c, "sys/class/backlight/intel_backlight/max_brightness", "96000")
put(c, "sys/class/backlight/intel_backlight/brightness", "5")
link(c, "sys/class/backlight/intel_backlight/device", "../../../card1-eDP-1")
put(c, "sys/class/drm/card1-DSI-2/edid", b"short", raw=True)
put(c, "sys/class/backlight/panel/max_brightness", "255")
put(c, "sys/class/backlight/panel/brightness", "9")
link(c, "sys/class/backlight/panel/device", "../../../card1-DSI-2")
put(c, "sys/class/backlight/other/max_brightness", "100")
put(c, "sys/class/backlight/other/brightness", "50")
link(c, "sys/class/backlight/other/device", "../../../card1-HDMI-A-1")
put(c, "sys/class/backlight/zero/max_brightness", "0")
put(c, "sys/class/backlight/zero/brightness", "0")
link(c, "sys/class/backlight/zero/device", "../../../card1-DP-3")
put(c, "sys/class/backlight/nolink/max_brightness", "10")
put(c, "sys/class/backlight/tiny/max_brightness", "7")
put(c, "sys/class/backlight/tiny/brightness", "3")
link(c, "sys/class/backlight/tiny/device", "../../../card0-LVDS-1")
print(len(os.listdir(out)), "machines")
