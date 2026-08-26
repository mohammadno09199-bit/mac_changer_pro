#!/usr/bin/env python3
"""
MAC Sentinel Enterprise - Multi-Interface Continuous Linux MAC Daemon & Privacy Utility
Author: Mohammad Nouri
License: MIT
"""

from __future__ import annotations

import argparse
import logging
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

LOG_FILE = Path("/var/log/mac_sentinel.log") if os.geteuid() == 0 else Path("mac_sentinel.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOG_FILE, encoding="utf-8")
    ]
)
logger = logging.getLogger("MACSentinel")

DEVICE_PROFILES: Dict[str, Dict[str, List[str]]] = {
    "router": {
        "cisco": ["00:00:0C", "00:01:42", "00:1B:D4", "70:10:5C"],
        "mikrotik": ["48:8F:5A", "64:D1:54", "CC:2D:E0", "D4:CA:6D"],
        "tp-link": ["00:19:E0", "50:C7:BF", "E8:48:B8", "EC:08:6B"],
        "huawei": ["00:18:82", "04:25:C5", "48:46:FB", "70:72:3C"]
    },
    "mobile": {
        "apple": ["00:03:93", "00:17:F2", "3C:07:54", "AC:BC:32", "F4:F1:5A"],
        "samsung": ["00:07:AB", "14:49:E0", "48:44:F7", "94:63:72"],
        "xiaomi": ["18:59:36", "64:09:80", "7C:49:EB", "AC:C1:EE"]
    },
    "workstation": {
        "intel": ["00:02:B3", "00:13:E8", "A4:4C:C8", "68:05:CA"],
        "dell": ["00:06:5B", "00:14:22", "18:66:DA", "B8:AC:6F"],
        "hp": ["00:08:02", "3C:D9:2B", "9C:8E:99", "A0:D3:C1"]
    },
    "virtual": {
        "vmware": ["00:05:69", "00:0C:29", "00:50:56"],
        "virtualbox": ["08:00:27"],
        "qemu_kvm": ["52:54:00"]
    }
}

MAC_REGEX = re.compile(r"^([0-9A-Fa-f]{2}[:-]){5}([0-9A-Fa-f]{2})$")


class NetworkDeviceManager:
    """مدیریت کارت‌های شبکه در لینوکس."""

    @staticmethod
    def check_root() -> None:
        if os.geteuid() != 0:
            logger.error("Root privileges required! Please run with: sudo python3 mac_sentinel.py ...")
            sys.exit(1)

    @staticmethod
    def get_interfaces() -> List[str]:
        sys_net = Path("/sys/class/net")
        if not sys_net.exists():
            return []
        return [f.name for f in sys_net.iterdir() if f.name != "lo"]

    @staticmethod
    def get_current_mac(interface: str) -> Optional[str]:
        try:
            res = subprocess.run(["ip", "link", "show", interface], capture_output=True, text=True, check=False)
            if res.returncode != 0:
                return None
            m = re.search(r"link/ether\s+([0-9a-fA-F:]{17})", res.stdout)
            return m.group(1).lower() if m else None
        except OSError:
            return None

    @staticmethod
    def get_permanent_mac(interface: str) -> Optional[str]:
        if shutil.which("ethtool"):
            try:
                res = subprocess.run(["ethtool", "-P", interface], capture_output=True, text=True, check=False)
                m = re.search(r"Permanent address:\s+([0-9a-fA-F:]{17})", res.stdout)
                if m and m.group(1) != "00:00:00:00:00:00":
                    return m.group(1).lower()
            except OSError:
                pass

        perm_path = Path(f"/sys/class/net/{interface}/address")
        if perm_path.exists():
            try:
                val = perm_path.read_text().strip().lower()
                if MAC_REGEX.fullmatch(val):
                    return val
            except OSError:
                pass
        return None

    @staticmethod
    def manage_network_manager(interface: str, action: str = "unmanage") -> None:
        if not shutil.which("nmcli"):
            return
        state = "no" if action == "unmanage" else "yes"
        try:
            subprocess.run(["nmcli", "device", "set", interface, "managed", state], capture_output=True, check=False)
        except OSError:
            pass

    @classmethod
    def apply_mac(cls, interface: str, new_mac: str) -> bool:
        new_mac = new_mac.lower()
        cls.manage_network_manager(interface, "unmanage")
        try:
            subprocess.run(["ip", "link", "set", "dev", interface, "down"], check=True, capture_output=True)
            subprocess.run(["ip", "link", "set", "dev", interface, "address", new_mac], check=True, capture_output=True)
            subprocess.run(["ip", "link", "set", "dev", interface, "up"], check=True, capture_output=True)
            cls.manage_network_manager(interface, "manage")
            return True
        except subprocess.CalledProcessError as err:
            logger.error(f"Kernel error changing MAC on {interface}: {err}")
            subprocess.run(["ip", "link", "set", "dev", interface, "up"], check=False)
            cls.manage_network_manager(interface, "manage")
            return False


