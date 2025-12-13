#!/bin/bash
# Manual curl testing script for Servco API
# This script demonstrates the API calls the integration makes
#
# Usage:
#   ./test_curl.sh [email] [password]
#   or
#   SERVCO_EMAIL=email SERVCO_PASSWORD=password ./test_curl.sh
#   or
#   ./test_curl.sh  # Will prompt for credentials if not provided

set -e

BASE_URL="https://myaccount.servcooil.com"
LOGIN_URL="${BASE_URL}/Account/Login?ReturnUrl=%2F"
TANK_URL="${BASE_URL}/Tank"

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}=== Servco API Manual Testing with curl ===${NC}\n"

# Get credentials from parameters, environment variables, or prompt
USE_EXISTING_COOKIES=false
if [ -n "$1" ] && [ -n "$2" ]; then
  EMAIL="$1"
  PASSWORD="$2"
  echo "Using credentials from command line arguments"
elif [ -n "${SERVCO_EMAIL}" ] && [ -n "${SERVCO_PASSWORD}" ]; then
  EMAIL="${SERVCO_EMAIL}"
  PASSWORD="${SERVCO_PASSWORD}"
  echo "Using credentials from environment variables"
else
  # Check if we have cookies file and it's not empty
  if [ -f "cookies.txt" ] && [ -s "cookies.txt" ]; then
    echo -e "${YELLOW}Found existing cookies.txt file${NC}"
    echo "Do you want to use existing cookies? (y/n)"
    read -r USE_COOKIES
    if [ "$USE_COOKIES" = "y" ] || [ "$USE_COOKIES" = "Y" ]; then
      echo "Using existing cookies, skipping login..."
      USE_EXISTING_COOKIES=true
    else
      USE_EXISTING_COOKIES=false
    fi
  else
    USE_EXISTING_COOKIES=false
  fi
  
  if [ "$USE_EXISTING_COOKIES" != "true" ]; then
    echo "Enter your email: "
    read -r EMAIL
    echo "Enter your password: "
    read -rs PASSWORD
    echo ""
  fi
fi

