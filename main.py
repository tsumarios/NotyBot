#/usr/bin/env python3


import logging
import requests
import os
import subprocess
import shutil
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from telegram.constants import ParseMode


# --- Configuration ---
TOKEN = "<bot_token_here>"  # NOTE: Add bot token here
CHAT_IDS = {<chat_id(s)_here>}  # Security: Only respond to authorised ID(s)  # NOTE: Add chat ids here
IP_ENDPOINT = "https://myip.wtf/text"
LAST_IP_CACHE_FILE = "last_ip.txt"
DNS_DOMAIN = "<dns_domain_here>"    # NOTE: Add DuckDNS domain here
DNS_TOKEN = "<dns_token_here>"  # NOTE: Add DuckDNS token here
DNS_UPDATE_URL = f"https://www.duckdns.org/update?domains={DNS_DOMAIN}&token={DNS_TOKEN}"
WATCHLIST = ["sshd", "wg-quick@wg0"]    # NOTE: Update with services you want to watch
# Enable logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)


# --- Utils and Crons ---
def is_authorised(update: Update) -> bool:
    """Helper function to ignore messages from unauthorised users"""
    logging.debug(f"Checking chat id: {update.effective_chat.id}")
    return update.effective_chat.id in CHAT_IDS


async def _health_monitor_logic(context: ContextTypes.DEFAULT_TYPE):
    """Recurring background task to monitor critical system health."""
    alerts = []
    needs_investigation = False # Flag to trigger the 'top processes' check

    # Check Temperature (> 50°C is getting hot for a Pi)
    try:
        with open("/sys/class/thermal/thermal_zone0/temp", "r") as f:
            temp_c = float(f.read()) / 1000.0
            if temp_c > 50.0:
                alerts.append(f"🌡️ <b>High Temp Alert:</b> CPU is at {temp_c:.1f}°C!")
                needs_investigation = True
    except Exception:
        pass

    # Check Disk Space (< 5GB free)
    try:
        disk = shutil.disk_usage("/")   # NOTE: Change "/" to another media drive path if needed
        free_gb = disk.free / (1024 ** 3)
        if free_gb < 5.0:
            alerts.append(f"💾 <b>Low Storage Alert:</b> Only {free_gb:.1f}GB remaining!")
    except Exception:
        pass

    # Check HDD Space (< 50GB free)
    try:
        disk = shutil.disk_usage("/media/hdd")
        free_gb = disk.free / (1024 ** 3)
        if free_gb < 50.0:
            alerts.append(f"💾 <b>Low HDD Storage Alert:</b> Only {free_gb:.1f}GB remaining on HDD!")
    except Exception:
        pass

    # Check Throttling (Power/Heat issues)
    try:
        output = subprocess.check_output(["vcgencmd", "get_throttled"], text=True).strip()
        code = output.split("=")[1]
        if code != "0x0":
            alerts.append(f"⚡ <b>Hardware Alert:</b> Pi is throttling! Code: {code}")
            needs_investigation = True
    except Exception:
        pass

    #     # If any alerts triggered, format and send the message
    if alerts:
        msg = "⚠️ <b>SYSTEM HEALTH WARNING</b> ⚠️\n\n" + "\n".join(alerts)

        # If it was a heat or power issue, append the top 5 process hogs
        if needs_investigation:
            try:
                ps_out = subprocess.check_output(["ps", "-eo", "comm,%cpu,%mem", "--sort=-%cpu"], text=True)
                lines = ps_out.splitlines()
                
                header = "CMD             CPU%  MEM%"
                top_5 = [header]
                
                for line in lines[1:6]:
                    parts = line.split()
                    name = parts[0][:15].ljust(15)
                    cpu = parts[1].rjust(5)
                    mem = parts[2].rjust(5)
                    top_5.append(f"{name}{cpu}{mem}")
                    
                msg += "\n\n🔥 <b>Suspect Processes:</b>\n<pre>" + "\n".join(top_5) + "</pre>"
            except Exception as e:
                logging.error(f"Failed to fetch top processes for alert: {e}")

        # Broadcast to all authorised users
        for chat_id in CHAT_IDS:
            await context.bot.send_message(chat_id=chat_id, text=msg, parse_mode=ParseMode.HTML)


async def _check_services_logic(context: ContextTypes.DEFAULT_TYPE):
    """Recurring background task to monitor if watched services go down."""
    alerts = []

    for svc in WATCHLIST:
        try:
            result = subprocess.run(["systemctl", "is-active", svc], capture_output=True, text=True)
            status = result.stdout.strip()
            
            # If the service is anything other than 'active', we flag it
            if status != "active":
                # Fallback to 'unknown' if status is completely empty
                if not status: status = "unknown"
                alerts.append(f"🔴 <code>{svc}</code> is currently <b>{status}</b>!")
                
        except Exception as e:
            logging.error(f"Background service check failed for {svc}: {e}")
            alerts.append(f"⚠️ <code>{svc}</code>: Check Error")

    # If any services are down, send the emergency message to all authorised users
    if alerts:
        msg = "⚠️ <b>SERVICE DOWN ALERT</b> ⚠️\n\n" + "\n".join(alerts)
        for chat_id in CHAT_IDS:
            await context.bot.send_message(chat_id=chat_id, text=msg, parse_mode=ParseMode.HTML)


