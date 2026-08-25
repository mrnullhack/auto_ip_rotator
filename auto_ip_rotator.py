#!/usr/bin/env python3
"""
🔄 Auto IP Rotator - کاملاً خودکار، بدون نیاز به هیچ لیست دستی
قابل اجرا روی: لینوکس، macOS، Termux (اندروید)
نصب و اجرا با یک دستور
"""

import os
import sys
import json
import time
import random
import threading
import subprocess
import signal
import shutil
import urllib.request
import tempfile
from datetime import datetime
from typing import Optional, List, Tuple

# ============================================================
# AUTO INSTALLER - خودش ماژول‌ها رو نصب میکنه
# ============================================================
def auto_install(package: str, pip_name: str = None):
    """نصب خودکار پکیج در هر محیطی"""
    try:
        __import__(package.replace("-", "_"))
        return True  # از قبل نصب هست
    except ImportError:
        pass
    
    pip_name = pip_name or package
    print(f"[⚡] در حال نصب {pip_name}...")
    
    # تشخیص محیط
    if os.path.exists("/data/data/com.termux/files/usr/bin"):
        cmd = f"pkg install -y {package}"
    elif shutil.which("apt"):
        if package == "tor":
            cmd = f"sudo apt install -y {package}"
        else:
            cmd = f"pip install {pip_name}"
    else:
        cmd = f"pip3 install {pip_name}"
    
    try:
        subprocess.run(cmd.split(), capture_output=True, timeout=60)
        return True
    except:
        return False

# نصب خودکار همه نیازمندی‌ها
print("[⚙️] بررسی و نصب پیش‌نیازها...")
auto_install("tor")
auto_install("requests", "requests")
auto_install("stem", "stem")
auto_install("pysocks", "pysocks")
auto_install("fake-useragent", "fake-useragent")

try:
    import requests
    from stem import Signal
    from stem.control import Controller
    from fake_useragent import UserAgent
except ImportError as e:
    print(f"[!] خطا: {e}")
    print("[*] لطفاً دستی نصب کنید:")
    print("    pip install requests stem pysocks fake-useragent")
    print("    sudo apt install tor  # یا: pkg install tor")
    sys.exit(1)

# ============================================================
# CONFIG
# ============================================================
ROTATION_INTERVAL = 10
TOR_PORT = 9050
TOR_CONTROL_PORT = 9051
TOR_PASSWORD = ""  # خالی باشه کافیه
RUNNING = True
CURRENT_IP = "0.0.0.0"
CYCLE_COUNT = 0
METHOD = "auto"

# لیست منابع خودکار پروکسی (بدون نیاز به دخالت شما)
PROXY_SOURCES = [
    "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks5.txt",
    "https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/socks5.txt",
    "https://raw.githubusercontent.com/hookzof/socks5_list/master/proxy.txt",
    "https://raw.githubusercontent.com/jetkai/proxy-list/main/online-proxies/txt/proxies-socks5.txt",
    "https://raw.githubusercontent.com/roosterkid/openproxylist/main/SOCKS5.txt",
    "https://raw.githubusercontent.com/mmpx12/proxy-list/master/socks5.txt",
    "https://raw.githubusercontent.com/elliottophellia/proxy-list/main/socks5.txt",
    "https://raw.githubusercontent.com/themiralay/Proxy-List/main/socks5.txt",
    "https://api.proxyscrape.com/v2/?request=getproxies&protocol=socks5&timeout=10000&country=all",
    "https://www.proxy-list.download/api/v1/get?type=socks5",
]

PROXY_CACHE = []
CACHE_TIME = 0
CACHE_DURATION = 120  # هر ۲ دقیقه آپدیت کن

BANNER = r"""
╔══════════════════════════════════════════════════════╗
║            🔄 AUTO IP ROTATOR v3.0                  ║
║         کاملاً خودکار - بدون نیاز به تنظیمات         ║
║         هر {INTERVAL} ثانیه - موبایل + دسکتاپ        ║
╚══════════════════════════════════════════════════════╝
"""

