# auto_ip_rotator
این ابزار برای مخفی ماندن طراحی شده هر دو دقیقه یک بار ایپی شما رو چنج میکنه

linux: curl -sL https://bit.ly/auto-ip-rotator | python3

python3 auto_ip_rotator.py

termux: pkg install python -y
pip install requests stem pysocks fake-useragent
python auto_ip_rotator.py




تگ	توضیح
کامل	هیچ لیستی نمیخواد - خودش از ۱۰ منبع مختلف پروکسی میگیره
تور داخلی	خودش تور رو نصب و راهاندازی میکنه
اینترنت رو عوض میکنه	هر ۱۰ ثانیه آی پی جدید از Tor یا پروکسی
ضد افزایش	User-Agent تصادفی، هدرهای مرورگر واقعی
‎‏‎ ‎‏ ...	همه IPها در فایل ip_rotator.logذخیره شده میشه
موبایل + پودر	روی Termux اندروید و لینوکس کار میکنه