def _get_current_ip() -> str:
    """Get current IP via GET request to myip.wtf"""
    try:
        return requests.get(IP_ENDPOINT, timeout=10).text.strip()
    except Exception as e:
        logging.error(f"Error fetching IP: {e}")
        return None


async def _check_ip_logic(context: ContextTypes.DEFAULT_TYPE):
    """Recurring backgroud monitoring for IP changes."""
    current_ip = _get_current_ip()
    if not current_ip:
        return

    last_ip = None
    if os.path.exists(LAST_IP_CACHE_FILE):
        with open(LAST_IP_CACHE_FILE, "r") as f:
            last_ip = f.read().strip()

    if current_ip != last_ip:
        msg = f"🚀 IP Changed!\n\nNew: <tg-spoiler>{current_ip}</tg-spoiler>"
        if last_ip:
            msg += f"\nOld: <tg-spoiler>{last_ip}</tg-spoiler>"

        # If IP address changed, send a message to all authorised chats
        for chat_id in CHAT_IDS:
            await context.bot.send_message(chat_id=chat_id, text=msg, parse_mode=ParseMode.HTML)
        with open(LAST_IP_CACHE_FILE, "w") as f:
            f.write(current_ip)

        # Update DuckDNS
        try:
            r = requests.get(DNS_UPDATE_URL, timeout=10)
            r.raise_for_status()
            dns_update_success = r.text.strip()
            msg += f"DNS update {dns_update_success}"
        except requests.exceptions.RequestException as e:
            msg += f"\nError while updating DNS: {e}"


# --- Commands ---
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /help command."""
    # Only reply to authorised users
    if not is_authorised(update):   return

    help_text = (
        "🤖 <b>NotyBot - Command Menu</b>\n"
        "\n<b>System & Hardware</b>\n"
        "🔹 /sysinfo - Check system health\n"
        "🔹 /services - Check services status\n"
        "\n<b>Network & Security</b>\n"
        "🔹 /now - Fetch current Public IP\n"
        "🔹 /traffic - View total WG data usage\n"
        "🔹 /logins - View last 5 successful logins\n"
    )

    await update.message.reply_text(help_text, parse_mode=ParseMode.HTML)


async def _id_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handler for the /id command."""
    # NOTE: This should only be used for bootstrap
    await update.message.reply_text(update.effective_chat.id, parse_mode=ParseMode.HTML)


async def sysinfo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /sysinfo command."""
    # Only reply to authorised users
    if not is_authorised(update):   return

    # Get CPU Temperature
    try:
        with open("/sys/class/thermal/thermal_zone0/temp", "r") as f:
            temp_c = float(f.read()) / 1000.0
            temp_str = f"{temp_c:.1f}°C"
    except Exception:
        temp_str = "N/A"

    # Get RAM Usage
    try:
        mem_output = subprocess.check_output(["free", "-h"], text=True).splitlines()
        # mem_output[1] contains the 'Mem:' row. We split it by spaces to grab the numbers.
        mem_data = mem_output[1].split()
        total_ram = mem_data[1].replace("i", "B")
        used_ram = mem_data[2].replace("i", "B")
        ram_str = f"{used_ram} used of {total_ram}"
    except Exception as e:
        logging.error(f"RAM check failed: {e}")
        ram_str = "N/A"

    # Get Disk Usage (Root partition)
    disk = shutil.disk_usage("/")
    free_gb = disk.free / (1024 ** 3)
    total_gb = disk.total / (1024 ** 3)
    disk_str = f"{free_gb:.1f}GB free of {total_gb:.1f}GB"

    # Get Uptime
    try:
        uptime_str = subprocess.check_output("uptime -p", shell=True, text=True).strip()
        # Shrink the string: up 6 weeks, 5 days -> up 6w5d
        uptime_str = (
            uptime_str.replace("up ", "")
            .replace(" years", "y").replace(" year", "y")
            .replace(" months", "M").replace(" month", "M")
            .replace(" weeks", "w").replace(" week", "w")
            .replace(" days", "d").replace(" day", "d")
            .replace(" hours", "h").replace(" hour", "h")
            .replace(" minutes", "m").replace(" minute", "m")
            .replace(",", "") # Remove the comma between units
        )
    except Exception:
        uptime_str = "N/A"

    msg = (
        f"📊 <b>System Info:</b>\n\n"
        f"🌡️ CPU Temp: {temp_str}\n"
        f"🧠 RAM: {ram_str}\n"
        f"💾 Disk: {disk_str}\n"
        f"⏱️ Uptime: {uptime_str}"
    )

    await update.message.reply_text(msg, parse_mode=ParseMode.HTML)


async def services_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /services command."""
    # Only reply to authorised users
    if not is_authorised(update):   return
    
    header = "⚙️ <b>Monitored Services:</b>\n\n"
    results = []
    
    for svc in WATCHLIST:
        try:
            # subprocess.run is safe here because it doesn't crash on non-zero exit codes
            result = subprocess.run(["systemctl", "is-active", svc], capture_output=True, text=True)
            status = result.stdout.strip()
            
            # Assign a clean traffic-light emoji
            if status == "active":
                icon = "🟢"
            elif status == "failed":
                icon = "🔴"
            elif status == "inactive":
                icon = "🟡"
            else:
                icon = "⚪" # unknown or not found
                if not status: status = "unknown"
                
            results.append(f"{icon} <code>{svc}</code>: {status}")
            
        except Exception as e:
            logging.error(f"Service check failed for {svc}: {e}")
            results.append(f"⚠️ <code>{svc}</code>: Check Error")

    # Put it all together and send
    msg = header + "\n".join(results)
    await update.message.reply_text(msg, parse_mode=ParseMode.HTML)