# Step 1: Get login page and extract CSRF token (only if not using existing cookies)
if [ "$USE_EXISTING_COOKIES" != "true" ]; then
  echo -e "${YELLOW}Step 1: Getting login page to extract CSRF token${NC}"
  # Use --compressed to handle gzip/deflate automatically, and remove null bytes
  LOGIN_RESPONSE=$(curl -s --compressed -c cookies.txt -b cookies.txt \
    -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36" \
    -H "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8" \
    -H "Accept-Language: en-US,en;q=0.9" \
    -H "DNT: 1" \
    -H "Upgrade-Insecure-Requests: 1" \
    -L "${LOGIN_URL}" 2>/dev/null | tr -d '\0')

  # Extract CSRF token - try multiple methods for robustness
  # Remove null bytes first to avoid issues
  LOGIN_RESPONSE=$(echo "$LOGIN_RESPONSE" | tr -d '\0')
  
  # Method 1: Using sed (more portable than grep -P)
  CSRF_TOKEN=$(echo "$LOGIN_RESPONSE" | sed -n 's/.*name="__RequestVerificationToken"[^>]*value="\([^"]*\)".*/\1/p' | head -1)
  
  # Method 2: If sed failed, try grep with basic regex (no -P flag)
  if [ -z "$CSRF_TOKEN" ]; then
    CSRF_TOKEN=$(echo "$LOGIN_RESPONSE" | grep -o 'name="__RequestVerificationToken"[^>]*value="[^"]*"' | sed 's/.*value="\([^"]*\)".*/\1/' | head -1)
  fi
  
  # Method 3: Try with awk as fallback
  if [ -z "$CSRF_TOKEN" ]; then
    CSRF_TOKEN=$(echo "$LOGIN_RESPONSE" | awk -F'value="' '/__RequestVerificationToken/ {for(i=2;i<=NF;i++){if($i ~ /"/){print substr($i,1,match($i,"\"")-1); exit}}}' | head -1)
  fi
  
  # Method 4: Try simple pattern matching with sed
  if [ -z "$CSRF_TOKEN" ]; then
    CSRF_TOKEN=$(echo "$LOGIN_RESPONSE" | grep '__RequestVerificationToken' | sed 's/.*value="\([^"]*\)".*/\1/' | head -1)
  fi

  if [ -z "$CSRF_TOKEN" ]; then
    echo -e "${RED}Error: Could not extract CSRF token${NC}"
    echo "Debug: Saving login page response to login_page_debug.html for inspection"
    echo "$LOGIN_RESPONSE" > login_page_debug.html
    echo "Please check login_page_debug.html to see the actual HTML structure"
    exit 1
  fi

  echo "CSRF Token extracted: ${CSRF_TOKEN:0:20}..."
  echo "Cookies saved to cookies.txt\n"

  # Step 2: Login with credentials
  echo -e "${YELLOW}Step 2: Logging in with credentials${NC}"
  # Use --compressed and remove null bytes
  LOGIN_POST=$(curl -s --compressed -w "\n%{http_code}" -c cookies.txt -b cookies.txt \
    -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36" \
    -H "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8" \
    -H "Accept-Language: en-US,en;q=0.9" \
    -H "Content-Type: application/x-www-form-urlencoded" \
    -H "Origin: ${BASE_URL}" \
    -H "Referer: ${LOGIN_URL}" \
    -H "DNT: 1" \
    -H "Upgrade-Insecure-Requests: 1" \
    -d "__RequestVerificationToken=${CSRF_TOKEN}" \
    -d "EmailAddress=${EMAIL}" \
    -d "Password=${PASSWORD}" \
    -d "RememberMe=true" \
    -d "RememberMe=false" \
    -L "${LOGIN_URL}" 2>/dev/null | tr -d '\0')

  HTTP_CODE=$(echo "$LOGIN_POST" | tail -1)
  BODY=$(echo "$LOGIN_POST" | sed '$d' | tr -d '\0')

  echo "Login HTTP Status: $HTTP_CODE"

  if [ "$HTTP_CODE" = "302" ] || [ "$HTTP_CODE" = "200" ]; then
    echo -e "${GREEN}Login appears successful!${NC}\n"
  else
    echo -e "${RED}Login may have failed. Check the response.${NC}\n"
    echo "Response body (first 500 chars):"
    echo "$BODY" | head -c 500
    echo ""
  fi
else
  echo -e "${GREEN}Using existing cookies, skipping login step${NC}\n"
fi

# Step 3: Fetch tank data
echo -e "${YELLOW}Step 3: Fetching tank data${NC}"
# Use --compressed to handle gzip/deflate automatically
TANK_RESPONSE=$(curl -s --compressed -w "\n%{http_code}" -b cookies.txt \
  -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36" \
  -H "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8" \
  -H "Accept-Language: en-US,en;q=0.9" \
  -H "DNT: 1" \
  -H "Upgrade-Insecure-Requests: 1" \
  -H "Referer: ${BASE_URL}/" \
  -L "${TANK_URL}" 2>/dev/null | tr -d '\0')

TANK_HTTP_CODE=$(echo "$TANK_RESPONSE" | tail -1)
TANK_BODY=$(echo "$TANK_RESPONSE" | sed '$d')

echo "Tank Data HTTP Status: $TANK_HTTP_CODE"

if [ "$TANK_HTTP_CODE" = "200" ]; then
  echo -e "${GREEN}Tank data retrieved successfully!${NC}"
  echo "Saving to tank_data.html..."
  echo "$TANK_BODY" > tank_data.html
  echo "Tank data saved to tank_data.html"
  
  # Remove null bytes from tank body (already done in TANK_RESPONSE, but ensure it's clean)
  TANK_BODY=$(echo "$TANK_BODY" | tr -d '\0')
  echo ""
  echo "Extracted information:"
  # Extract percentage - look for 1-3 digit percentages (avoid matching aria-valuenow like "92.59600")
  # Match percentages that are likely in text content, not attributes (1-3 digits before %)
  PERCENTAGE=$(echo "$TANK_BODY" | grep -oE '\b[0-9]{1,3}%' | head -1)
  if [ -n "$PERCENTAGE" ]; then
    echo "  Percentage: $PERCENTAGE"
  else
    echo "  Percentage: Not found"
  fi
  # Extract gallons - look for "gallons" or "gal."
  GALLONS=$(echo "$TANK_BODY" | grep -oE '[0-9]+\s*(gallons?|gal\.)' -i | head -1)
  if [ -n "$GALLONS" ]; then
    echo "  Gallons: $GALLONS"
  else
    echo "  Gallons: Not found"
  fi
elif [ "$TANK_HTTP_CODE" = "302" ]; then
  echo -e "${RED}Failed to retrieve tank data. Status: $TANK_HTTP_CODE${NC}"
  echo "  Session may have expired. Try logging in again."
  echo "  Location header: $(echo "$TANK_RESPONSE" | grep -i 'location:' | head -1 || echo 'Not found')"
else
  echo -e "${RED}Failed to retrieve tank data. Status: $TANK_HTTP_CODE${NC}"
fi

echo ""
echo -e "${GREEN}Testing complete!${NC}"
echo "Cookies saved in: cookies.txt"
if [ "$TANK_HTTP_CODE" = "200" ]; then
  echo "Tank data saved in: tank_data.html"
fi
