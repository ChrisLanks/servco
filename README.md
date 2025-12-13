# Servco Oil & Propane Home Assistant Integration

A Home Assistant custom integration for monitoring your Servco Oil & Propane account, including oil tank levels.

## Features

- Automatic login to Servco account
- Hourly updates of tank information (configurable)
- Session management with automatic re-authentication
- One sensor per tank (Oil Tank, Fuel Tank, Propane Tank, etc.)
- Each sensor includes:
  - **State**: Estimated gallons remaining
  - **Attributes**:
    - Location/Address
    - Percentage filled
    - Estimated gallons remaining
    - Estimated next delivery date
    - Ownership (Customer Owned, Company Owned, etc.)
    - Last delivery date
    - Tank size (gallons)
    - Tank type

## Installation

1. Copy the `custom_components/servco` folder to your Home Assistant `custom_components` directory.
2. Restart Home Assistant.
3. Go to **Settings** → **Devices & Services** → **Add Integration**.
4. Search for "Servco Oil & Propane" and follow the setup wizard.
5. Enter your email address and password.
6. Optionally configure the scan interval (default is 3600 seconds / 1 hour).

## Configuration

During setup, you can configure:

- **Email Address** (optional): Your Servco account email (required if not using cookies)
- **Password** (optional): Your Servco account password (required if not using cookies)
- **Cookies JSON** (optional): Paste cookies as a JSON object string (e.g., `{".AspNet.ApplicationCookie": "value", ...}`). Alternative to username/password.
- **Cookies File** (optional): Path to a JSON file containing cookies (relative to Home Assistant config directory). Alternative to username/password.
- **Scan Interval**: How often to update data (minimum 300 seconds / 5 minutes, default 3600 seconds / 1 hour)

**Note**: You must provide either email/password OR cookies (JSON string or file path), not both.

## How It Works

1. The integration authenticates using either:
   - Email/password login (automatically handles CSRF tokens and session management)
   - Pre-provided cookies (from JSON string or file)
2. It maintains the session by keeping authentication cookies active.
3. Every hour (or your configured interval), it fetches tank data from `https://myaccount.servcooil.com/Tank`.
4. If using email/password and the session expires, it automatically re-authenticates.
5. Tank data is parsed from the HTML and exposed as Home Assistant sensors.

## Using Cookies

If you prefer to use cookies instead of username/password:

1. **Export cookies from your browser** (using a browser extension or developer tools)
2. **Format as JSON**: Create a JSON object with cookie name/value pairs:
   ```json
   {
     ".AspNet.ApplicationCookie": "your-cookie-value-here",
     "__RequestVerificationToken": "token-value",
     ...
   }
   ```
3. **Option A - Paste JSON**: Paste the JSON string into the "Cookies JSON" field during setup
4. **Option B - Use File**: Save the JSON to a file (e.g., `servco_cookies.json`) in your Home Assistant config directory and enter the filename in "Cookies File"

**Important**: Cookies will expire. You'll need to update them periodically or switch back to username/password authentication.

## Sensors

The integration creates one sensor for each tank in your account (e.g., "Servco Oil Tank", "Servco Fuel Tank").

Each sensor's **state** shows the estimated gallons remaining in the tank.

Each sensor includes the following **attributes**:
- `location`: Physical address of the tank
- `percentage_filled`: Percentage of tank capacity filled
- `estimated_gallons_remaining`: Estimated gallons remaining (same as state)
- `estimated_next_delivery`: Estimated date of next delivery (MM/DD/YYYY format)
- `ownership`: Ownership type (e.g., "Customer Owned")
- `last_delivery`: Date of last delivery (MM/DD/YYYY format)
- `tank_size_gallons`: Total capacity of the tank in gallons
- `tank_type`: Type of tank (e.g., "Oil Tank", "Fuel Tank")

## Notes

- The integration uses web scraping to extract data from the Servco website.
- The tank data parsing uses regex patterns to find percentage and gallon values. You may need to refine the parsing logic in `api.py` based on the actual HTML structure of your account page.
- The integration respects the website's session management and will automatically re-login when needed.

## Troubleshooting

If sensors are not updating:

1. Check the Home Assistant logs for errors.
2. Verify your credentials are correct.
3. The tank data parsing may need adjustment based on the actual HTML structure. Check the logs for the raw HTML if needed.

## Development

The integration structure follows Home Assistant's best practices:

- `manifest.json`: Integration metadata and dependencies
- `config_flow.py`: User configuration flow
- `api.py`: API client for Servco website interaction
- `coordinator.py`: Data update coordinator for scheduled updates
- `sensor.py`: Sensor entities for tank data
- `__init__.py`: Integration setup and teardown

### Development Setup

#### Prerequisites

- Python 3.11 or later (3.11+ recommended for full test compatibility)
- pip

#### Setting Up the Development Environment

1. **Create a virtual environment:**

   ```bash
   # On Linux/macOS/WSL
   python3.11 -m venv venv
   # Or if python3.11 is not available:
   python3 -m venv venv
   
   # On Windows
   python -m venv venv
   ```

2. **Activate the virtual environment:**

   ```bash
   # On Linux/macOS/WSL
   source venv/bin/activate
   
   # On Windows
   venv\Scripts\activate
   ```

3. **Install dependencies:**

   ```bash
   # Install production dependencies
   pip install -r requirements.txt
   
   # Install test dependencies (includes homeassistant for testing)
   pip install -r requirements_test.txt
   
   # Install homeassistant for testing (requires Python 3.11+)
   pip install "homeassistant>=2024.1.0"
   ```

### Testing

The project includes comprehensive tests. Run them with:

```bash
# Run all tests with verbose output
pytest tests/ -v

# Run tests with coverage report
pytest tests/ -v --cov=custom_components/servco --cov-report=term

# Run a specific test file
pytest tests/test_api.py -v
```

### Code Quality

Before committing, ensure your code passes linting and formatting:

```bash
# Format code with black
black custom_components tests scripts --line-length 100

# Run pylint (warnings are acceptable)
pylint custom_components/servco --disable=import-error,no-member,too-few-public-methods,too-many-arguments,too-many-locals,too-many-branches,too-many-statements

# Or use the setup script (Linux/macOS/WSL)
./scripts/setup_and_test.sh
```

**Note**: Pre-commit hooks are configured to automatically run black and pylint before each commit. Install them with:

```bash
pip install pre-commit
pre-commit install
```

### CI/CD

The project uses GitHub Actions for:
- Automated linting and code quality checks
- Running tests on multiple Python versions
- Automated releases
- Dependabot for dependency updates

See `.github/workflows/` for workflow definitions.

### Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup and contribution guidelines.

