"""Constants for the Servco Oil & Propane integration."""

DOMAIN = "servco"
DEFAULT_SCAN_INTERVAL = 3600  # 1 hour in seconds
MIN_SCAN_INTERVAL = 300  # 5 minutes minimum

# Cookies file path (relative to integration directory)
COOKIES_FILE = "cookies.json"

# URLs
BASE_URL = "https://myaccount.servcooil.com"
LOGIN_URL = f"{BASE_URL}/Account/Login?ReturnUrl=%2F"
TANK_URL = f"{BASE_URL}/Tank"

# User agent to mimic browser
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"
