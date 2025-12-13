# Manual curl Testing Commands for Servco API

This document provides curl commands to manually test the Servco API without using the Home Assistant integration.

## Prerequisites

- curl installed
- Valid Servco account credentials
- Understanding of how the integration works

## Quick Start with Test Script

The easiest way to test is using the provided script:

```bash
# With command line arguments
./scripts/test_curl.sh your-email@example.com your-password

# With environment variables
SERVCO_EMAIL=your-email@example.com SERVCO_PASSWORD=your-password ./scripts/test_curl.sh

# Interactive mode (will prompt for credentials)
./scripts/test_curl.sh

# Using existing cookies (if cookies.txt exists)
./scripts/test_curl.sh  # Will ask if you want to use existing cookies
```

## Step 1: Get Login Page and Extract CSRF Token

First, we need to get the login page to extract the CSRF token and initial cookies:

```bash
curl -v -c cookies.txt -b cookies.txt \
  -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36" \
  -H "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8" \
  -H "Accept-Language: en-US,en;q=0.9" \
  -H "Accept-Encoding: gzip, deflate, br, zstd" \
  -H "DNT: 1" \
  -H "Upgrade-Insecure-Requests: 1" \
  -L \
  "https://myaccount.servcooil.com/Account/Login?ReturnUrl=%2F" \
  > login_page.html
```

**Important notes:**
- `-c cookies.txt` saves cookies to file
- `-b cookies.txt` sends cookies from file (for subsequent requests)
- `-L` follows redirects
- The response will contain the CSRF token in the HTML

**Extract CSRF token manually:**
```bash
grep -oP 'name="__RequestVerificationToken" value="\K[^"]+' login_page.html | head -1
```

Or use this one-liner to save it to a variable:
```bash
CSRF_TOKEN=$(curl -s -c cookies.txt \
  -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36" \
  -H "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8" \
  -L "https://myaccount.servcooil.com/Account/Login?ReturnUrl=%2F" | \
  grep -oP 'name="__RequestVerificationToken" value="\K[^"]+' | head -1)
echo "CSRF Token: $CSRF_TOKEN"
```

## Step 2: Login with Credentials

Now perform the login POST request with the CSRF token:

```bash
curl -v -c cookies.txt -b cookies.txt \
  -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36" \
  -H "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8" \
  -H "Accept-Language: en-US,en;q=0.9" \
  -H "Accept-Encoding: gzip, deflate, br, zstd" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -H "Origin: https://myaccount.servcooil.com" \
  -H "Referer: https://myaccount.servcooil.com/Account/Login?ReturnUrl=%2F" \
  -H "DNT: 1" \
  -H "Upgrade-Insecure-Requests: 1" \
  -d "__RequestVerificationToken=${CSRF_TOKEN}" \
  -d "EmailAddress=YOUR_EMAIL@example.com" \
  -d "Password=YOUR_PASSWORD" \
  -d "RememberMe=true" \
  -d "RememberMe=false" \
  -L \
  "https://myaccount.servcooil.com/Account/Login?ReturnUrl=%2F" \
  > login_response.html
```

**Important notes:**
- Replace `YOUR_EMAIL@example.com` and `YOUR_PASSWORD` with your actual credentials
- The `RememberMe` field is sent twice (true and false) - this is how ASP.NET handles checkboxes
- `-L` follows redirects (should redirect to `/` on success)
- Check the HTTP status code - should be 302 (redirect) or 200

**Check if login was successful:**
```bash
# Check HTTP status
curl -s -o /dev/null -w "%{http_code}" -c cookies.txt -b cookies.txt \
  -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -H "Origin: https://myaccount.servcooil.com" \
  -H "Referer: https://myaccount.servcooil.com/Account/Login?ReturnUrl=%2F" \
  -d "__RequestVerificationToken=${CSRF_TOKEN}" \
  -d "EmailAddress=YOUR_EMAIL@example.com" \
  -d "Password=YOUR_PASSWORD" \
  -d "RememberMe=true" \
  -d "RememberMe=false" \
  -L \
  "https://myaccount.servcooil.com/Account/Login?ReturnUrl=%2F"
```

Expected: `302` (redirect) or `200`

## Step 3: Fetch Tank Data

Once logged in, fetch the tank data:

