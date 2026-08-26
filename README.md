# MAC Sentinel Enterprise

A robust, multi-interface MAC address spoofing and privacy daemon for Linux. **MAC Sentinel** allows you to change MAC addresses on the fly, mimic legitimate hardware vendors (OUI spoofing), and run continuous 24/7 background rotations using native `systemd` template services.

---

## Features

- **Multi-Interface Support:** Control individual interfaces (`eth0`, `wlan0`) or target all interfaces at once (`--all`).
- **Vendor & Device Spoofing:** Generate valid MAC addresses mimicking Cisco, Apple, Samsung, MikroTik, Intel, Dell, and virtual environments (VMware, VirtualBox).
- **Background Daemon (`systemd`):** Install and run automated rotation services per interface that persist across reboots.
- **Factory MAC Recovery:** Detects and safely restores original permanent hardware addresses using `ethtool` and `/sys/class/net`.
- **Zero Dependencies:** Built entirely with standard Python libraries. No extra `pip` packages required.
- **Graceful Shutdown:** Catches system signals (`SIGINT`, `SIGTERM`) to restore original MAC addresses automatically when stopped.

---

## Prerequisites

- **Operating System:** Linux (Parrot OS, Kali, Ubuntu, Debian, Arch, Mint, etc.)
- **Python Version:** Python 3.8+
- **Privileges:** Root / `sudo` access (required for changing network interface properties)

---

## Installation

1. Clone this repository:
   ```bash
   git clone https://github.com/your-username/mac-sentinel.git
   cd mac-sentinel
   ```

2. Make the script executable:
   ```bash
   chmod +x mac_sentinel.py
   ```

---

## Usage Guide

### 1. List Network Interfaces
Display all interfaces along with their current and permanent factory MAC addresses:
```bash
sudo python3 mac_sentinel.py -l
```

### 2. Quick Random MAC Change
Assign a random standard MAC address to an interface:
```bash
sudo python3 mac_sentinel.py -i eth0 -r
```
Or apply to all active interfaces at once:
```bash
sudo python3 mac_sentinel.py --all -r
```

### 3. Vendor-Specific Spoofing
Spoof an address belonging to a specific hardware vendor:
```bash
# Spoof as an Apple device
sudo python3 mac_sentinel.py -i wlan0 -v apple

# Spoof as a Cisco router
sudo python3 mac_sentinel.py -i eth0 -v cisco
```
**Supported vendors:** `apple`, `samsung`, `xiaomi`, `cisco`, `mikrotik`, `tp-link`, `huawei`, `intel`, `dell`, `hp`, `vmware`, `virtualbox`, `qemu_kvm`.

### 4. Device Category Profiles
Generate addresses based on device categories:
```bash
# Available profiles: router, mobile, workstation, virtual
sudo python3 mac_sentinel.py -i eth0 -p workstation
```

### 5. Set a Specific Custom MAC
```bash
sudo python3 mac_sentinel.py -i eth0 -m 00:11:22:33:44:55
```

### 6. Restore Original Hardware MAC
Restore an interface back to its factory-burned address:
```bash
sudo python3 mac_sentinel.py -i eth0 --restore
```
Or restore all interfaces:
```bash
sudo python3 mac_sentinel.py --all --restore
```

---

## Background Daemon (24/7 Automation)

You can run continuous MAC rotation in the background using Linux `systemd`.

### Install Background Service
Rotate MAC addresses automatically every X seconds (e.g., every 300 seconds):
```bash
# Single interface
sudo python3 mac_sentinel.py -i wlan0 --install-daemon 300 -v apple

# Multiple interfaces at once
sudo python3 mac_sentinel.py -i eth0 wlan0 --install-daemon 600
```

### Check Service Status
```bash
sudo systemctl status mac-sentinel@wlan0.service
```

### View Live Logs
```bash
tail -f /var/log/mac_sentinel.log
```

### Stop and Uninstall Service
```bash
sudo python3 mac_sentinel.py -i wlan0 --uninstall-daemon
```

---

## Command Reference

| Flag | Argument | Description |
| :--- | :--- | :--- |
| `-l`, `--list` | *None* | List interfaces, active MACs, and factory MACs. |
| `-i`, `--interface` | `IFACE [IFACE ...]` | Specify one or more target network interfaces. |
| `--all` | *None* | Target all available interfaces. |
| `-r`, `--random` | *None* | Set a valid random MAC address. |
| `-v`, `--vendor` | `NAME` | Set a MAC address from a specific vendor. |
| `-p`, `--profile` | `CATEGORY` | Set a MAC from a category (`router`, `mobile`, `workstation`, `virtual`). |
| `-m`, `--mac` | `XX:XX:XX:XX:XX:XX` | Assign an explicit MAC address. |
| `--restore` | *None* | Restore the permanent hardware MAC address. |
| `--rotate` | `SECONDS` | Run live continuous rotation in foreground. |
| `--install-daemon` | `SECONDS` | Install and start background `systemd` service. |
| `--uninstall-daemon`| *None* | Stop and remove the `systemd` service. |

---

## Security & Ethical Use Notice

This tool is designed for educational purposes, authorized penetration testing, and personal privacy auditing on networks you own or have explicit permission to test. Always comply with local laws and network policies.

---

## License

This project is licensed under the [MIT License](LICENSE).
