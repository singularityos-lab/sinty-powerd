#!/usr/bin/env python3
# usage: supplies.py <dir>   writes power supply trees to compare on
import os, shutil, sys
out = sys.argv[1]
shutil.rmtree(out, ignore_errors=True)

def supply(case, name, uevent, files=None):
    d = os.path.join(out, case, "sys/class/power_supply", name)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "uevent"), "w").write("".join(f"POWER_SUPPLY_{k}={v}\n" if k != "DEVTYPE" else f"{k}={v}\n" for k, v in uevent.items()))
    for k, v in (files or {}).items():
        open(os.path.join(d, k), "w").write(v + "\n")

def chassis(case, kind):
    d = os.path.join(out, case, "sys/class/dmi/id")
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "chassis_type"), "w").write(kind + "\n")

def bat(status, power="0", now="49800000", cap="100", **extra):
    b = {"DEVTYPE": "power_supply", "NAME": "BAT0", "TYPE": "Battery", "STATUS": status, "PRESENT": "1",
         "TECHNOLOGY": "Li-poly", "CYCLE_COUNT": "334", "VOLTAGE_MIN_DESIGN": "11520000", "VOLTAGE_NOW": "12937000",
         "POWER_NOW": power, "ENERGY_FULL_DESIGN": "57000000", "ENERGY_FULL": "49660000", "ENERGY_NOW": now,
         "CAPACITY": cap, "CAPACITY_LEVEL": "Normal", "MODEL_NAME": "L22M3PG5", "MANUFACTURER": "SMP", "SERIAL_NUMBER": " 3093"}
    b.update(extra)
    return {k: v for k, v in b.items() if v is not None}

ac = lambda on: {"DEVTYPE": "power_supply", "NAME": "AC", "TYPE": "Mains", "ONLINE": on}
thresholds = {"charge_control_start_threshold": "95", "charge_control_end_threshold": "100"}

supply("01-full", "AC", ac("1")); supply("01-full", "BAT0", bat("Full"), thresholds)
supply("01-full", "ucsi-source-psy-USBC000:001", {"DEVTYPE": "power_supply", "TYPE": "USB", "ONLINE": "1", "SCOPE": "Device"})
supply("02-discharging", "AC", ac("0")); supply("02-discharging", "BAT0", bat("Discharging", "8500000", "7449000", "15"))
supply("03-critical", "AC", ac("0")); supply("03-critical", "BAT0", bat("Discharging", "12000000", "1986400", "4"))
supply("04-action", "AC", ac("0")); supply("04-action", "BAT0", bat("Discharging", "12000000", "993200", "2"))
supply("05-empty", "BAT0", bat("Discharging", "0", "0", "0"))
supply("06-charging", "AC", ac("1")); supply("06-charging", "BAT1", bat("Charging", "31234000", "24830000", "50"), {"charge_control_end_threshold": "80"})
supply("07-not-charging", "AC", ac("1")); supply("07-not-charging", "BAT0", bat("Not charging", "0", "39728000", "80"))
supply("08-not-charging-full", "AC", ac("1")); supply("08-not-charging-full", "BAT0", bat("Not charging", "0", "49500000", "99"))
supply("09-unknown-full", "BAT0", bat("Unknown", "0", "49660000", "100"))
supply("10-charge-counters", "BAT0", {"DEVTYPE": "power_supply", "TYPE": "Battery", "STATUS": "Discharging", "PRESENT": "1",
       "VOLTAGE_MAX_DESIGN": "4400000", "VOLTAGE_NOW": "3900000", "CURRENT_NOW": "-750000", "CHARGE_FULL_DESIGN": "5000000",
       "CHARGE_FULL": "4600000", "CHARGE_NOW": "2300000", "TEMP": "314", "TECHNOLOGY": "Li-ion"})
supply("11-no-voltage-design", "BAT0", {"DEVTYPE": "power_supply", "TYPE": "Battery", "STATUS": "Charging",
       "VOLTAGE_NOW": "7600000", "CURRENT_NOW": "1500000", "CHARGE_FULL": "6000000", "CHARGE_NOW": "5800000", "CAPACITY": "140"})
supply("12-absent", "AC", ac("1")); supply("12-absent", "BAT0", {"DEVTYPE": "power_supply", "TYPE": "Battery", "PRESENT": "0", "TECHNOLOGY": "NiMH", "CYCLE_COUNT": "x"})
supply("13-two-batteries", "ADP1", ac("0")); supply("13-two-batteries", "BAT0", bat("Full", "0", "49660000", "100"))
supply("13-two-batteries", "BAT1", bat("Discharging", "9100000", "20000000", "40", MODEL_NAME="Second", CYCLE_COUNT=None))
supply("13-two-batteries", "hidpp_battery_0", {"DEVTYPE": "power_supply", "TYPE": "Battery", "SCOPE": "Device", "MODEL_NAME": "MX Master Mouse",
       "MANUFACTURER": "Logitech", "SERIAL_NUMBER": "ab-12", "CAPACITY": "63", "STATUS": "Discharging", "PRESENT": "1"})
supply("13-two-batteries", "hid-00:11:22-battery", {"DEVTYPE": "power_supply", "TYPE": "Battery", "SCOPE": "Device", "MODEL_NAME": "Magic Keyboard",
       "CAPACITY": "250", "STATUS": "Full"})
supply("13-two-batteries", "pénna", {"DEVTYPE": "power_supply", "TYPE": "Battery", "SCOPE": "Device", "MODEL_NAME": "Stylus", "STATUS": "Charging"})
supply("13-two-batteries", "usb-c", {"DEVTYPE": "power_supply", "TYPE": "USB", "ONLINE": "0"})
supply("13-two-batteries", "wireless", {"DEVTYPE": "power_supply", "TYPE": "Wireless", "ONLINE": "1"})
supply("14-files-only", "BAT0", {"DEVTYPE": "power_supply"}, {"type": "Battery", "status": "Discharging", "present": "1", "energy_now": "30000000",
       "energy_full": "60000000", "power_now": "-6000000", "capacity": "50", "voltage_now": "11000000", "technology": "LiFe", "cycle_count": "12"})
supply("15-two-full", "BAT0", bat("Full")); supply("15-two-full", "BAT1", bat("Not charging", "0", "30000000", "60"))
os.makedirs(os.path.join(out, "16-desktop/sys/class/power_supply"))
chassis("16-desktop", "3"); chassis("01-full", "10"); chassis("02-discharging", "31"); chassis("12-absent", "3"); chassis("09-unknown-full", "9x")
os.makedirs(os.path.join(out, "17-nothing"))
print(len(os.listdir(out)), "cases")
