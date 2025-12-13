"""Version management script for Servco integration."""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path


def get_current_version() -> str:
    """Get current version from manifest.json."""
    manifest_path = Path("custom_components/servco/manifest.json")
    with open(manifest_path, "r") as f:
        manifest = json.load(f)
    return manifest.get("version", "2024.1.0")


def increment_version(version: str, version_type: str = "patch") -> str:
    """Increment version following Home Assistant pattern: YYYY.MM.N"""
    match = re.match(r"(\d{4})\.(\d{1,2})\.(\d+)", version)
    if not match:
        raise ValueError(f"Invalid version format: {version}")
    
    year, month, patch = match.groups()
    year = int(year)
    month = int(month)
    patch = int(patch)
    
    # Get current date
    now = datetime.now()
    current_year = now.year
    current_month = now.month
    
    if version_type == "major":
        # Major: new year
        return f"{current_year}.1.1"
    elif version_type == "minor":
        # Minor: new month
        if current_year > year:
            return f"{current_year}.1.1"
        elif current_year == year and current_month > month:
            return f"{current_year}.{current_month}.1"
        else:
            # Same month, increment month (shouldn't happen, but handle it)
            if month == 12:
                return f"{year + 1}.1.1"
            return f"{year}.{month + 1}.1"
    else:  # patch
        # Patch: increment patch number
    if version_type == "major":
        # Major: new year
        return f"{current_year}.1.1"
    elif version_type == "minor":
        # Minor: new month
        if current_year > year:
            return f"{current_year}.1.1"
        elif current_year == year and current_month > month:
            return f"{current_year}.{current_month}.1"
        else:
            # Same month, increment month (shouldn't happen, but handle it)
            if month == 12:
                return f"{year + 1}.1.1"
            return f"{year}.{month + 1}.1"
    else:  # patch
        # Patch: increment patch number
        # If we're in a new year, reset to 1.1
        if current_year > year:
            return f"{current_year}.1.1"
        
        # If we're in a new month, reset to YYYY.MM.1
        if current_year == year and current_month > month:
            return f"{current_year}.{current_month}.1"
        
        # Same month, increment patch
        if current_year == year and current_month == month:
            return f"{year}.{month}.{patch + 1}"
        
        # Shouldn't happen, but handle it
        return f"{current_year}.{current_month}.1"


def update_manifest_version(version: str) -> None:
    """Update version in manifest.json."""
    manifest_path = Path("custom_components/servco/manifest.json")
    with open(manifest_path, "r") as f:
        manifest = json.load(f)
    
    manifest["version"] = version
    
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
    
    print(f"Updated manifest.json to version {version}")


def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="Manage version for Servco integration")
    subparsers = parser.add_subparsers(dest="command", help="Command to run")
    
    # Get version command
    get_parser = subparsers.add_parser("get", help="Get current version")
    
    # Increment version command
    increment_parser = subparsers.add_parser("increment", help="Increment version")
    increment_parser.add_argument(
        "--type",
        choices=["patch", "minor", "major"],
        default="patch",
        help="Version type to increment (default: patch)"
    )
    
    # Set version command
    set_parser = subparsers.add_parser("set", help="Set version to a specific value")
    set_parser.add_argument("version", help="Version to set (format: YYYY.MM.N)")
    
    args = parser.parse_args()
    
    if args.command == "get":
        version = get_current_version()
        print(version)
    elif args.command == "increment":
        current_version = get_current_version()
        version = increment_version(current_version, args.type)
        update_manifest_version(version)
        print(f"Version incremented to: {version}")
    elif args.command == "set":
        if not re.match(r"\d{4}\.\d{1,2}\.\d+", args.version):
            print(f"Error: Invalid version format: {args.version}")
            print("Expected format: YYYY.MM.N (e.g., 2024.12.1)")
            sys.exit(1)
        update_manifest_version(args.version)
        print(f"Version set to: {args.version}")
    else:
        # Backward compatibility: if no command, treat first arg as version to set
        if len(sys.argv) > 1:
            version = sys.argv[1]
            if not re.match(r"\d{4}\.\d{1,2}\.\d+", version):
                print(f"Error: Invalid version format: {version}")
                print("Expected format: YYYY.MM.N (e.g., 2024.12.1)")
                sys.exit(1)
            update_manifest_version(version)
            print(f"Version set to: {version}")
        else:
            parser.print_help()


if __name__ == "__main__":
    main()