```bash
curl -v -b cookies.txt \
  -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36" \
  -H "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8" \
  -H "Accept-Language: en-US,en;q=0.9" \
  -H "Accept-Encoding: gzip, deflate, br, zstd" \
  -H "DNT: 1" \
  -H "Upgrade-Insecure-Requests: 1" \
  -H "Referer: https://myaccount.servcooil.com/" \
  -L \
  "https://myaccount.servcooil.com/Tank" \
  > tank_data.html
```

**Important notes:**
- Uses `-b cookies.txt` to send authentication cookies
- `-L` follows redirects (if session expired, will redirect to login)
- Check HTTP status - should be 200

**Check HTTP status:**
```bash
curl -s -o /dev/null -w "%{http_code}" -b cookies.txt \
  -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36" \
  -H "Referer: https://myaccount.servcooil.com/" \
  -L \
  "https://myaccount.servcooil.com/Tank"
```

Expected: `200`

## Complete One-Liner Script

Here's a complete script that does all steps:

```bash
#!/bin/bash
# Replace with your credentials
EMAIL="your-email@example.com"
PASSWORD="your-password"

# Step 1: Get CSRF token
CSRF_TOKEN=$(curl -s -c cookies.txt \
  -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36" \
  -H "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8" \
  -L "https://myaccount.servcooil.com/Account/Login?ReturnUrl=%2F" | \
  grep -oP 'name="__RequestVerificationToken" value="\K[^"]+' | head -1)

echo "CSRF Token: ${CSRF_TOKEN:0:20}..."

# Step 2: Login
LOGIN_STATUS=$(curl -s -o /dev/null -w "%{http_code}" -c cookies.txt -b cookies.txt \
  -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -H "Origin: https://myaccount.servcooil.com" \
  -H "Referer: https://myaccount.servcooil.com/Account/Login?ReturnUrl=%2F" \
  -d "__RequestVerificationToken=${CSRF_TOKEN}" \
  -d "EmailAddress=${EMAIL}" \
  -d "Password=${PASSWORD}" \
  -d "RememberMe=true" \
  -d "RememberMe=false" \
  -L "https://myaccount.servcooil.com/Account/Login?ReturnUrl=%2F")

echo "Login Status: $LOGIN_STATUS"

# Step 3: Get tank data
TANK_STATUS=$(curl -s -o tank_data.html -w "%{http_code}" -b cookies.txt \
  -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36" \
  -H "Referer: https://myaccount.servcooil.com/" \
  -L "https://myaccount.servcooil.com/Tank")

echo "Tank Data Status: $TANK_STATUS"

if [ "$TANK_STATUS" = "200" ]; then
  echo "Success! Tank data saved to tank_data.html"
else
  echo "Failed to get tank data. Status: $TANK_STATUS"
fi
```

## Testing with Existing Cookies

If you already have valid cookies (from browser dev tools), you can skip login:

```bash
# Save cookies from browser to cookies.txt in Netscape format, then:
curl -v -b cookies.txt \
  -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36" \
  -H "Referer: https://myaccount.servcooil.com/" \
  -L \
  "https://myaccount.servcooil.com/Tank" \
  > tank_data.html
```

## Cookie Format for cookies.txt

The cookies.txt file should be in Netscape format:
```
# Netscape HTTP Cookie File
myaccount.servcooil.com	FALSE	/	TRUE	0	.AspNet.ApplicationCookie	your-cookie-value-here
myaccount.servcooil.com	FALSE	/	TRUE	0	__RequestVerificationToken	your-token-here
```

## Troubleshooting

1. **302 Redirect on Tank Request**: Session expired, need to login again
2. **401/403 Errors**: Invalid credentials or cookies
3. **CSRF Token Not Found**: HTML structure may have changed
4. **Connection Timeout**: Network issues or server down

## Headers Explanation

- **User-Agent**: Mimics a real browser
- **Accept**: Tells server what content types we accept
- **Accept-Language**: Language preference
- **Accept-Encoding**: Compression methods we support
- **Content-Type**: For POST requests, tells server the data format
- **Origin**: Where the request originated from (required for CORS)
- **Referer**: Previous page (some servers check this)
- **DNT**: Do Not Track header
- **Upgrade-Insecure-Requests**: Prefers HTTPS

