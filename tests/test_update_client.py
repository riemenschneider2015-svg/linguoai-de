import hashlib
import io
import json
import unittest
import urllib.request
from unittest.mock import patch
from urllib.error import URLError

from linguoai.update_client import (
    Release,
    UpdateError,
    _ReleaseRedirect,
    download_wheel,
    latest_release,
    version_key,
)

REPO = "riemenschneider2015-svg/linguoai-de"
BASE = f"https://github.com/{REPO}/releases"
FILENAME = "linguoai-2.10.0-py3-none-any.whl"
URL = f"{BASE}/download/v2.10.0/{FILENAME}"
WHEEL = b"example wheel"
DIGEST = hashlib.sha256(WHEEL).hexdigest()


def release_json(**changes):
    asset = {
        "name": FILENAME,
        "browser_download_url": URL,
        "state": "uploaded",
        "size": len(WHEEL),
        "digest": f"sha256:{DIGEST}",
    }
    return {
        "tag_name": "v2.10.0",
        "draft": False,
        "prerelease": False,
        "published_at": "2026-12-14T19:44:23Z",
        "assets": [{"name": "source.zip"}, asset],
        **changes,
    }


class Response(io.BytesIO):
    status = 200


class UpdateClientTests(unittest.TestCase):
    def setUp(self):
        opener = patch("linguoai.update_client.urllib.request.build_opener")
        self.open = opener.start().return_value.open
        self.addCleanup(opener.stop)

    def test_numeric_version_order_and_strict_syntax(self):
        self.assertGreater(version_key("2.10.0"), version_key("2.9.9"))
        for value in ("v2.3.1", "2.3", "2.03.1", "2.3.1rc1", "2.3.1\n", "../2.3.1", None, 2):
            with self.subTest(value=value), self.assertRaises(ValueError):
                version_key(value)

    def test_check_does_not_download_until_requested(self):
        self.open.side_effect = [Response(json.dumps(release_json()).encode()), Response(WHEEL)]
        release = latest_release()
        self.assertEqual(self.open.call_count, 1)
        request = self.open.call_args.args[0]
        self.assertEqual(request.full_url, f"https://api.github.com/repos/{REPO}/releases/latest")
        self.assertFalse(request.has_header("Authorization"))
        self.assertGreater(self.open.call_args.kwargs["timeout"], 0)
        self.assertEqual(release, Release("2.10.0", DIGEST, len(WHEEL)))
        self.assertEqual(release.filename, FILENAME)
        self.assertEqual(release.page_url, f"{BASE}/tag/v2.10.0")
        self.assertEqual(download_wheel(release), WHEEL)
        self.assertEqual(self.open.call_count, 2)
        self.assertEqual(self.open.call_args.args[0].full_url, URL)

    def test_rejects_unpublished_ambiguous_and_invalid_releases(self):
        assets = release_json()["assets"]
        for metadata in (
            None,
            {},
            release_json(draft=True),
            release_json(prerelease=True),
            release_json(published_at=None),
            release_json(tag_name="v2.10.0-beta"),
            release_json(assets=[]),
            release_json(assets=assets * 2),
            release_json(assets=[None]),
        ):
            with self.subTest(metadata=metadata), self.assertRaises(UpdateError):
                self.open.return_value = Response(json.dumps(metadata).encode())
                latest_release()

    def test_only_exact_verified_github_wheel_is_accepted(self):
        for change in (
            {"state": "pending"},
            {"browser_download_url": URL.replace("github.com", "example.org")},
            {"digest": f"sha1:{DIGEST}"},
            {"digest": "sha256:abc"},
            {"digest": None},
            {"size": True},
            {"size": 0},
            {"size": 100 * 1024**2},
        ):
            with self.subTest(change=change), self.assertRaises(UpdateError):
                metadata = release_json()
                metadata["assets"][1].update(change)
                self.open.return_value = Response(json.dumps(metadata).encode())
                latest_release()

    def test_bad_download_fails_closed(self):
        release = Release("2.10.0", DIGEST, len(WHEEL))
        for data in (WHEEL[:-1], WHEEL + b"+", WHEEL.upper()):
            with self.subTest(data=data), self.assertRaises(UpdateError):
                self.open.return_value = Response(data)
                download_wheel(release)

    def test_rejects_oversized_or_malformed_json_and_network_errors(self):
        for data in (b" " * 1024**2 + json.dumps(release_json()).encode(), b"<html>"):
            self.open.return_value = Response(data)
            with self.assertRaises(UpdateError):
                latest_release()
        self.open.side_effect = TimeoutError()
        with self.assertRaises(UpdateError):
            latest_release()

    @patch("linguoai.update_client.time.sleep")
    def test_connection_resets_are_retried_but_bounded(self, sleep):
        reset = URLError(ConnectionResetError())
        self.open.side_effect = [reset, Response(WHEEL), reset, reset, reset]
        release = Release("2.10.0", DIGEST, len(WHEEL))
        self.assertEqual(download_wheel(release), WHEEL)
        with self.assertRaises(UpdateError):
            download_wheel(release)
        self.assertEqual(self.open.call_count, 5)
        self.assertEqual(sleep.call_count, 3)

    def test_only_one_https_redirect_to_github_assets(self):
        handler = _ReleaseRedirect()
        target = "https://release-assets.githubusercontent.com/download"

        def redirect(source, destination):
            req = urllib.request.Request(source)
            return handler.redirect_request(req, None, 302, "", {}, destination)

        self.assertEqual(redirect(URL, target).full_url, target)
        for source, destination in (
            (URL, target.replace("https:", "http:")),
            (URL, target.replace(".com", ".com.example.org")),
            (URL, target.replace(".com", ".com@example.org")),
            ("https://api.github.com/repos/test", target),
            (target, target),
        ):
            with self.subTest(destination=destination), self.assertRaises(UpdateError):
                redirect(source, destination)
