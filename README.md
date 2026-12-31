# V2Ray Tester Pro

![Version](https://img.shields.io/badge/version-5.3.0-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)

**V2Ray Tester Pro** is an advanced, enterprise-grade tool for testing, filtering, and managing V2Ray/Xray configurations. It allows you to scan thousands of subscription links, verify their connectivity, measure speed (ping/download/upload), and export the working configurations.

## 🚀 New in v5.3.0

- **Import subscriptions locally**: Paste links or Base64 subscriptions, or import bounded UTF-8 text files; duplicate links are removed before testing.
- **Manage results**: Search, filter by protocol, sort numeric measurements, inspect result details, copy multiple links, and remove selected results.
- **Export reliably**: Save selected or all results as JSON, or generate the supported subscription formats.
- **Faster scanning UI**: Table sorting and filter refreshes are deferred while results stream in, keeping large scans more responsive.

## 🚀 New in v5.2.0

- **Offline config validation**: Check a local Xray JSON file's structure and security policy without starting Xray or making network requests.
- **Actionable diagnostics**: Reports malformed inbounds/outbounds, blocked payloads, and blacklisted server addresses.
- **Safer startup**: Source-list updates are skipped during validation and version/help commands.

### Validate a local config (offline)

```bash
python main.py --validate-config path/to/config.json
python main.py --version
```

Validation is structural and policy-based; it does not prove that a remote server is reachable or that every option is accepted by a particular Xray-core build.

## ✨ Features

- **Protocol Support**: VMess, VLESS, Trojan, Shadowsocks.
- **High Performance**: Asynchronous testing engine capable of handling thousands of configs.
- **Smart Filtering**: Automatically removes duplicates and invalid configurations.
- **Security**: Built-in security validator to block malicious payloads.
- **GeoIP**: Detects server location (Country).
- **Export**: Save results to JSON or copy directly to clipboard.

## 🛠️ Installation

### Prerequisites
- Windows 10/11 (64-bit)
- [Python 3.11+](https://www.python.org/downloads/) (if running from source)

### Running the Executable
1. Download the latest `V2Ray-Tester-Pro.exe` from the [Releases](https://github.com/yourusername/V2ray-Tester-Pro/releases) page.
2. Ensure `xray.exe` and `geoip.dat` are in the same folder (or let the app download them).
3. Run the application.
   > **Note:** If you see a "Windows protected your PC" warning, click **More info** and then **Run anyway**. This happens because the app does not have a paid digital signature yet.

### Running from Source
1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/V2ray-Tester-Pro.git
   cd V2ray-Tester-Pro
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the application:
   ```bash
   python main.py
   ```

## 📖 Usage Guide

### Dashboard
The **Dashboard** gives you a quick overview of the current session. It shows the total number of configurations loaded and how many are currently working.

### Scan & Test
1. Go to the **Scan & Test** tab.
2. Paste V2Ray/Xray URIs or a Base64 subscription, or use **Import text file** for a local subscription file.
3. Review the staged links, remove entries if needed, then click **Start New Scan**. The application also fetches configurations from the defined sources.
4. Watch the progress bar and status log.

### Results
1. Go to the **Results Table** tab to see the working configurations.
2. **Right-click** on any row to:
   - **Copy Link**: Copy the `vless://` or `vmess://` link to your clipboard.
   - **Show QR Code**: Display a QR code to scan with your mobile V2Ray client (e.g., v2rayNG, Streisand).
3. Search/filter results, double-click a row to inspect its details, or export selected/all tested results as JSON.

## 🏗️ Building from Source

To create a standalone `.exe` file:

1. Install PyInstaller:
   ```bash
   pip install pyinstaller
   ```
2. Run the build command:
   ```bash
   pyinstaller build.spec --clean --noconfirm
   ```
3. The executable will be generated in the `dist/` folder.

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
