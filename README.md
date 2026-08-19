# NotyBot 🤖

A secure, lightweight Telegram bot designed to monitor Linux home servers on Raspberry Pis. NotyBot acts as a small personal Site Reliability tool, offering on-demand system checks and proactive background alerts for hardware health, network changes, and critical services.

---

## 🌟 Features

* **Proactive Alerts:** Runs background jobs to notify you immediately if:
  * Your public IP address changes (and updated your associated DuckDNS)
  * The CPU overheats or experiences thermal/power throttling
  * Storage drives drop below critical thresholds
  * Monitored system services go down
* **On-Demand System Dashboard:** Check CPU temp, RAM usage, storage space, and uptime at a glance
* **Service Watchdog:** Check the active status of systemd services like SSH or WireGuard
* **Network & Security:** View your current public IP, track WireGuard VPN data usage, and see the last 5 successful SSH logins
* **Zero-Privilege:** Designed to run safely without requiring root/sudo permissions

## 📱 Bot Commands

* `/help` - View the command menu
* `/sysinfo` - Check system health (Temp, RAM, Disk, Uptime)
* `/services` - Check the status of your Watchlist services
* `/now` - Fetch current Public IP
* `/traffic` - View total WireGuard (wg0) data usage
* `/logins` - View the last 5 successful SSH logins
* `/id` - Helper command to fetch your Chat ID during initial setup

## 🛠 Prerequisites

* Python 3.9+
* A Telegram Bot Token (from [@BotFather](https://t.me/BotFather))
* Your Telegram Chat ID (to securely restrict who can talk to the bot)
* A Linux environment (Raspberry Pi OS / Debian)

## 🚀 Installation

**1. Clone the repository:**

```sh
git clone [https://github.com/tsumarios/NotyBot.git](https://github.com/tsumarios/NotyBot.git) ~/notybot
cd ~/notybot
```

**2. Create a virtual environment and install dependencies:**

```sh
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

**3. Configure the Bot:**

Open `main.py` and update the configuration section at the top of the file:

```python
TOKEN = "YOUR_BOT_TOKEN_HERE"
CHAT_IDS = {123456789, 987654321}  # Add your Telegram Chat ID(s) here
DNS_DOMAIN = "<dns_domain_here>"    # Add DuckDNS domain here
DNS_TOKEN = "<dns_token_here>"  # Add DuckDNS token here
WATCHLIST = ["sshd", "wg-quick@wg0"]  # Add services you want to monitor
```

**4. Run as a Systemd Service (Recommended):**

To ensure the bot starts automatically on boot and restarts if it crashes, use the included systemd service file.

*NOTE: Make sure you edit notybot.service to replace `<user>` with your actual Linux username before copying!*

```sh
# Copy the service file to the systemd directory
sudo cp notybot.service /etc/systemd/system/

# Reload systemd, enable, and start the bot
sudo systemctl daemon-reload
sudo systemctl enable notybot.service
sudo systemctl start notybot.service
```

#### Contacts

* Email: <marioraciti@pm.me>
* LinkedIn: linkedin.com/in/marioraciti
* Twitter: twitter.com/tsumarios

*If you want to support me, I would be grateful ❤️*

<a href="https://www.buymeacoffee.com/tsumarios" target="_blank"><img
        src="https://cdn.buymeacoffee.com/buttons/default-orange.png" alt="Buy Me A Coffee" height="40"></a>

*May your server temperatures stay low, and your uptime stay high. Happy monitoring!* 🚀
