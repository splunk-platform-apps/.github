# Splunkbase Release Upload

This composite action uploads a packaged Splunk app to Splunkbase. After Splunkbase validates the package, the action updates the release with the supplied Markdown notes and configured compatibility. The app maintainer manages public visibility in Splunkbase.

## Usage

### Credentials

Provide `SPLUNKBASE_USERNAME` and `SPLUNKBASE_PASSWORD` for a Splunk account with edit access to the listing. Store them as GitHub Actions organization secrets granted to the calling repository or as repository secrets. When calling the reusable workflow, explicitly map both named secrets in the calling job's `secrets:` block.

### Publish from a GitHub release

Use the reusable Splunkbase release workflow to publish from a GitHub release. It checks out the caller's default branch for `.splunkbase`, downloads the package for the supplied tag, verifies its GitHub asset digest when available, and uses the release description as the notes.

The workflow finishes successfully without downloading or uploading anything if `.splunkbase` is missing or `SPLUNKBASE_ID` is unset or empty.

### Use the composite action directly

Use this step when the config, package, and Markdown notes are already available on the runner.

```yaml
- name: Upload package to Splunkbase
  uses: splunk-platform-apps/.github/actions/splunkbase-upload@v1
  with:
    config-path: .splunkbase
    release-version: "2.1.0"
    package-path: dist/my-app-2.1.0.tar.gz
    notes-path: release-notes.md
  env:
    SPLUNKBASE_USERNAME: ${{ secrets.SPLUNKBASE_USERNAME }}
    SPLUNKBASE_PASSWORD: ${{ secrets.SPLUNKBASE_PASSWORD }}
```

### Retry an upload

Run the action again with the same version and package to retry or sync edited notes. If Splunkbase already has that version with the same SHA-256 checksum, the action reuses the package and updates its metadata. If the checksums differ, the action fails.

## Inputs

All four inputs are required.

| Input | Description |
| --- | --- |
| `config-path` | Path to the app's `.splunkbase` file. |
| `release-version` | Splunkbase release version in `X.Y.Z` format. |
| `package-path` | Path to the app package. Its filename must end in `-<release-version>.tar.gz`. |
| `notes-path` | Path to the Markdown release notes. |

### `.splunkbase` configuration

Create a `.splunkbase` file at the root of the app repository. Set `SPLUNKBASE_ID` to the numeric Splunkbase listing ID. The Splunk and CIM compatibility settings are optional and accept comma-separated versions. Leave a setting empty or omit it to skip updating that field.

```dotenv
SPLUNKBASE_ID=3626
SPLUNKBASE_SPLUNK_VERSION=10.0,9.4
SPLUNKBASE_SPLUNK_CIM_VERSION=
```

## Outputs

The action declares zero GitHub Actions outputs. The step log reports whether the package was uploaded or reused and whether the release metadata was updated.

## References

- [Reusable Splunkbase release workflow](../../.github/workflows/reusable-splunkbase-release.yml)
- [Splunkbase API v2 documentation index](https://dev.splunk.com/enterprise/reference/)
- [Splunkbase API authentication](https://dev.splunk.com/enterprise/reference/splunkbase/splunkbase-api-auth/)
- [Manage Splunkbase apps and release visibility](https://dev.splunk.com/enterprise/docs/releaseapps/splunkbase/manage-splunkbase-apps/)
