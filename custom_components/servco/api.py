"""API client for Servco Oil & Propane."""

import json
import re
from pathlib import Path
from typing import Any
import aiohttp
from bs4 import BeautifulSoup


class ServcoAPIError(Exception):
    """Base exception for Servco API errors."""


class ServcoAuthenticationError(ServcoAPIError):
    """Exception raised for authentication errors."""


class ServcoAPI:
    """Client for interacting with Servco Oil & Propane website."""

    def __init__(
        self,
        email: str | None,
        password: str | None,
        session: aiohttp.ClientSession,
        cookies: dict[str, str] | None = None,
    ) -> None:
        """Initialize the API client.

        Args:
            email: Email address for login (optional if using cookies)
            password: Password for login (optional if using cookies)
            session: aiohttp session
            cookies: Optional dictionary of cookies to use instead of login
        """
        self._email = email or ""
        self._password = password or ""
        self._session = session
        self._use_cookies = cookies is not None
        self._initial_cookies = cookies if cookies else None

    async def login(self) -> bool:
        """Log in to Servco account and maintain session."""
        # If using cookies, skip login
        if self._use_cookies:
            return True

        try:
            # First, get the login page to extract CSRF token
            async with self._session.get(
                "https://myaccount.servcooil.com/Account/Login?ReturnUrl=%2F",
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.9",
                    # aiohttp automatically handles decompression, Accept-Encoding is optional
                    # but we include it to match browser behavior
                    "Accept-Encoding": "gzip, deflate, br, zstd",
                    "DNT": "1",
                    "Upgrade-Insecure-Requests": "1",
                },
            ) as response:
                if response.status != 200:
                    raise ServcoAPIError(
                        f"Failed to load login page: {response.status}"
                    )

                # Cookies are automatically handled by aiohttp session

                # Parse HTML to extract CSRF token
                # aiohttp automatically handles decompression, but ensure clean text
                html = await response.text()
                # Remove any null bytes that might cause issues
                html = html.replace("\x00", "")
                # Ensure we have HTML content
                if not html or not html.strip():
                    raise ServcoAPIError("Received empty HTML from login page")
                soup = BeautifulSoup(html, "html.parser")
                # Try multiple ways to find the CSRF token
                csrf_token_input = soup.find(
                    "input", {"name": "__RequestVerificationToken"}
                )
                # If not found by name, try finding by attribute
                if not csrf_token_input:
                    csrf_token_input = soup.find(
                        "input", attrs={"name": "__RequestVerificationToken"}
                    )
                # If still not found, try finding any input and check its name
                if not csrf_token_input:
                    all_inputs = soup.find_all("input")
                    for inp in all_inputs:
                        if inp.get("name") == "__RequestVerificationToken":
                            csrf_token_input = inp
                            break
                if not csrf_token_input:
                    raise ServcoAPIError(
                        f"Could not find CSRF token on login page. HTML: {html[:100]}"
                    )

                csrf_token = csrf_token_input.get("value")
                if not csrf_token:
                    raise ServcoAPIError("CSRF token has no value")

            # Now perform login POST
            # ASP.NET checkboxes send both true and false values
            # Use urlencode to properly format with duplicate keys
            from urllib.parse import urlencode

            form_data_parts = [
                ("__RequestVerificationToken", csrf_token),
                ("EmailAddress", self._email),
                ("Password", self._password),
                ("RememberMe", "true"),
                ("RememberMe", "false"),
            ]
            form_data = urlencode(form_data_parts)

            async with self._session.post(
                "https://myaccount.servcooil.com/Account/Login?ReturnUrl=%2F",
                data=form_data,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.9",
                    # aiohttp automatically handles decompression, Accept-Encoding is optional
                    # but we include it to match browser behavior
                    "Accept-Encoding": "gzip, deflate, br, zstd",
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Origin": "https://myaccount.servcooil.com",
                    "Referer": "https://myaccount.servcooil.com/Account/Login?ReturnUrl=%2F",
                    "DNT": "1",
                    "Upgrade-Insecure-Requests": "1",
                },
                allow_redirects=False,
            ) as response:
                # Check if login was successful (302 redirect to /)
                # aiohttp automatically handles cookies, so if we get redirected, cookies are set
                if response.status == 302 and response.headers.get("Location") == "/":
                    return True

                # If we get here, login likely failed
                if response.status == 200:
                    # Check if we're still on the login page (login failed)
                    html = await response.text()
                    if "Log In" in html or "Email Address" in html:
                        raise ServcoAuthenticationError(
                            "Login failed - invalid credentials"
                        )
                    # Otherwise, might have succeeded but no redirect
                    return True

                raise ServcoAPIError(f"Unexpected response status: {response.status}")

        except aiohttp.ClientError as err:
            raise ServcoAPIError(f"Network error during login: {err}") from err

    async def get_tank_data(self) -> dict[str, Any]:
        """Fetch tank data from the account."""
        # If using cookies, set them on first request if needed
        if self._use_cookies and self._initial_cookies:
            # Set cookies by updating the cookie jar
            # aiohttp's update_cookies accepts a dict and URL string
            self._session.cookie_jar.update_cookies(
                self._initial_cookies, "https://myaccount.servcooil.com"
            )
            self._initial_cookies = None  # Only set once

        # If using username/password, ensure we're logged in first
        if not self._use_cookies:
            # Check if we need to login (no auth cookie)
            cookies = self._session.cookie_jar
            has_auth_cookie = any(
                cookie.key == ".AspNet.ApplicationCookie" for cookie in cookies
            )
            if not has_auth_cookie:
                await self.login()

        try:
            async with self._session.get(
                "https://myaccount.servcooil.com/Tank",
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.9",
                    # aiohttp automatically handles decompression, Accept-Encoding is optional
                    # but we include it to match browser behavior
                    "Accept-Encoding": "gzip, deflate, br, zstd",
                    "DNT": "1",
                    "Upgrade-Insecure-Requests": "1",
                    "Referer": "https://myaccount.servcooil.com/",
                },
            ) as response:
                if response.status == 302:
                    # Session expired or not logged in, need to re-login
                    await self.login()
                    # Retry the request
                    return await self.get_tank_data()

                if response.status != 200:
                    raise ServcoAPIError(
                        f"Failed to fetch tank data: {response.status}"
                    )

                html = await response.text()
                # Remove any null bytes that might cause issues
                html = html.replace("\x00", "")
                soup = BeautifulSoup(html, "html.parser")

                # Parse tank data from HTML
                # Structure: Each tank has a section with title, size, location, percentage, gallons, etc.
                tanks: list[dict[str, Any]] = []

                # Get text content for parsing
                text_content = soup.get_text()

                # Find all tank sections - look for headings like "Oil Tank", "Fuel Tank"
                # Use finditer to find all tank headings and their positions
                tank_pattern = r"(Oil Tank|Fuel Tank|Propane Tank)"
                tank_matches = list(re.finditer(tank_pattern, text_content))

                # Process each tank section
                for idx, match in enumerate(tank_matches):
                    tank_type = match.group(1).strip()

                    # Get content from this tank to the next tank (or end of text)
                    start_pos = match.end()
                    if idx + 1 < len(tank_matches):
                        # Content until next tank
                        end_pos = tank_matches[idx + 1].start()
                        tank_content = text_content[start_pos:end_pos]
                    else:
                        # Last tank - get everything after
                        tank_content = text_content[start_pos:]

                    tank_data: dict[str, Any] = {
                        "type": tank_type,
                    }

                    # Parse tank size (e.g., "275 gal. | 02" or just "275 gal.")
                    size_match = re.search(
                        r"(\d+)\s*gal\.", tank_content, re.IGNORECASE
                    )
                    if size_match:
                        tank_data["tank_size"] = int(size_match.group(1))

                    # Parse address/location - look for street address pattern
                    # Pattern: number + street name + city, state zip
                    address_patterns = [
                        r"(\d+\s+[\w\s]+(?:Road|Street|Avenue|Lane|Drive|Court|Place|Way|Boulevard|Circle|Blvd|St|Ave|Dr|Ln|Ct|Pl)[\w\s]*,\s*[\w\s]+,\s*[A-Z]{2}\s+\d{5})",
                        r"(\d+\s+[\w\s]+(?:Road|Street|Avenue|Lane|Drive|Court|Place|Way|Boulevard|Circle|Blvd|St|Ave|Dr|Ln|Ct|Pl)[\w\s]*\s+[\w\s]+,\s*[A-Z]{2}\s+\d{5})",
                    ]
                    for pattern in address_patterns:
                        address_match = re.search(pattern, tank_content)
                        if address_match:
                            tank_data["location"] = address_match.group(1).strip()
                            break

                    # Parse percentage (e.g., "93%")
                    # Look for 1-3 digit percentages to avoid matching aria-valuenow like "92.59600"
                    # Match percentages that are likely in text content, not attributes
                    percentage_match = re.search(r"\b(\d{1,3})\s*%", tank_content)
                    if percentage_match:
                        percentage_value = float(percentage_match.group(1))
                        # Validate it's a reasonable percentage (0-100)
                        if 0 <= percentage_value <= 100:
                            tank_data["percentage"] = percentage_value

                    # Parse estimated gallons (e.g., "Approximately 231 gallons in tank")
                    gallons_match = re.search(
                        r"(?:Approximately|About|~)?\s*(\d+(?:\.\d+)?)\s*gallons?\s*(?:in tank|remaining)?",
                        tank_content,
                        re.IGNORECASE,
                    )
                    if gallons_match:
                        tank_data["estimated_gallons"] = float(gallons_match.group(1))

                    # Parse estimated next delivery (e.g., "Estimated Next Delivery: 1/19/2026")
                    next_delivery_match = re.search(
                        r"Estimated Next Delivery:\s*(\d{1,2}/\d{1,2}/\d{4})",
                        tank_content,
                        re.IGNORECASE,
                    )
                    if next_delivery_match:
                        tank_data["estimated_next_delivery"] = (
                            next_delivery_match.group(1)
                        )

                    # Parse ownership (e.g., "Customer Owned")
                    ownership_match = re.search(
                        r"(Customer Owned|Company Owned|Leased|Rental)",
                        tank_content,
                        re.IGNORECASE,
                    )
                    if ownership_match:
                        tank_data["ownership"] = ownership_match.group(1)

                    # Parse last delivery (e.g., "Last Delivery: 12/8/2025")
                    last_delivery_match = re.search(
                        r"Last Delivery:\s*(\d{1,2}/\d{1,2}/\d{4})",
                        tank_content,
                        re.IGNORECASE,
                    )
                    if last_delivery_match:
                        tank_data["last_delivery"] = last_delivery_match.group(1)

                    # Parse price per gallon (e.g., "$3.4400" / gal)
                    # Look for pattern: $X.XXXX / gal or $X.XX / gal
                    price_match = re.search(
                        r"\$\s*(\d+\.\d{2,4})\s*/?\s*gal", tank_content, re.IGNORECASE
                    )
                    if price_match:
                        tank_data["price_per_gallon"] = float(price_match.group(1))

                    # Only add tank if we found at least the tank type
                    if tank_data.get("type"):
                        tanks.append(tank_data)

                # Fallback: if we didn't find tanks by splitting, try to find at least one tank
                if not tanks:
                    # Try to find a single tank's data
                    tank_data: dict[str, Any] = {}

                    # Look for percentage
                    percentage_match = re.search(r"(\d+(?:\.\d+)?)\s*%", text_content)
                    if percentage_match:
                        tank_data["percentage"] = float(percentage_match.group(1))

                    # Look for estimated gallons
                    gallons_match = re.search(
                        r"(?:Approximately|About|~)?\s*(\d+(?:\.\d+)?)\s*gallons?\s*(?:in tank|remaining)?",
                        text_content,
                        re.IGNORECASE,
                    )
                    if gallons_match:
                        tank_data["estimated_gallons"] = float(gallons_match.group(1))
                        tank_data["type"] = "Tank"  # Default type
                        tanks.append(tank_data)

                return {"tanks": tanks}

        except aiohttp.ClientError as err:
            raise ServcoAPIError(f"Network error fetching tank data: {err}") from err
