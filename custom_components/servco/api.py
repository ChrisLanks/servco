"""API client for Servco Oil & Propane."""

import logging
import re
from typing import Any
from urllib.parse import urlencode

import aiohttp
from bs4 import BeautifulSoup
from yarl import URL

_LOGGER = logging.getLogger(__name__)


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
        _LOGGER.debug(
            "Initialized ServcoAPI: email=%s, use_cookies=%s, has_cookies=%s",
            self._email if self._email else "None",
            self._use_cookies,
            bool(self._initial_cookies),
        )

    async def login(self) -> bool:
        """Log in to Servco account and maintain session."""
        # If using cookies, skip login
        if self._use_cookies:
            _LOGGER.debug("Skipping login - using cookies for authentication")
            return True

        _LOGGER.debug("Starting login process for email: %s", self._email)
        try:
            # First, get the login page to extract CSRF token
            login_url = "https://myaccount.servcooil.com/Account/Login?ReturnUrl=%2F"
            _LOGGER.debug("Fetching login page: %s", login_url)
            async with self._session.get(
                login_url,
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
                # Safely convert headers to dict for logging
                try:
                    headers_dict = dict(response.headers)
                except (TypeError, AttributeError):
                    headers_dict = str(response.headers)
                _LOGGER.debug(
                    "Login page response: status=%s, headers=%s",
                    response.status,
                    headers_dict,
                )
                if response.status != 200:
                    raise ServcoAPIError(
                        f"Failed to load login page: {response.status}"
                    )

                # Cookies are automatically handled by aiohttp session
                _LOGGER.debug(
                    "Cookies after login page fetch: %s",
                    [
                        (
                            f"{cookie.key}={cookie.value[:20]}..."
                            if len(cookie.value) > 20
                            else f"{cookie.key}={cookie.value}"
                        )
                        for cookie in self._session.cookie_jar
                    ],
                )

                # Parse HTML to extract CSRF token
                # aiohttp automatically handles decompression, but ensure clean text
                html = await response.text()
                _LOGGER.debug("Received HTML from login page: %d bytes", len(html))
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
                _LOGGER.debug("Extracted CSRF token: %s...", csrf_token[:20])

            # Now perform login POST
            _LOGGER.debug("Submitting login form with email: %s", self._email)
            # ASP.NET checkboxes send both true and false values
            # Use urlencode to properly format with duplicate keys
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
                _LOGGER.debug(
                    "Login POST response: status=%s, location=%s",
                    response.status,
                    response.headers.get("Location"),
                )
                # Check if login was successful (302 redirect to /)
                # aiohttp automatically handles cookies, so if we get redirected, cookies are set
                if response.status == 302 and response.headers.get("Location") == "/":
                    _LOGGER.debug("Login successful - redirected to /")
                    _LOGGER.debug(
                        "Cookies after successful login: %s",
                        [
                            (
                                f"{cookie.key}={cookie.value[:20]}..."
                                if len(cookie.value) > 20
                                else f"{cookie.key}={cookie.value}"
                            )
                            for cookie in self._session.cookie_jar
                        ],
                    )
                    return True

                # If we get here, login likely failed
                if response.status == 200:
                    # Check if we're still on the login page (login failed)
                    html = await response.text()
                    _LOGGER.debug("Login POST returned 200, checking HTML content")
                    if "Log In" in html or "Email Address" in html:
                        _LOGGER.warning("Login failed - still on login page")
                        raise ServcoAuthenticationError(
                            "Login failed - invalid credentials"
                        )
                    # Otherwise, might have succeeded but no redirect
                    _LOGGER.debug(
                        "Login may have succeeded (200 but not on login page)"
                    )
                    return True

                _LOGGER.error("Unexpected login response status: %s", response.status)
                raise ServcoAPIError(f"Unexpected response status: {response.status}")

        except aiohttp.ClientError as err:
            _LOGGER.error("Network error during login: %s", err, exc_info=True)
            raise ServcoAPIError(f"Network error during login: {err}") from err
        except Exception as err:
            _LOGGER.error("Unexpected error during login: %s", err, exc_info=True)
            raise

    async def get_tank_data(self) -> dict[str, Any]:
        """Fetch tank data from the account."""
        _LOGGER.debug("Fetching tank data")
        # If using cookies, set them on first request if needed
        if self._use_cookies and self._initial_cookies:
            # Set cookies by updating the cookie jar
            # aiohttp's update_cookies accepts a dict and yarl.URL object
            base_url = URL("https://myaccount.servcooil.com")
            _LOGGER.debug(
                "Setting cookies for tank data request: %s",
                list(self._initial_cookies.keys()),
            )
            self._session.cookie_jar.update_cookies(self._initial_cookies, base_url)
            self._initial_cookies = None  # Only set once

        # If using username/password, ensure we're logged in first
        if not self._use_cookies:
            # Check if we need to login (no auth cookie)
            cookies = self._session.cookie_jar
            has_auth_cookie = any(
                cookie.key == ".AspNet.ApplicationCookie" for cookie in cookies
            )
            _LOGGER.debug("Auth cookie present: %s", has_auth_cookie)
            if not has_auth_cookie:
                _LOGGER.debug("No auth cookie found, logging in")
                await self.login()

        try:
            tank_url = "https://myaccount.servcooil.com/Tank"
            _LOGGER.debug("Fetching tank data from: %s", tank_url)
            async with self._session.get(
                tank_url,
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
                # Safely convert headers to dict for logging
                try:
                    headers_dict = dict(response.headers)
                except (TypeError, AttributeError):
                    headers_dict = str(response.headers)
                _LOGGER.debug(
                    "Tank data response: status=%s, headers=%s",
                    response.status,
                    headers_dict,
                )
                if response.status == 302:
                    # Session expired or not logged in, need to re-login
                    _LOGGER.warning(
                        "Session expired (302 redirect), re-authenticating and retrying"
                    )
                    await self.login()
                    # Retry the request
                    return await self.get_tank_data()

                if response.status != 200:
                    _LOGGER.error(
                        "Failed to fetch tank data: status=%s", response.status
                    )
                    raise ServcoAPIError(
                        f"Failed to fetch tank data: {response.status}"
                    )

                html = await response.text()
                _LOGGER.debug("Received HTML from tank page: %d bytes", len(html))
                # Remove any null bytes that might cause issues
                html = html.replace("\x00", "")
                soup = BeautifulSoup(html, "html.parser")
                _LOGGER.debug("Parsed HTML with BeautifulSoup")

                # Parse tank data from HTML
                # Structure: Each tank is in a div with class "tank-row select-row"
                tanks: list[dict[str, Any]] = []

                # Find all tank rows - look for divs with class containing "tank-row"
                # BeautifulSoup class_ can be a string, list, or None
                def has_tank_row_class(class_attr):
                    """Check if class attribute contains 'tank-row'."""
                    if not class_attr:
                        return False
                    if isinstance(class_attr, list):
                        return any("tank-row" in str(c) for c in class_attr)
                    return "tank-row" in str(class_attr)

                tank_rows = soup.find_all("div", class_=has_tank_row_class)
                _LOGGER.debug("Found %d tank-row div(s) in HTML", len(tank_rows))

                # If no tank-row divs found, try alternative class names
                if not tank_rows:
                    _LOGGER.debug(
                        "No tank-row divs found, trying alternative selectors"
                    )
                    # Try finding by box-body which contains tank rows
                    box_bodies = soup.find_all("div", class_="box-body")
                    for box_body in box_bodies:
                        # Look for rows within box-body
                        rows = box_body.find_all(
                            "div", class_=lambda x: x and "row" in str(x)
                        )
                        for row in rows:
                            # Check if this row contains tank information
                            if (
                                row.find("span", class_="text-larger")
                                or "Tank" in row.get_text()
                            ):
                                tank_rows.append(row)
                                _LOGGER.debug("Found tank row via box-body search")
                    _LOGGER.debug(
                        "Found %d tank row(s) via alternative search", len(tank_rows)
                    )

                # Process each tank row
                for idx, tank_row in enumerate(tank_rows):
                    tank_data: dict[str, Any] = {}

                    # Get text content for this specific tank row
                    tank_text = tank_row.get_text(separator=" ", strip=True)
                    _LOGGER.debug("Tank %d text content: %s", idx + 1, tank_text[:200])

                    # Find tank type - look for span with class "text-larger" within the tank row
                    # Make sure we're searching within the tank-row div, not the whole document
                    # The tank type should be in a paragraph within col-sm-6 col-md-3
                    tank_info_div = tank_row.find(
                        "div",
                        class_=lambda x: x
                        and "col-sm-6" in str(x)
                        and "col-md-3" in str(x),
                    )
                    if tank_info_div:
                        tank_type_span = tank_info_div.find(
                            "span", class_="text-larger"
                        )
                        if tank_type_span:
                            tank_type = tank_type_span.get_text(strip=True)
                            # Validate it's actually a tank type, not user name
                            if tank_type in ["Oil Tank", "Fuel Tank", "Propane Tank"]:
                                tank_data["type"] = tank_type
                                _LOGGER.debug(
                                    "Found tank type from span: %s", tank_type
                                )
                            else:
                                # Not a valid tank type, try text search
                                _LOGGER.debug(
                                    "Found span text '%s' but not a valid tank type, trying text search",
                                    tank_type,
                                )
                                tank_type_match = re.search(
                                    r"(Oil Tank|Fuel Tank|Propane Tank)",
                                    tank_info_div.get_text(),
                                    re.IGNORECASE,
                                )
                                if tank_type_match:
                                    tank_data["type"] = tank_type_match.group(1)
                                    _LOGGER.debug(
                                        "Found tank type from text: %s",
                                        tank_data["type"],
                                    )
                                else:
                                    tank_data["type"] = "Tank"
                        else:
                            # No span found, search in div text
                            tank_type_match = re.search(
                                r"(Oil Tank|Fuel Tank|Propane Tank)",
                                tank_info_div.get_text(),
                                re.IGNORECASE,
                            )
                            if tank_type_match:
                                tank_data["type"] = tank_type_match.group(1)
                            else:
                                tank_data["type"] = "Tank"
                    else:
                        # Fallback: search for tank type in tank row text
                        tank_type_match = re.search(
                            r"(Oil Tank|Fuel Tank|Propane Tank)",
                            tank_text,
                            re.IGNORECASE,
                        )
                        if tank_type_match:
                            tank_data["type"] = tank_type_match.group(1)
                            _LOGGER.debug(
                                "Found tank type from text search: %s",
                                tank_data["type"],
                            )
                        else:
                            # Default to "Tank" if not found
                            tank_data["type"] = "Tank"
                            _LOGGER.warning(
                                "Could not determine tank type, defaulting to 'Tank'"
                            )

                    # Parse tank size (e.g., "275 gal. | 02" or just "275 gal.")
                    size_match = re.search(r"(\d+)\s*gal\.", tank_text, re.IGNORECASE)
                    if size_match:
                        tank_data["tank_size"] = int(size_match.group(1))
                        _LOGGER.debug("Found tank size: %s", tank_data["tank_size"])

                    # Parse address/location - look in the col-sm-6 col-md-2 div (location column)
                    def has_location_class(class_attr):
                        """Check if class contains both col-sm-6 and col-md-2."""
                        if not class_attr:
                            return False
                        class_str = (
                            " ".join(class_attr)
                            if isinstance(class_attr, list)
                            else str(class_attr)
                        )
                        return "col-sm-6" in class_str and "col-md-2" in class_str

                    location_div = tank_row.find("div", class_=has_location_class)
                    if location_div:
                        location_text = location_div.get_text(separator=" ", strip=True)
                        # Clean up the location text (remove extra whitespace)
                        location_text = re.sub(r"\s+", " ", location_text).strip()
                        if location_text:
                            tank_data["location"] = location_text
                            _LOGGER.debug("Found location: %s", location_text)

                    # Parse percentage from progress bar aria-valuenow or text
                    progress_bar = tank_row.find("div", class_="progress-bar")
                    if progress_bar:
                        # Try aria-valuenow first (more accurate)
                        aria_value = progress_bar.get("aria-valuenow")
                        if aria_value:
                            try:
                                percentage_value = float(aria_value)
                                if 0 <= percentage_value <= 100:
                                    tank_data["percentage"] = percentage_value
                                    _LOGGER.debug(
                                        "Found percentage from aria-valuenow: %s",
                                        percentage_value,
                                    )
                            except (ValueError, TypeError):
                                pass

                        # Fallback: get percentage from text content
                        if "percentage" not in tank_data:
                            progress_text = progress_bar.get_text(strip=True)
                            percentage_match = re.search(
                                r"(\d{1,3})\s*%", progress_text
                            )
                            if percentage_match:
                                percentage_value = float(percentage_match.group(1))
                                if 0 <= percentage_value <= 100:
                                    tank_data["percentage"] = percentage_value
                                    _LOGGER.debug(
                                        "Found percentage from text: %s",
                                        percentage_value,
                                    )

                    # Parse estimated gallons (e.g., "Approximately 231 gallons in tank")
                    gallons_match = re.search(
                        r"(?:Approximately|About|~)?\s*(\d+(?:\.\d+)?)\s*gallons?\s*(?:in tank|remaining)?",
                        tank_text,
                        re.IGNORECASE,
                    )
                    if gallons_match:
                        tank_data["estimated_gallons"] = float(gallons_match.group(1))
                        _LOGGER.debug(
                            "Found estimated gallons: %s",
                            tank_data["estimated_gallons"],
                        )

                    # Parse estimated next delivery (e.g., "Estimated Next Delivery: 1/19/2026")
                    next_delivery_match = re.search(
                        r"Estimated Next Delivery:\s*(\d{1,2}/\d{1,2}/\d{4})",
                        tank_text,
                        re.IGNORECASE,
                    )
                    if next_delivery_match:
                        tank_data["estimated_next_delivery"] = (
                            next_delivery_match.group(1)
                        )
                        _LOGGER.debug(
                            "Found estimated next delivery: %s",
                            tank_data["estimated_next_delivery"],
                        )

                    # Parse ownership (e.g., "Customer Owned")
                    ownership_match = re.search(
                        r"(Customer Owned|Company Owned|Leased|Rental)",
                        tank_text,
                        re.IGNORECASE,
                    )
                    if ownership_match:
                        tank_data["ownership"] = ownership_match.group(1)
                        _LOGGER.debug("Found ownership: %s", tank_data["ownership"])

                    # Parse last delivery (e.g., "Last Delivery: 12/8/2025")
                    last_delivery_match = re.search(
                        r"Last Delivery:\s*(\d{1,2}/\d{1,2}/\d{4})",
                        tank_text,
                        re.IGNORECASE,
                    )
                    if last_delivery_match:
                        tank_data["last_delivery"] = last_delivery_match.group(1)
                        _LOGGER.debug(
                            "Found last delivery: %s", tank_data["last_delivery"]
                        )

                    # Parse price per gallon (e.g., "$3.3400" / gal)
                    # Look for pattern: $X.XXXX / gal or $X.XX / gal
                    price_match = re.search(
                        r"\$\s*(\d+\.\d{2,4})\s*/?\s*gal", tank_text, re.IGNORECASE
                    )
                    if price_match:
                        tank_data["price_per_gallon"] = float(price_match.group(1))
                        _LOGGER.debug(
                            "Found price per gallon: %s", tank_data["price_per_gallon"]
                        )

                    # Only add tank if we found at least the tank type
                    if tank_data.get("type"):
                        _LOGGER.debug(
                            "Parsed tank %d: type=%s, gallons=%s, percentage=%s, location=%s",
                            idx + 1,
                            tank_data.get("type"),
                            tank_data.get("estimated_gallons"),
                            tank_data.get("percentage"),
                            tank_data.get("location"),
                        )
                        tanks.append(tank_data)

                # Fallback: if we didn't find tanks by div structure, try text-based parsing
                if not tanks:
                    _LOGGER.debug(
                        "No tanks found with div structure, trying fallback text parsing"
                    )
                    text_content = soup.get_text()
                    tank_pattern = r"(Oil Tank|Fuel Tank|Propane Tank)"
                    tank_matches = list(re.finditer(tank_pattern, text_content))
                    _LOGGER.debug("Found %d tank(s) in text content", len(tank_matches))

                    for idx, match in enumerate(tank_matches):
                        tank_type = match.group(1).strip()
                        start_pos = match.end()
                        if idx + 1 < len(tank_matches):
                            end_pos = tank_matches[idx + 1].start()
                            tank_content = text_content[start_pos:end_pos]
                        else:
                            tank_content = text_content[start_pos:]

                        tank_data: dict[str, Any] = {"type": tank_type}

                        # Parse basic fields
                        size_match = re.search(
                            r"(\d+)\s*gal\.", tank_content, re.IGNORECASE
                        )
                        if size_match:
                            tank_data["tank_size"] = int(size_match.group(1))

                        percentage_match = re.search(r"\b(\d{1,3})\s*%", tank_content)
                        if percentage_match:
                            percentage_value = float(percentage_match.group(1))
                            if 0 <= percentage_value <= 100:
                                tank_data["percentage"] = percentage_value

                        gallons_match = re.search(
                            r"(?:Approximately|About|~)?\s*(\d+(?:\.\d+)?)\s*gallons?\s*(?:in tank|remaining)?",
                            tank_content,
                            re.IGNORECASE,
                        )
                        if gallons_match:
                            tank_data["estimated_gallons"] = float(
                                gallons_match.group(1)
                            )
                            tanks.append(tank_data)
                            _LOGGER.debug(
                                "Added fallback tank: type=%s, gallons=%s",
                                tank_type,
                                tank_data.get("estimated_gallons"),
                            )

                _LOGGER.debug("Returning %d tank(s) total", len(tanks))
                return {"tanks": tanks}

        except aiohttp.ClientError as err:
            _LOGGER.error("Network error fetching tank data: %s", err, exc_info=True)
            raise ServcoAPIError(f"Network error fetching tank data: {err}") from err
        except Exception as err:
            _LOGGER.error("Unexpected error fetching tank data: %s", err, exc_info=True)
            raise
