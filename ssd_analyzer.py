#!/usr/bin/env python3
"""
SSD Lifespan Analyzer - Complete Local Tool
Detects actual SSD, calculates lifespan
"""

import subprocess
import sys
import os
import platform
from datetime import datetime
from typing import Optional, Dict

def detect_ssd_windows() -> Optional[Dict]:
    """Detect SSD on Windows"""
    try:
        ps_cmd = '''
        $drives = Get-PhysicalDisk | Where-Object {$_.MediaType -eq "SSD" -or $_.MediaType -eq "NVMe"} | Select-Object -First 1
        if ($drives) {
            $size = [math]::Round($drives.Size / 1e9, 0)
            Write-Output "$($drives.FriendlyName)|$size"
        }
        '''
        result = subprocess.run(["powershell", "-Command", ps_cmd], capture_output=True, text=True, timeout=10)
        if result.stdout and "|" in result.stdout:
            parts = result.stdout.strip().split("|")
            return {"model": parts[0], "size_gb": float(parts[1]) if len(parts) > 1 else 0}
    except Exception:
        pass
    return None


def get_smart_data_smartctl(device: str = "") -> Optional[Dict]:
    """Read SMART data using smartctl (cross-platform). Returns parsed key-value dict."""
    try:
        cmd = ["smartctl", "-A"]
        if device:
            cmd.append(device)
        else:
            # Try common device paths
            for dev in ["/dev/nvme0", "/dev/nvme1", "/dev/sda", "/dev/sdb", "0:", "1:"]:
                cmd_test = ["smartctl", "-A", dev]
                test = subprocess.run(cmd_test, capture_output=True, text=True, timeout=10)
                if test.returncode == 0 and test.stdout:
                    cmd = cmd_test
                    break
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        if result.returncode != 0 or not result.stdout:
            return None
        return parse_smartctl_output(result.stdout)
    except (FileNotFoundError, subprocess.TimeoutExpired, Exception):
        return None


def get_smart_data_wmi() -> Optional[Dict]:
    """Read SMART data on Windows via WMI (MSStorageDriver_ATAPISmartData)."""
    try:
        ps_cmd = '''
        $disks = Get-WmiObject -Namespace "root\\wmi" -Class MSStorageDriver_ATAPISmartData
        foreach ($disk in $disks) {
            $vendor = $disk.VendorSpecific
            if ($vendor) {
                Write-Output $disk.InstanceName
                Write-Output ($vendor | ForEach-Object { "{0:X2}" -f $_ }) -join " "
            }
        }
        '''
        result = subprocess.run(["powershell", "-Command", ps_cmd], capture_output=True, text=True, timeout=15)
        if result.stdout:
            return parse_wmi_smart(result.stdout)
    except Exception:
        pass
    return None


def parse_smartctl_output(output: str) -> Dict:
    """Parse smartctl -A output for key attributes."""
    data = {}
    for line in output.splitlines():
        line = line.strip()
        # NVMe format: "Data Units Written       :       12,345,678 [6.32 TB]"
        # SATA format: "241 Total_LBAs_Written   0x0032   099   099   000    Old_age   Always       -       12345678"
        if "Data Units Written" in line or "Total_LBAs_Written" in line or "Host Writes" in line:
            # Extract number (last field usually)
            parts = line.split()
            for part in reversed(parts):
                part = part.replace(",", "").replace("[", "").replace("]", "")
                try:
                    val = int(part)
                    data["total_lbas_written"] = val
                    break
                except ValueError:
                    continue
        if "Media_Wearout_Indicator" in line or "Percentage Used" in line or "Wear_Leveling_Count" in line:
            parts = line.split()
            for part in reversed(parts):
                try:
                    val = int(part)
                    data["wear_percent"] = val
                    break
                except ValueError:
                    continue
        if "Temperature" in line and "Celsius" in line:
            parts = line.split()
            for part in reversed(parts):
                try:
                    val = int(part)
                    data["temperature_c"] = val
                    break
                except ValueError:
                    continue
        if "Power_On_Hours" in line or "Power On Hours" in line:
            parts = line.split()
            for part in reversed(parts):
                try:
                    val = int(part)
                    data["power_on_hours"] = val
                    break
                except ValueError:
                    continue
    return data