class MACGenerator:
    """موتور تولید مک‌آدرس‌های استاندارد."""

    @staticmethod
    def generate_random() -> str:
        first = random.choice([0x02, 0x06, 0x0A, 0x0E])
        tail = [random.randint(0x00, 0xFF) for _ in range(5)]
        return ":".join(f"{b:02x}" for b in [first] + tail)

    @staticmethod
    def generate_from_profile(profile_type: Optional[str] = None, vendor: Optional[str] = None) -> str:
        ouis: List[str] = []
        if vendor:
            for vendors in DEVICE_PROFILES.values():
                if vendor.lower() in vendors:
                    ouis.extend(vendors[vendor.lower()])
        elif profile_type and profile_type.lower() in DEVICE_PROFILES:
            for v_ouis in DEVICE_PROFILES[profile_type.lower()].values():
                ouis.extend(v_ouis)
        else:
            for p in DEVICE_PROFILES.values():
                for v_ouis in p.values():
                    ouis.extend(v_ouis)

        if not ouis:
            return MACGenerator.generate_random()

        oui = random.choice(ouis)
        suffix = [random.randint(0x00, 0xFF) for _ in range(3)]
        return f"{oui}:{':'.join(f'{b:02x}' for b in suffix)}".lower()


class SystemdTemplateDaemonManager:
    """مدیریت چندگانه سرویس‌ها با استفاده از الگوی Systemd Template (@)."""

    TEMPLATE_SERVICE_PATH = Path("/etc/systemd/system/mac-sentinel@.service")

    @classmethod
    def install_template(cls) -> None:
        """ساخت فایل تمپلیت عمومی systemd."""
        script_path = Path(__file__).resolve()
        python_bin = sys.executable

        service_template = f"""[Unit]
Description=MAC Sentinel Daemon for Network Interface %I
After=network.target network-online.target
Wants=network-online.target

[Service]
Type=simple
ExecStart={python_bin} {script_path} -i %I --rotate 300
Restart=always
RestartSec=15
KillMode=mixed
TimeoutStopSec=10
StandardOutput=append:{LOG_FILE}
StandardError=append:{LOG_FILE}

[Install]
WantedBy=multi-user.target
"""
        cls.TEMPLATE_SERVICE_PATH.write_text(service_template)
        subprocess.run(["systemctl", "daemon-reload"], check=True)

    @classmethod
    def enable_for_interfaces(cls, interfaces: List[str], interval: int, vendor: Optional[str], profile: Optional[str]) -> None:
        NetworkDeviceManager.check_root()
        cls.install_template()

        script_path = Path(__file__).resolve()
        python_bin = sys.executable

        for iface in interfaces:
            # ایجاد سرویس اختصاصی برای اینترفیس با پارامترهای سفارشی
            cmd_args = f"{python_bin} {script_path} -i {iface} --rotate {interval}"
            if vendor:
                cmd_args += f" -v {vendor}"
            elif profile:
                cmd_args += f" -p {profile}"

            custom_service = Path(f"/etc/systemd/system/mac-sentinel@{iface}.service")
            content = f"""[Unit]
Description=MAC Sentinel Background Daemon for {iface}
After=network.target

[Service]
Type=simple
ExecStart={cmd_args}
Restart=always
RestartSec=15
KillMode=mixed
TimeoutStopSec=10
StandardOutput=append:{LOG_FILE}
StandardError=append:{LOG_FILE}

[Install]
WantedBy=multi-user.target
"""
            custom_service.write_text(content)
            service_name = f"mac-sentinel@{iface}.service"
            subprocess.run(["systemctl", "daemon-reload"], check=True)
            subprocess.run(["systemctl", "enable", service_name], check=True)
            subprocess.run(["systemctl", "restart", service_name], check=True)
            logger.info(f"[+] Started independent background service for [{iface}] (Interval: {interval}s)")

    @classmethod
    def disable_for_interfaces(cls, interfaces: List[str]) -> None:
        NetworkDeviceManager.check_root()
        for iface in interfaces:
            service_name = f"mac-sentinel@{iface}.service"
            subprocess.run(["systemctl", "stop", service_name], check=False)
            subprocess.run(["systemctl", "disable", service_name], check=False)
            svc_file = Path(f"/etc/systemd/system/{service_name}")
            if svc_file.exists():
                svc_file.unlink()
            logger.info(f"[+] Stopped and removed daemon for [{iface}]")
        subprocess.run(["systemctl", "daemon-reload"], check=False)


def display_interfaces_table() -> None:
    ifaces = NetworkDeviceManager.get_interfaces()
    print("\n" + "=" * 75)
    print(f"{'Interface':<15} | {'Current MAC':<20} | {'Permanent (Hardware) MAC':<25}")
    print("=" * 75)
    for i in ifaces:
        c_mac = NetworkDeviceManager.get_current_mac(i) or "N/A"
        p_mac = NetworkDeviceManager.get_permanent_mac(i) or "Unknown/Virtual"
        print(f"{i:<15} | {c_mac:<20} | {p_mac:<25}")
    print("=" * 75 + "\n")


