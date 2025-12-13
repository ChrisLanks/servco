# Versioning

This integration follows Home Assistant's versioning scheme: **YYYY.MM.N**

- **YYYY**: Year (e.g., 2024, 2025)
- **MM**: Month (1-12)
- **N**: Patch number (starts at 1, increments for each release in the same month)

## Examples

- `2024.12.1` - First release in December 2024
- `2024.12.2` - Second release in December 2024
- `2025.1.1` - First release in January 2025 (year resets, month resets to 1)

## Version Management

### Automatic Increment

To automatically increment the version based on the current date:

```bash
python scripts/version.py
```

This will:
- If same month: increment patch number (e.g., 2024.12.1 → 2024.12.2)
- If new month: reset to YYYY.MM.1 (e.g., 2024.12.5 → 2025.1.1)
- If new year: reset to YYYY.1.1 (e.g., 2024.12.5 → 2025.1.1)

### Manual Version

To set a specific version:

```bash
python scripts/version.py 2024.12.3
```

### Current Version

The current version is stored in `custom_components/servco/manifest.json`:

```json
{
  "version": "2024.12.1"
}
```

## Release Process

1. Update version: `python scripts/version.py`
2. Commit changes: `git add custom_components/servco/manifest.json && git commit -m "Bump version to X.Y.Z"`
3. Create tag: `git tag vX.Y.Z`
4. Push: `git push && git push --tags`
5. Create GitHub release with the tag

The GitHub Actions release workflow will automatically:
- Validate the version format
- Update the manifest.json
- Create a release zip file
- Upload it to the GitHub release

