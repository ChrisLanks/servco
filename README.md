# Servco Oil & Propane Home Assistant Integration

A Home Assistant custom integration for monitoring your Servco Oil & Propane account, including oil tank levels. This is a small east coast company located in Connecticut.

Here is an example of what you can create:

<img width="377" height="614" alt="image" src="https://github.com/user-attachments/assets/e868fcf6-d542-4b6b-b2b9-cf3a6f1b82fd" />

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

[![Add repository on my Home Assistant][repository-badge]][repository-url]

Manual:

1. Copy the `custom_components/servco` folder to your Home Assistant `custom_components` directory.
2. Restart Home Assistant.
3. Go to **Settings** → **Devices & Services** → **Add Integration**.
4. Search for "Servco Oil & Propane" and follow the setup wizard.
5. Enter your email address and password.
6. Optionally configure the scan interval (default is 3600 seconds / 1 hour).

## Configuration/ Set up

During setup, you can configure:

- **Email Address** (optional): Your Servco account email (required if not using cookies)
- **Password** (optional): Your Servco account password (required if not using cookies)
- **Cookies JSON** (optional): Paste cookies as a JSON object string (e.g., `{".AspNet.ApplicationCookie": "value", ...}`). Alternative to username/password.
- **Cookies File** (optional): Path to a JSON file containing cookies (relative to Home Assistant config directory). Alternative to username/password.
- **Scan Interval**: How often to update data (minimum 300 seconds / 5 minutes, default 3600 seconds / 1 hour)

**Note**: You must provide either email/password OR cookies (JSON string or file path), not both.

## Recommneded yaml for frontend:
```
type: custom:vertical-stack-in-card
cards:
  - type: custom:mushroom-title-card
    title: Oil Tank
    subtitle: Servco
  - type: custom:mushroom-template-card
    entity: sensor.servco_tank_1
    primary: Servco Oil Tank
    secondary: |
      {{ state_attr(entity, 'percentage_filled') | round(1) }}% full
    icon: mdi:oil-tank
    icon_color: >
      {% set p = state_attr(entity, 'percentage_filled') | float(0) %} {% if p >
      75 %} green {% elif p > 40 %} orange {% else %} red {% endif %}
    layout: vertical
    tap_action:
      action: more-info
  - type: custom:bar-card
    entity: sensor.servco_tank_1
    attribute: percentage_filled
    name: Tank Fill Level
    unit_of_measurement: "%"
    direction: up
    height: 200px
    width: 90px
    min: 0
    max: 100
    decimal: 1
    severity:
      - color: red
        from: 0
        to: 40
      - color: orange
        from: 40
        to: 75
      - color: green
        from: 75
        to: 100
  - type: custom:mushroom-template-card
    entity: sensor.servco_tank_1
    primary: Gallons Remaining
    secondary: >
      {{ state_attr(entity, 'estimated_gallons_remaining') | round(0) }} / {{
      state_attr(entity, 'tank_size_gallons') }} gal
    icon: mdi:water-percent
    icon_color: blue
  - type: custom:mushroom-template-card
    entity: sensor.servco_tank_1
    primary: Estimated Value Remaining
    secondary: |
      ${{
        (
          state_attr(entity, 'estimated_gallons_remaining') | float(0)
          * state_attr(entity, 'price_per_gallon') | float(0)
        ) | round(2)
      }}
    icon: mdi:currency-usd
    icon_color: green
  - type: entities
    title: Delivery Information
    entities:
      - type: attribute
        entity: sensor.servco_tank_1
        attribute: last_delivery
        name: Last Delivery
        icon: mdi:truck-check
      - type: attribute
        entity: sensor.servco_tank_1
        attribute: estimated_next_delivery
        name: Next Expected Delivery
        icon: mdi:truck-delivery
      - type: attribute
        entity: sensor.servco_tank_1
        attribute: price_per_gallon
        name: Price per Gallon
        icon: mdi:gas-station

```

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
4. Add to your configuration.yaml for additional logs:
```logger:
  default: warning
  logs:
    custom_components.servco: debug
```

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

[repository-badge]: https://img.shields.io/badge/Add%20repository%20to%20my-Home%20Assistant-41BDF5?logo=home-assistant&style=for-the-badge
[repository-url]: https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FChrisLanks%2Fservco