def rotate_mode_multi(interfaces: List[str], interval: int, vendor: Optional[str], profile: Optional[str]) -> None:
    """چرخش همزمان مک روی تمام اینترفیس‌های انتخاب شده."""
    NetworkDeviceManager.check_root()
    original_macs: Dict[str, str] = {}
    for i in interfaces:
        orig = NetworkDeviceManager.get_permanent_mac(i) or NetworkDeviceManager.get_current_mac(i)
        if orig:
            original_macs[i] = orig

    logger.info(f"Starting Multi-Interface Rotation on {interfaces} every {interval}s.")

    def safe_exit(sig: Any, frame: Any) -> None:
        logger.info(f"\n[!] Signal received ({sig}). Restoring original MAC addresses before exit...")
        for iface, orig_mac in original_macs.items():
            NetworkDeviceManager.apply_mac(iface, orig_mac)
            logger.info(f"[+] Restored [{iface}] -> {orig_mac}")
        sys.exit(0)

    signal.signal(signal.SIGINT, safe_exit)
    signal.signal(signal.SIGTERM, safe_exit)

    while True:
        for iface in interfaces:
            target = MACGenerator.generate_from_profile(profile, vendor)
            if NetworkDeviceManager.apply_mac(iface, target):
                logger.info(f"[+] Rotated [{iface}] -> {target}")
        time.sleep(interval)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="MAC Sentinel Enterprise: Multi-Interface 24/7 Background MAC Management Engine."
    )
    parser.add_argument("-l", "--list", action="store_true", help="List all network interfaces and hardware MACs.")
    parser.add_argument("-i", "--interface", nargs="+", help="Target interface(s) (e.g. eth0 wlan0).")
    parser.add_argument("--all", action="store_true", help="Target all available active network interfaces.")
    parser.add_argument("-m", "--mac", help="Assign a specific custom MAC (Single interface only).")
    parser.add_argument("-r", "--random", action="store_true", help="Assign a random standard MAC address.")
    parser.add_argument("-v", "--vendor", help="Vendor name (cisco, apple, samsung, mikrotik, intel, etc.).")
    parser.add_argument("-p", "--profile", choices=list(DEVICE_PROFILES.keys()), help="Profile category (router, mobile, workstation, virtual).")
    parser.add_argument("--restore", action="store_true", help="Restore target interfaces to factory permanent MACs.")
    parser.add_argument("--rotate", type=int, metavar="SEC", help="Rotate MAC continuously every X seconds.")

    # سرویس‌های پس‌زمینه مجزا برای چند کارت شبکه
    parser.add_argument("--install-daemon", type=int, metavar="INTERVAL_SEC", help="Install & run independent background daemon for target interfaces.")
    parser.add_argument("--uninstall-daemon", action="store_true", help="Stop and remove daemon services for target interfaces.")

    args = parser.parse_args()

    if args.list:
        display_interfaces_table()
        return

    # مشخص کردن کارت‌های شبکه هدف
    target_interfaces: List[str] = []
    if args.all:
        target_interfaces = NetworkDeviceManager.get_interfaces()
    elif args.interface:
        target_interfaces = args.interface

    if not target_interfaces:
        parser.print_help()
        print("\n[!] Error: Please specify at least one interface with -i or use --all.")
        sys.exit(1)

    # مدیریت دیمن پس‌زمینه
    if args.uninstall_daemon:
        SystemdTemplateDaemonManager.disable_for_interfaces(target_interfaces)
        return

    if args.install_daemon:
        SystemdTemplateDaemonManager.enable_for_interfaces(
            target_interfaces, args.install_daemon, args.vendor, args.profile
        )
        return

    # چرخش پیوسته در ترمینال
    if args.rotate:
        rotate_mode_multi(target_interfaces, args.rotate, args.vendor, args.profile)
        return

    # بازگردانی به مک اصلی
    if args.restore:
        NetworkDeviceManager.check_root()
        for iface in target_interfaces:
            orig = NetworkDeviceManager.get_permanent_mac(iface)
            if orig and NetworkDeviceManager.apply_mac(iface, orig):
                logger.info(f"[+] Restored [{iface}] -> {orig}")
        return

    # تغییر مک یک‌باره
    if args.mac:
        if len(target_interfaces) > 1:
            logger.error("A single specific MAC (-m) cannot be assigned to multiple interfaces simultaneously.")
            sys.exit(1)
        if not MAC_REGEX.fullmatch(args.mac.strip()):
            logger.error("Invalid MAC format.")
            sys.exit(1)
        target = args.mac.strip().lower()
        NetworkDeviceManager.check_root()
        NetworkDeviceManager.apply_mac(target_interfaces[0], target)
        logger.info(f"[+] Interface {target_interfaces[0]} set to {target}")
        return

    if args.random or args.vendor or args.profile:
        NetworkDeviceManager.check_root()
        for iface in target_interfaces:
            new_mac = MACGenerator.generate_from_profile(args.profile, args.vendor)
            if NetworkDeviceManager.apply_mac(iface, new_mac):
                logger.info(f"[+] Set [{iface}] -> {new_mac}")


if __name__ == "__main__":
    main()