def parse_wmi_smart(output: str) -> Dict:
    """Parse WMI MSStorageDriver_ATAPISmartData vendor specific bytes."""
    data = {}
    lines = output.strip().splitlines()
    i = 0
    while i < len(lines) - 1:
        instance = lines[i].strip()
        hex_bytes = lines[i + 1].strip().split()
        i += 2
        # Parse each attribute (12 bytes per attribute)
        for j in range(0, len(hex_bytes), 12):
            chunk = hex_bytes[j:j+12]
            if len(chunk) < 12:
                break
            attr_id = int(chunk[0], 16)
            flags = int(chunk[1], 16)
            value = int(chunk[2], 16)
            worst = int(chunk[3], 16)
            raw = int("".join(chunk[4:12][::-1]), 16)  # Little-endian
            if attr_id == 241:  # Total_LBAs_Written
                data["total_lbas_written"] = raw
            elif attr_id == 233:  # Media Wearout Indicator
                data["wear_percent"] = 100 - value  # value is remaining %
            elif attr_id == 194:  # Temperature
                data["temperature_c"] = raw
            elif attr_id == 9:  # Power On Hours
                data["power_on_hours"] = raw
    return data


def get_total_writes_auto(ssd_info: Dict) -> Optional[float]:
    """Try to auto-detect total host writes in TB. Returns TB or None."""
    system = platform.system()
    smart = None
    
    if system == "Windows":
        # Try WMI first (native, no tools needed)
        smart = get_smart_data_wmi()
        # Fallback to smartctl if available
        if not smart or "total_lbas_written" not in smart:
            smart = get_smart_data_smartctl()
    else:
        # Linux/macOS: use smartctl
        smart = get_smart_data_smartctl()
    
    if smart and "total_lbas_written" in smart:
        # LBA is typically 512 bytes
        total_bytes = smart["total_lbas_written"] * 512
        total_tb = total_bytes / (1024 ** 4)
        print(f"\n  ✅ Auto-detected total writes: {total_tb:.2f} TB")
        if "wear_percent" in smart:
            print(f"  📊 Media wear indicator: {smart['wear_percent']}% used")
        if "temperature_c" in smart:
            print(f"  🌡️  Temperature: {smart['temperature_c']}°C")
        if "power_on_hours" in smart:
            print(f"  ⏱️  Power-on hours: {smart['power_on_hours']}")
        return total_tb
    
    return None

def get_ssd_info() -> Dict:
    """Main SSD detection"""
    print("\n" + "=" * 60)
    print("  🔍 DETECTING SSD HARDWARE")
    print("=" * 60)
    
    system = platform.system()
    ssd_info = None
    
    if system == "Windows":
        print("  Running Windows detection...")
        ssd_info = detect_ssd_windows()
    
    if not ssd_info or not ssd_info.get("model"):
        print("\n  ⚠️ Could not auto-detect SSD")
        print("  Enter your SSD model manually (e.g., Samsung 980 Pro, WD Blue)")
        model = input("\n  ➡️ SSD Model: ").strip()
        if not model:
            model = "Unknown SSD"
        ssd_info = {"model": model, "size_gb": 0}
    else:
        print(f"\n  ✅ Detected: {ssd_info['model']}")
        if ssd_info.get('size_gb', 0) > 0:
            print(f"  📀 Capacity: {ssd_info['size_gb']:.0f} GB")
    
    return ssd_info

# TBW Database — per-TB endurance ratings from manufacturer datasheets
# TBW scales linearly with capacity: total_tbw = per_tb * capacity_tb
TBW_DB = {
    # Newer drives (2023-2025)
    "SAMSUNG 9100 PRO": {"per_tb": 600, "capacities": [1000, 2000, 4000, 8000]},
    "WD BLACK SN850X": {"per_tb": 600, "capacities": [1000, 2000, 4000, 8000]},
    "CRUCIAL T700": {"per_tb": 600, "capacities": [1000, 2000, 4000]},
    "KINGSTON KC3000": {"per_tb": 800, "capacities": [512, 1000, 2000, 4000]},
    # Established models
    "SAMSUNG 870 EVO": {"per_tb": 600, "capacities": [250, 500, 1000, 2000, 4000]},
    "SAMSUNG 860 EVO": {"per_tb": 600, "capacities": [250, 500, 1000, 2000, 4000]},
    "SAMSUNG 970 EVO": {"per_tb": 600, "capacities": [250, 500, 1000, 2000]},
    "SAMSUNG 980 PRO": {"per_tb": 600, "capacities": [250, 500, 1000, 2000]},
    "SAMSUNG 990 PRO": {"per_tb": 600, "capacities": [250, 500, 1000, 2000, 4000]},
    "SAMSUNG 850 EVO": {"per_tb": 600, "capacities": [120, 250, 500, 1000, 2000]},
    "WD BLUE": {"per_tb": 400, "capacities": [250, 500, 1000, 2000]},
    "WD BLACK SN770": {"per_tb": 600, "capacities": [250, 500, 1000, 2000]},
    "WD BLACK SN850": {"per_tb": 700, "capacities": [500, 1000, 2000]},
    "CRUCIAL MX500": {"per_tb": 360, "capacities": [250, 500, 1000, 2000]},
    "CRUCIAL P3": {"per_tb": 440, "capacities": [500, 1000, 2000]},
    "CRUCIAL P5": {"per_tb": 600, "capacities": [500, 1000, 2000]},
    "KINGSTON A400": {"per_tb": 500, "capacities": [120, 240, 480, 960]},
    "KINGSTON FURY": {"per_tb": 1000, "capacities": [500, 1000, 2000]},
    "SEAGATE FIRECUDA 520": {"per_tb": 800, "capacities": [500, 1000, 2000]},
    "SK HYNIX GOLD P31": {"per_tb": 750, "capacities": [500, 1000, 2000]},
    "INTEL 660P": {"per_tb": 400, "capacities": [512, 1024, 2048]},
    "INTEL 670P": {"per_tb": 600, "capacities": [500, 1000, 2000]},
    "SABRENT ROCKET": {"per_tb": 700, "capacities": [500, 1000, 2000]},
    "CORSAIR MP600": {"per_tb": 900, "capacities": [500, 1000, 2000, 4000]},
    "TEAMGROUP MP33": {"per_tb": 400, "capacities": [500, 1000, 2000]},
    "PNY CS900": {"per_tb": 200, "capacities": [120, 240, 480, 960]},
}

