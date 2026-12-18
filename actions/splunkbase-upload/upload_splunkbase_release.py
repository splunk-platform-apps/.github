#!/usr/bin/env python3
"""Upload a local release package and its metadata to Splunkbase."""

import argparse
import hashlib
import json
import os
import re
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import requests
from markdown_it import MarkdownIt
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

SPLUNK_LOGIN = "https://api.splunk.com/2.0/rest/login/splunk"
SPLUNKBASE_API = "https://api.splunkbase.splunk.com/api/v2"
BULLET_MARKER = re.compile(r"^([ \t]*(?:>[ \t]*)*)[-*](?=[ \t]|$)", re.MULTILINE)


class SplunkbaseClient:
    """Publish releases over an authenticated Splunkbase API session."""

    def __init__(self, session):
        self._session = session

    @classmethod
    @contextmanager
    def connect(cls, credentials):
        with cls._request(
            requests, "Splunk login", "GET", SPLUNK_LOGIN, auth=credentials
        ) as response:
            token = response.json()["data"]["token"]
        if not token:
            raise RuntimeError("Splunk login returned an empty token.")

        with requests.Session() as session:
            session.headers["Authorization"] = f"Bearer {token}"
            retries = Retry(
                total=2,
                allowed_methods={"GET"},
                status_forcelist=(429, 500, 502, 503, 504),
                backoff_factor=1,
                respect_retry_after_header=False,
            )
            session.mount("https://", HTTPAdapter(max_retries=retries))
            yield cls(session)

    def publish_release(self, app_id, version, package, digest, metadata):
        app = f"apps/{app_id}"
        releases = self._api_request("GET", f"{app}/")["releases"]
        existing = next(
            (release for release in releases if release["release_name"] == version), None
        )
        if existing is None:
            self._upload_package(app, package)
        elif existing.get("sha256") != digest:
            raise RuntimeError(
                f"Splunkbase version {version} already has a different package checksum."
            )
        else:
            print(f"Splunkbase already has the GitHub package for {version}.")

        updated = self._api_request("PUT", f"{app}/releases/{version}/", json=metadata)
        if updated["name"] != version or not release_notes_match(
            metadata["release_notes"], updated.get("release_notes")
        ):
            raise RuntimeError(
                f"Splunkbase did not confirm the release notes update for {version}."
            )
        print(f"Synced GitHub release notes to Splunkbase version {version}.")

    def _upload_package(self, app, package):
        progress = self._api_request("GET", f"{app}/packages/in_progress/")["in_progress"]
        if progress is not False:
            raise RuntimeError(
                "Splunkbase is already validating a package. Retry after it finishes."
            )

        presigned = self._api_request("POST", "presigned_url/", json={"filename": package.name})
        upload_url, fields = presigned["url"], presigned["fields"]
        if (
            not upload_url.startswith("https://")
            or not isinstance(fields, dict)
            or not fields.get("key")
            or not all(isinstance(value, str) for value in fields.values())
        ):
            raise RuntimeError("Splunkbase returned invalid presigned S3 upload parameters.")

        # Keep the bearer token on Splunkbase requests. S3 requires the file field last.
        with package.open("rb") as source:
            response = self._request(
                requests,
                "S3 package upload",
                "POST",
                upload_url,
                data=fields,
                files={"file": (package.name, source)},
                timeout=120,
            )
            response.close()
        s3_key = fields["key"].replace("${filename}", package.name)
        upload = self._api_request(
            "POST",
            f"{app}/upload/",
            files={"filename": (None, package.name), "s3_key": (None, s3_key)},
        )
        package_id = int(upload["id"])
        print(f"Splunkbase accepted package {package_id} for validation.", flush=True)
        self._wait_for_validation(package_id)

    def _wait_for_validation(self, package_id):
        deadline = time.monotonic() + 600
        while True:
            validation = self._api_request("GET", f"apps/validation/{package_id}/")
            status = validation["result"]
            if status == "Pass":
                return
            if status == "Fail":
                print(json.dumps(validation.get("details"), ensure_ascii=True))
                raise RuntimeError(f"Splunkbase validation failed for package {package_id}.")
            if status != "Pending":
                raise RuntimeError(
                    f"Unexpected Splunkbase validation result for package {package_id}."
                )
            if time.monotonic() >= deadline:
                raise RuntimeError(f"Timed out waiting for Splunkbase package {package_id}.")
            time.sleep(5)

    def _api_request(self, method, resource, **kwargs):
        with self._request(
            self._session,
            f"Splunkbase {method} {resource}",
            method,
            f"{SPLUNKBASE_API}/{resource}",
            **kwargs,
        ) as response:
            return response.json()

    @staticmethod
    def _request(client, operation, method, url, *, timeout=60, **kwargs):
        try:
            response = client.request(
                method, url, timeout=(10, timeout), allow_redirects=False, **kwargs
            )
        except requests.RequestException as exc:
            raise RuntimeError(f"{operation} failed ({type(exc).__name__}).") from None
        if not 200 <= response.status_code < 300:
            status = response.status_code
            response.close()
            raise RuntimeError(f"{operation} returned HTTP {status}.")
        return response