async def now_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /now command."""
    # Only reply to authorised users
    if not is_authorised(update):   return

    current_ip = _get_current_ip()
    if current_ip:
        await update.message.reply_text(
            f"🌐 Current Public IP: <tg-spoiler>{current_ip}</tg-spoiler>", parse_mode=ParseMode.HTML)
    else:
        await update.message.reply_text("❌ Failed to fetch IP.")


async def traffic_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Helper for /traffic command."""
    # Only reply to authorised users
    if not is_authorised(update):   return
    
    interface = "wg0"
    
    try:
        # Read the raw bytes from the Linux network statistics files
        with open(f"/sys/class/net/{interface}/statistics/rx_bytes", "r") as f:
            rx_bytes = int(f.read())
        with open(f"/sys/class/net/{interface}/statistics/tx_bytes", "r") as f:
            tx_bytes = int(f.read())
            
        # Convert bytes to Gigabytes
        rx_gb = rx_bytes / (1024 ** 3)
        tx_gb = tx_bytes / (1024 ** 3)
        
        msg = (
            f"📈 <b>VPN Traffic ({interface}):</b>\n\n"
            f"⬇️ Downloaded: {rx_gb:.2f} GB\n"
            f"⬆️ Uploaded: {tx_gb:.2f} GB"
        )
        await update.message.reply_text(msg, parse_mode=ParseMode.HTML)
        
    except FileNotFoundError:
        await update.message.reply_text(f"❌ Interface '{interface}' not found. Is WireGuard running?")
    except Exception as e:
        logging.error(f"Traffic command failed: {e}")
        await update.message.reply_text("❌ Failed to read network statistics.")


async def logins_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /logins command."""
    # Only reply to authorised users
    if not is_authorised(update):   return

    try:
        output = subprocess.check_output(["last", "-i", "-n", "6"], text=True)

        # Filter the text natively in Python
        clean_lines = []
        for line in output.split('\n'):
            # Skip empty lines and the 'wtmp begins' system message
            if line.strip() and "wtmp begins" not in line:
                clean_lines.append(line)

        # Grab just the top 5
        final_output = "\n".join(clean_lines[:5])

        if not final_output:
            final_output = "No recent logins found."

        await update.message.reply_text(f"🔐 <b>Recent Logins:</b>\n\n<pre>{final_output}</pre>", parse_mode=ParseMode.HTML)

    except Exception as e:
        logging.error(f"Logins command failed: {e}")
        await update.message.reply_text(f"❌ Failed to fetch history.")


# --- Main ---
def main():
    # Build the bot
    application = Application.builder().token(TOKEN).build()

    # Add the command handlers
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("id", _id_command))  # NOTE: Hidden command, just to ease bootstrap
    application.add_handler(CommandHandler("sysinfo", sysinfo_command))
    application.add_handler(CommandHandler("services", services_command))
    application.add_handler(CommandHandler("now", now_command))
    application.add_handler(CommandHandler("traffic", traffic_command))
    application.add_handler(CommandHandler("logins", logins_command))

    # Schedule recurring jobs
    job_queue = application.job_queue
    # Schedule the recurring IP check (1800 seconds = 30 minutes)
    job_queue.run_repeating(_check_ip_logic, interval=1800, first=10)
    # Schedule the recurring health check (900 seconds = 15 minutes)
    job_queue.run_repeating(_health_monitor_logic, interval=900, first=60)
    # Schedule the recurring service check (900 seconds = 15 minutes)
    job_queue.run_repeating(_check_services_logic, interval=900, first=60)

    print("Bot is running... Press Ctrl+C to stop.")
    application.run_polling()

if __name__ == "__main__":
    main()