# ============================================================
# TOR ENGINE (کاملاً خودکار)
# ============================================================
class TorEngine:
    """مدیریت کامل Tor - نصب، راه‌اندازی، تعویض IP"""
    
    @staticmethod
    def is_installed() -> bool:
        return shutil.which("tor") is not None
    
    @staticmethod
    def start_service():
        """استارت سرویس Tor با روش مناسب هر سیستم"""
        if os.path.exists("/data/data/com.termux/files/usr/bin"):
            # Termux
            if not TorEngine._is_running():
                subprocess.Popen(["tor"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            # لینوکس
            try:
                subprocess.run(["sudo", "systemctl", "start", "tor"], 
                             capture_output=True, timeout=10)
            except:
                try:
                    subprocess.run(["tor"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except:
                    pass
    
    @staticmethod
    def _is_running() -> bool:
        """بررسی اینکه Tor در حال اجراست"""
        try:
            with Controller.from_port(port=TOR_CONTROL_PORT) as c:
                c.authenticate()
                return True
        except:
            return False
    
    @staticmethod
    def ensure_running() -> bool:
        """مطمئن شو Tor داره کار میکنه"""
        if TorEngine._is_running():
            return True
        
        print("[⚡] راه‌اندازی Tor...")
        TorEngine.start_service()
        
        # صبر کن تا استارت بشه (حداکثر ۱۵ ثانیه)
        for i in range(15):
            if TorEngine._is_running():
                print("[✓] Tor آماده است")
                return True
            time.sleep(1)
        
        return False
    
    @staticmethod
    def renew_ip() -> bool:
        """تعویض IP تور"""
        try:
            with Controller.from_port(port=TOR_CONTROL_PORT) as controller:
                controller.authenticate(password=TOR_PASSWORD)
                controller.signal(Signal.NEWNYM)
                time.sleep(1.5)
                return True
        except Exception as e:
            # اگه به مشکل خورد، ریستارت کن
            print(f"[!] Tor نیاز به ریستارت دارد: {e}")
            return False
    
    @staticmethod
    def get_ip() -> Optional[str]:
        """گرفتن IP از طریق Tor"""
        try:
            proxies = {'http': f'socks5://127.0.0.1:{TOR_PORT}',
                      'https': f'socks5://127.0.0.1:{TOR_PORT}'}
            r = requests.get('https://httpbin.org/ip', proxies=proxies, timeout=8,
                           headers={'User-Agent': 'Mozilla/5.0'})
            return r.json().get('origin', '').strip()
        except:
            return None
    
    @staticmethod
    def restart():
        """ریستارت کامل Tor"""
        print("[⚡] ریستارت Tor...")
        try:
            if os.path.exists("/data/data/com.termux/files/usr/bin"):
                subprocess.run(["pkill", "tor"], capture_output=True)
            else:
                subprocess.run(["sudo", "systemctl", "restart", "tor"], capture_output=True)
        except:
            pass
        time.sleep(3)
        return TorEngine.ensure_running()

# ============================================================
# PROXY ENGINE - کاملاً خودکار (fetch + تست)
# ============================================================
class ProxyEngine:
    """مدیریت خودکار پروکسی - نیازی به لیست دستی نیست"""
    
    @staticmethod
    def fetch_all() -> List[str]:
        """دریافت پروکسی از همه منابع به صورت موازی"""
        global PROXY_CACHE, CACHE_TIME
        
        now = time.time()
        if PROXY_CACHE and (now - CACHE_TIME) < CACHE_DURATION:
            return PROXY_CACHE
        
        print("[📡] دریافت پروکسی از منابع...")
        all_proxies = []
        
        def fetch_source(url):
            try:
                r = requests.get(url, timeout=10,
                               headers={'User-Agent': 'Mozilla/5.0'})
                if r.status_code == 200:
                    proxies = [f"socks5://{p.strip()}" for p in r.text.split('\n') 
                              if p.strip() and not p.startswith('#')]
                    return proxies
            except:
                pass
            return []
        
        threads = []
        for url in PROXY_SOURCES:
            t = threading.Thread(target=lambda u=url: all_proxies.extend(fetch_source(u)))
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()
        
        # حذف تکراری‌ها و فیلتر کردن
        all_proxies = list(set([p for p in all_proxies if p]))
        random.shuffle(all_proxies)
        
        PROXY_CACHE = all_proxies
        CACHE_TIME = time.time()
        
        print(f"[+] {len(all_proxies)} پروکسی دریافت شد")
        return all_proxies
    
    @staticmethod
    def test(proxy: str, timeout: int = 4) -> Tuple[bool, str]:
        """تست یک پروکسی و برگردوندن IP"""
        try:
            proxies = {'http': proxy, 'https': proxy}
            r = requests.get('https://httpbin.org/ip', proxies=proxies, 
                           timeout=timeout, headers={'User-Agent': 'Mozilla/5.0'})
            if r.status_code == 200:
                ip = r.json().get('origin', '').strip()
                return (True, ip)
        except:
            pass
        return (False, "")
    
    @staticmethod
    def get_working() -> List[Tuple[str, str]]:
        """گرفتن لیست پروکسی‌های کار میکنه (با IPهاشون)"""
        proxies = ProxyEngine.fetch_all()
        working = []
        
        print(f"[🔍] تست {min(50, len(proxies))} پروکسی...")
        
        # فقط ۵۰ تا اول رو تست کن (برای سرعت)
        test_pool = proxies[:50]
        
        def test_worker(proxy, results):
            ok, ip = ProxyEngine.test(proxy)
            if ok:
                results.append((proxy, ip))
        
        threads = []
        results = []
        for proxy in test_pool:
            t = threading.Thread(target=test_worker, args=(proxy, results))
            threads.append(t)
            t.start()
            if len(threads) >= 20:  # 20 تای همزمان
                for t in threads:
                    t.join()
                threads = []
        
        for t in threads:
            t.join()
        
        print(f"[✓] {len(results)} پروکسی فعال پیدا شد")
        return results
    
    @staticmethod
    def get_random_working() -> Optional[Tuple[str, str]]:
        """یه پروکسی تصادفی که حتماً کار میکنه برمیگردونه"""
        working = ProxyEngine.get_working()
        if working:
            return random.choice(working)
        return None

# ============================================================
# DIRECT IP CHECKER
# ============================================================
def get_public_ip(proxies: dict = None) -> Optional[str]:
    """گرفتن IP عمومی از چند منبع"""
    sources = [
        ("https://httpbin.org/ip", lambda r: r.json().get('origin', '').split(',')[0].strip()),
        ("https://api.ipify.org?format=json", lambda r: r.json().get('ip', '')),
        ("https://api.myip.com", lambda r: r.json().get('ip', '')),
        ("https://ip.seeip.org/jsonip", lambda r: r.json().get('ip', '')),
        ("https://icanhazip.com", lambda r: r.text.strip()),
    ]
    
    for url, parser in sources:
        try:
            r = requests.get(url, proxies=proxies, timeout=5,
                           headers={'User-Agent': 'Mozilla/5.0'})
            if r.status_code == 200:
                ip = parser(r)
                if ip and len(ip) > 5:
                    return ip
        except:
            continue
    return None

# ============================================================
# MAIN ROTATION LOGIC
# ============================================================
def auto_rotate():
    """مهمترین تابع - خودکار تشخیص میده از چی استفاده کنه"""
    global CURRENT_IP, CYCLE_COUNT
    
    # اول سعی کن با Tor
    if TorEngine.ensure_running():
        if TorEngine.renew_ip():
            new_ip = TorEngine.get_ip()
            if new_ip and new_ip != CURRENT_IP:
                return new_ip, "tor"
    
    # اگر Tor جواب نداد، برو سراغ پروکسی
    result = ProxyEngine.get_random_working()
    if result:
        proxy, ip = result
        if ip and ip != CURRENT_IP:
            return ip, proxy
    
    # آخرین راهکار: ریستارت Tor
    if TorEngine.is_installed():
        print("[!] همه روشها شکست خورد - ریستارت Tor...")
        TorEngine.restart()
        time.sleep(3)
        ip = TorEngine.get_ip()
        if ip and ip != CURRENT_IP:
            return ip, "tor_restarted"
    
    return None, None

# ============================================================
# DISPLAY FUNCTIONS
# ============================================================
def print_status(ip: str, method: str, elapsed: int = 0):
    """نمایش وضعیت شیک و حرفه‌ای"""
    now = datetime.now().strftime("%H:%M:%S")
    
    if method == "tor" or method == "tor_restarted":
        icon = "🌐"
        label = "TOR"
    else:
        icon = "🔌"
        label = "PROXY"
    
    line = f"[{now}] {icon} IP: {ip:<20} | {label}"
    if elapsed:
        line += f" | ⏱ {elapsed}s"
    
    print(line)
    
    # ذخیره لاگ
    with open("ip_rotator.log", "a") as f:
        f.write(f"{datetime.now().isoformat()},{ip},{label}\n")

def print_stats():
    """نمایش آمار"""
    if not os.path.exists("ip_rotator.log"):
        return
    
    with open("ip_rotator.log") as f:
        lines = f.readlines()
    
    ips = set()
    tor_count = 0
    proxy_count = 0
    
    for line in lines:
        parts = line.strip().split(",")
        if len(parts) >= 3:
            ips.add(parts[1])
            if "TOR" in parts[2].upper():
                tor_count += 1
            else:
                proxy_count += 1
    
    print(f"\n{'='*45}")
    print(f"  📊 آمار")
    print(f"  IP منحصربه‌فرد: {len(ips)}")
    print(f"  تعویض Tor: {tor_count}")
    print(f"  تعویض Proxy: {proxy_count}")
    print(f"  کل: {tor_count + proxy_count}")
    print(f"{'='*45}\n")

# ============================================================
# BACKGROUND WORKERS
# ============================================================
def proxy_refresher():
    """به‌روزرسانی خودکار پروکسی در پس‌زمینه"""
    while RUNNING:
        ProxyEngine.fetch_all()
        # هر ۲ دقیقه
        for _ in range(120):
            if not RUNNING:
                return
            time.sleep(1)

def stats_printer():
    """چاپ آمار هر ۲۰ تعویض"""
    global CYCLE_COUNT
    last_stat = 0
    while RUNNING:
        if CYCLE_COUNT - last_stat >= 20:
            print_stats()
            last_stat = CYCLE_COUNT
        time.sleep(1)

# ============================================================
# MAIN LOOP
# ============================================================
def main():
    global RUNNING, CURRENT_IP, CYCLE_COUNT
    
    # پاک کردن صفحه
    os.system('clear' if os.name == 'posix' else 'cls')
    
    print(BANNER.format(INTERVAL=ROTATION_INTERVAL))
    print("[*] کاملاً خودکار - صبر کنید...\n")
    
    # دریافت IP اولیه
    current_ip = get_public_ip()
    if current_ip:
        CURRENT_IP = current_ip
        print(f"[ℹ️] IP اولیه: {CURRENT_IP}")
    
    print("[⚡] شروع چرخه تعویض IP...\n")
    
    # استارت Threadهای پس‌زمینه
    if not TorEngine.ensure_running():
        print("[!] Tor در دسترس نیست - فقط از پروکسی استفاده میشود")
    
    refresh_thread = threading.Thread(target=proxy_refresher, daemon=True)
    refresh_thread.start()
    
    stat_thread = threading.Thread(target=stats_printer, daemon=True)
    stat_thread.start()
    
    while RUNNING:
        try:
            CYCLE_COUNT += 1
            start_time = time.time()
            
            new_ip, method = auto_rotate()
            
            if new_ip and new_ip != CURRENT_IP:
                CURRENT_IP = new_ip
                print_status(new_ip, method)
            else:
                print(f"[!] IP تغییر نکرد: {CURRENT_IP}")
            
            # هر ۱۰ ثانیه
            for _ in range(ROTATION_INTERVAL):
                if not RUNNING:
                    break
                time.sleep(1)
                
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"[!] خطا: {e}")
            time.sleep(5)
    
    print_stats()
    print("\n[✓] خروج از برنامه")

# ============================================================
# SIGNAL HANDLER
# ============================================================
def signal_handler(sig, frame):
    global RUNNING
    print("\n\n[!] در حال خروج امن...")
    RUNNING = False
    time.sleep(1)
    print_stats()
    print("[✓] خداحافظ!")
    sys.exit(0)

# ============================================================
# START
# ============================================================
if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    main()