def load_config(path):
    settings = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator or not key.strip():
            raise ValueError(f"Expected KEY=value in {path.name}.")
        settings[key.strip()] = value.strip()

    app_id = settings.get("SPLUNKBASE_ID", "")
    if not re.fullmatch(r"[1-9][0-9]*", app_id):
        raise ValueError("Set SPLUNKBASE_ID to the numeric app ID in .splunkbase.")

    metadata = {}
    for key, field in (
        ("SPLUNKBASE_SPLUNK_VERSION", "product_versions"),
        ("SPLUNKBASE_SPLUNK_CIM_VERSION", "CIM_versions"),
    ):
        versions = [version.strip() for version in settings.get(key, "").split(",")]
        if any(versions):
            if not all(versions):
                raise ValueError(f"Remove empty entries from {key} in .splunkbase.")
            metadata[field] = versions
    return app_id, metadata


def release_notes_match(expected, actual):
    if not isinstance(actual, str):
        return False

    expected = expected.rstrip("\r\n")
    actual = actual.rstrip("\r\n")
    if actual == expected:
        return True

    # Allow only bullet marker substitutions, then check that they preserve the
    # rendered Markdown. A leading dash can also be literal text in a code block.
    if BULLET_MARKER.sub(r"\1-", actual) != BULLET_MARKER.sub(r"\1-", expected):
        return False

    markdown = MarkdownIt()
    return markdown.render(actual) == markdown.render(expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--notes", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", args.version):
        raise ValueError("Expected a release version in X.Y.Z format.")
    if not args.package.name.endswith(f"-{args.version}.tar.gz"):
        raise ValueError("The package filename must match the release version.")

    credentials = (os.environ.get("SPLUNKBASE_USERNAME"), os.environ.get("SPLUNKBASE_PASSWORD"))
    if not all(credentials):
        raise ValueError("Set the SPLUNKBASE_USERNAME and SPLUNKBASE_PASSWORD Actions secrets.")

    app_id, metadata = load_config(args.config)
    # Preserve the release description's original line endings and trailing newlines.
    metadata["release_notes"] = args.notes.read_bytes().decode("utf-8")
    with args.package.open("rb") as package:
        digest = hashlib.file_digest(package, "sha256").hexdigest()
    with SplunkbaseClient.connect(credentials) as client:
        client.publish_release(app_id, args.version, args.package, digest, metadata)


if __name__ == "__main__":
    try:
        main()
    except requests.RequestException as exc:
        print(f"Release request failed ({type(exc).__name__}).", file=sys.stderr)
        sys.exit(1)
    except (KeyError, OSError, RuntimeError, TypeError, ValueError) as exc:
        print(exc, file=sys.stderr)
        sys.exit(1)