def get_tbw(model: str, size_gb: float = 0) -> float:
    """Get TBW rating from database using per-TB scaling, or estimate by capacity."""
    model_upper = model.upper()

    for key, info in TBW_DB.items():
        if key in model_upper:
            per_tb = info["per_tb"]
            if size_gb > 0:
                return per_tb * size_gb / 1000
            return per_tb * 1000 / 1000  # default to 1 TB baseline

    # Estimate by capacity if model not found
    if size_gb > 0:
        if size_gb <= 256: return 150
        elif size_gb <= 512: return 300
        elif size_gb <= 1024: return 600
        elif size_gb <= 2048: return 1200
        else: return 2400

    # Default fallback
    return 300

def main():
    # Get the script's directory for saving reports
    script_dir = os.path.dirname(os.path.abspath(__file__))
    
    print("=" * 60)
    print("  💾 SSD LIFESPAN ANALYZER")
    print("  Estimate remaining life of your SSD")
    print("=" * 60)
    print(f"\n  📁 Script location: {script_dir}")
    
    # Step 1: Detect SSD
    ssd = get_ssd_info()
    model = ssd.get("model", "Unknown")
    size_gb = ssd.get("size_gb", 0)
    
    # Step 2: Get TBW rating
    tbw = get_tbw(model, size_gb)
    print(f"\n  📋 Endurance Rating: {tbw} TBW")
    print(f"     (Total Bytes Written - manufacturer warranty limit)")
    
    # Step 3: Get writes so far (try auto-detect first)
    print("\n" + "=" * 60)
    print("  📊 HOST WRITES INPUT")
    print("=" * 60)
    print("  Attempting to auto-read SMART data...")
    
    auto_writes_tb = get_total_writes_auto(ssd)
    
    if auto_writes_tb is not None:
        writes_tb = auto_writes_tb
        use_auto = input("  ➡️ Use auto-detected value? (Y/n): ").strip().lower()
        if use_auto == 'n' or use_auto == 'no':
            auto_writes_tb = None
    
    if auto_writes_tb is None:
        print("  Enter total data written to your SSD so far.")
        print("  If unknown, you can:")
        print("    - Install CrystalDiskInfo to check")
        print("    - Check your SSD manufacturer's software")
        print("    - Enter 0 if you don't know")
        print()
        
        while True:
            try:
                writes_input = input("  ➡️ Total writes so far (in TB, e.g., 12.5): ")
                if not writes_input:
                    writes_tb = 0
                    print("  ℹ️ Assuming 0 TB written")
                    break
                writes_tb = float(writes_input)
                if writes_tb < 0:
                    print("  ❌ Please enter a positive number")
                    continue
                break
            except ValueError:
                print("  ❌ Invalid input. Please enter a number (e.g., 12.5)")
    
    # Step 4: Usage pattern
    print("\n" + "=" * 60)
    print("  ⚙️ USAGE PATTERN")
    print("=" * 60)
    print("  Select your typical daily write amount:")
    print("    [1] Light (10 GB/day) - Web browsing, office work")
    print("    [2] Medium (20 GB/day) - Gaming, content creation")
    print("    [3] Heavy (50 GB/day) - Video editing, servers")
    print("    [4] Custom - Enter your own value")
    print()
    
    while True:
        choice = input("  ➡️ Enter choice (1-4) [2]: ").strip()
        if choice == "":
            daily_gb = 20
            break
        elif choice == "1":
            daily_gb = 10
            break
        elif choice == "2":
            daily_gb = 20
            break
        elif choice == "3":
            daily_gb = 50
            break
        elif choice == "4":
            try:
                daily_gb = float(input("  ➡️ Enter daily writes in GB: "))
                if daily_gb > 0:
                    break
                else:
                    print("  ❌ Please enter a positive number")
            except ValueError:
                print("  ❌ Invalid input")
        else:
            print("  ❌ Invalid choice. Enter 1, 2, 3, or 4")
    
    # Step 5: Calculate
    remaining_tb = tbw - writes_tb
    yearly_writes_tb = (daily_gb * 365) / 1024
    
    if yearly_writes_tb > 0 and remaining_tb > 0:
        years_left = remaining_tb / yearly_writes_tb
    else:
        years_left = 0
    
    # Step 6: Display results
    print("\n" + "=" * 60)
    print("  📊 RESULTS")
    print("=" * 60)
    print(f"  SSD Model:        {model}")
    print(f"  Endurance (TBW):  {tbw} TB")
    print(f"  Writes so far:    {writes_tb:.1f} TB")
    print(f"  Remaining TBW:    {remaining_tb:.1f} TB")
    print(f"  Daily usage:      {daily_gb} GB/day")
    print(f"  Yearly writes:    {yearly_writes_tb:.1f} TB/year")
    print("-" * 60)
    
    if remaining_tb <= 0:
        print("  ⚠️  STATUS: ENDURANCE EXCEEDED!")
        print("  ⚠️  Your SSD has exceeded its rated endurance.")
        print("  ⚠️  Consider backing up data and replacing the drive.")
    elif years_left < 1:
        print(f"  ⚠️  ESTIMATED LIFESPAN: {years_left * 12:.0f} MONTHS")
    elif years_left < 3:
        print(f"  📍 ESTIMATED LIFESPAN: {years_left:.1f} YEARS")
    elif years_left < 10:
        print(f"  ✅ ESTIMATED LIFESPAN: {years_left:.1f} YEARS")
    else:
        print(f"  ✅ ESTIMATED LIFESPAN: {years_left:.1f} YEARS (Excellent health)")
    
    print("=" * 60)
    
    # Health assessment
    print("\n  💡 HEALTH ASSESSMENT:")
    if remaining_tb > tbw * 0.8:
        print("     ✅ Excellent - Drive is nearly new")
    elif remaining_tb > tbw * 0.5:
        print("     ✅ Good - Drive has plenty of life left")
    elif remaining_tb > tbw * 0.2:
        print("     ⚠️ Moderate - Consider monitoring writes")
    elif remaining_tb > 0:
        print("     ⚠️ Low - Drive approaching end of warranty life")
    else:
        print("     ❌ Critical - Replace drive soon")
    
    # Tips
    print("\n  💡 TIPS TO EXTEND SSD LIFE:")
    print("     • Move temp files to HDD")
    print("     • Reduce browser cache size")
    print("     • Disable hibernation if not needed")
    print("     • Keep 20% free space for wear leveling")
    
    # Save report
    print("\n" + "-" * 60)
    save = input("  💾 Save report to file? (y/n): ").strip().lower()
    if save == 'y' or save == 'yes':
        filename = os.path.join(script_dir, f"ssd_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
        with open(filename, 'w') as f:
            f.write("=" * 60 + "\n")
            f.write(f"SSD LIFESPAN REPORT\n")
            f.write(f"Generated: {datetime.now()}\n")
            f.write("=" * 60 + "\n")
            f.write(f"SSD Model: {model}\n")
            f.write(f"TBW Rating: {tbw} TB\n")
            f.write(f"Total Writes: {writes_tb:.1f} TB\n")
            f.write(f"Remaining TBW: {remaining_tb:.1f} TB\n")
            f.write(f"Daily Usage: {daily_gb} GB/day\n")
            f.write(f"Estimated Lifespan: {years_left:.1f} years\n")
            f.write("=" * 60 + "\n")
        print(f"  ✅ Report saved to: {filename}")
    
    print("\n" + "=" * 60)
    print("  Thank you for using SSD Lifespan Analyzer!")
    print("=" * 60)
    input("\n  Press Enter to exit...")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n  Cancelled by user.")
        input("\n  Press Enter to exit...")
    except Exception as e:
        print(f"\n  ❌ Unexpected error: {e}")
        input("\n  Press Enter to exit...")