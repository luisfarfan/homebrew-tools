"""Unit tests for scripts/update.py (stdlib unittest, no network)."""

import hashlib
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

TAP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TAP / "scripts"))

import update  # noqa: E402

FORJEN = next(p for p in update.PRODUCTS if p.name == "forjen")
AEGIS = next(p for p in update.PRODUCTS if p.name == "aegis")
REIN = next(p for p in update.PRODUCTS if p.name == "rein")
STUDIO = next(p for p in update.PRODUCTS if p.name == "aegis-studio")
DESKTOP = next(p for p in update.PRODUCTS if p.name == "forjen-desktop")

PAYLOAD = b"release bytes"
DIGEST = hashlib.sha256(PAYLOAD).hexdigest()
DL = "https://example.invalid/download/"


class FakeNet:
    """Serves a configurable set of releases; records attestation calls."""

    def __init__(self):
        self.releases_by_repo = {}
        self.files = {}  # url -> bytes
        self.attested = set()  # digests with an attestation
        self.attestation_ok = True
        self.pypi_data = None
        self.verified = []

    def add_release(self, repo, tag, assets, prerelease=False, draft=False, sums=None, digest=None):
        rel = {"tag_name": tag, "prerelease": prerelease, "draft": draft, "assets": []}
        for name in assets:
            url = DL + tag + "/" + name
            body = PAYLOAD
            if name == "SHA256SUMS":
                body = (sums or "").encode()
            elif name.endswith(".sha256"):
                body = (sums or "").encode()
            self.files[url] = body
            rel["assets"].append({"name": name, "browser_download_url": url, "digest": digest})
        self.releases_by_repo.setdefault(repo, []).append(rel)
        return rel

    # Net interface
    def releases(self, repo):
        return self.releases_by_repo.get(repo, [])

    def json(self, url):
        for repo, rels in self.releases_by_repo.items():
            for rel in rels:
                if url.endswith(f"/repos/{repo}/releases/tags/{rel['tag_name']}"):
                    return rel
        return None

    def text(self, url):
        return self.files[url].decode()

    def download(self, url, dest):
        dest.write_bytes(self.files.get(url, PAYLOAD))

    def pypi(self, project):
        return self.pypi_data

    def has_attestation(self, repo, digest):
        return digest in self.attested

    def verify_attestation(self, path, repo, tag):
        self.verified.append((path.name, repo, tag))
        return self.attestation_ok, "" if self.attestation_ok else "signature mismatch"


class UpdaterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for d in ("Formula", "Casks", "pending"):
            if (TAP / d).is_dir():
                shutil.copytree(TAP / d, self.tmp / d)
        # Baseline: the desktop cask is not published yet (its template waits in pending/).
        published = self.tmp / DESKTOP.path
        template = self.tmp / DESKTOP.template
        if published.exists():
            template.parent.mkdir(exist_ok=True)
            template.write_text(published.read_text())
            published.unlink()
        # The tests reason from fixed baselines, not from whatever the live tap pins today.
        self.pin(FORJEN, "0.5.0", "https://github.com/luisfarfan/forjen/releases/download/v0.5.0/forjen-v0.5.0-aarch64-apple-darwin.tar.gz")
        self.pin(AEGIS, "2.2.0", "https://github.com/luisfarfan/aegis/releases/download/v2.2.0/aegis-2.2.0-aarch64-apple-darwin.tar.gz")
        self.pin(REIN, "3.0.0", "https://files.pythonhosted.org/packages/8e/35/969459c666739d1ac78ee6d1f81c7cf7d6806061949f48c992440fcb1bb6/rein_agentic_kit-3.0.0.tar.gz")
        self.pin(STUDIO, "2.2.0", None)
        self.net = FakeNet()
        self.log = []

    def pin(self, product, version, url):
        path = self.tmp / product.path
        path.write_text(update.render(product, path.read_text(), version, url, "0" * 64))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_one(self, product, dry_run=False):
        before = (self.tmp / product.path).read_text() if (self.tmp / product.path).exists() else None
        (res,) = update.run([product], self.tmp, self.net, dry_run, log=self.log.append)
        after = (self.tmp / product.path).read_text() if (self.tmp / product.path).exists() else None
        return res, before, after

    def aegis_release(self, version, assets=None, sums_digest=DIGEST, **kw):
        tag = f"v{version}"
        archive = f"aegis-{version}-aarch64-apple-darwin.tar.gz"
        assets = assets if assets is not None else [archive, "SHA256SUMS"]
        sums = f"{sums_digest}  {archive}\n"
        return self.net.add_release("luisfarfan/aegis", tag, assets, sums=sums, **kw)

    # ---------------------------------------------------------------- required cases

    def test_already_current_is_a_no_op(self):
        self.aegis_release("2.2.0")
        res, before, after = self.run_one(AEGIS)
        self.assertEqual(res.status, "current")
        self.assertEqual(before, after)
        self.assertEqual(self.net.verified, [])

    def test_missing_asset_is_refused(self):
        self.aegis_release("2.3.0", assets=["aegis-2.3.0-aarch64-apple-darwin.tar.gz"])  # no SHA256SUMS
        self.net.attested.add(DIGEST)
        res, before, after = self.run_one(AEGIS)
        self.assertEqual(res.status, "refused")
        self.assertIn("missing assets: SHA256SUMS", res.detail)
        self.assertEqual(before, after)

    def test_bad_checksum_is_refused(self):
        self.aegis_release("2.3.0", sums_digest="0" * 64)
        self.net.attested.add(DIGEST)
        res, before, after = self.run_one(AEGIS)
        self.assertEqual(res.status, "refused")
        self.assertIn("checksum mismatch", res.detail)
        self.assertEqual(before, after)

    def test_github_digest_mismatch_is_refused(self):
        self.aegis_release("2.3.0", digest="sha256:" + "1" * 64)
        self.net.attested.add(DIGEST)
        res, _, _ = self.run_one(AEGIS)
        self.assertEqual(res.status, "refused")
        self.assertIn("GitHub asset digest", res.detail)

    def test_downgrade_is_refused(self):
        self.aegis_release("2.1.0")
        res, before, after = self.run_one(AEGIS)
        self.assertEqual(res.status, "refused")
        self.assertIn("downgrade 2.2.0 -> 2.1.0", res.detail)
        self.assertEqual(before, after)

    # ---------------------------------------------------------------- provenance

    def test_missing_mandatory_attestation_is_refused(self):
        self.aegis_release("2.3.0")
        res, before, after = self.run_one(AEGIS)
        self.assertEqual(res.status, "refused")
        self.assertIn("no build-provenance attestation", res.detail)
        self.assertEqual(before, after)

    def test_failed_attestation_is_refused(self):
        self.aegis_release("2.3.0")
        self.net.attested.add(DIGEST)
        self.net.attestation_ok = False
        res, _, _ = self.run_one(AEGIS)
        self.assertEqual(res.status, "refused")
        self.assertIn("attestation verification failed", res.detail)

    def test_verified_update_rewrites_url_and_sha(self):
        self.aegis_release("2.3.0")
        self.net.attested.add(DIGEST)
        res, _, after = self.run_one(AEGIS)
        self.assertEqual(res.status, "updated", res.detail)
        self.assertIn("/v2.3.0/aegis-2.3.0-aarch64-apple-darwin.tar.gz", after)
        self.assertIn(f'sha256 "{DIGEST}"', after)
        self.assertEqual(self.net.verified, [("aegis-2.3.0-aarch64-apple-darwin.tar.gz", "luisfarfan/aegis", "v2.3.0")])
        # idempotent: a second run is a no-op
        res2, before2, after2 = self.run_one(AEGIS)
        self.assertEqual(res2.status, "current")
        self.assertEqual(before2, after2)

    def test_dry_run_writes_nothing(self):
        self.aegis_release("2.3.0")
        self.net.attested.add(DIGEST)
        res, before, after = self.run_one(AEGIS, dry_run=True)
        self.assertEqual(res.status, "would-update")
        self.assertEqual(before, after)

    def test_cask_rewrites_version(self):
        self.net.add_release(
            "luisfarfan/aegis", "v2.3.0",
            ["AEGIS-Studio-2.3.0-aarch64-apple-darwin.app.zip", "SHA256SUMS"],
            sums=f"{DIGEST} *AEGIS-Studio-2.3.0-aarch64-apple-darwin.app.zip\n",
        )
        self.net.attested.add(DIGEST)
        res, _, after = self.run_one(STUDIO)
        self.assertEqual(res.status, "updated", res.detail)
        self.assertIn('version "2.3.0"', after)
        self.assertIn(f'sha256 "{DIGEST}"', after)

    # ---------------------------------------------------------------- release selection

    def test_prereleases_and_drafts_are_ignored(self):
        self.aegis_release("2.2.0")
        self.aegis_release("2.4.0", prerelease=True)
        self.aegis_release("2.5.0", draft=True)
        self.net.add_release("luisfarfan/aegis", "v2.6.0-rc.1", [])
        res, before, after = self.run_one(AEGIS)
        self.assertEqual(res.status, "current")
        self.assertEqual(before, after)

    def test_forjen_before_060_uses_per_file_checksum(self):
        name = "forjen-v0.5.1-aarch64-apple-darwin.tar.gz"
        self.net.add_release("luisfarfan/forjen", "v0.5.1", [name, name + ".sha256"], sums=f"{DIGEST}  {name}\n")
        res, _, after = self.run_one(FORJEN)
        self.assertEqual(res.status, "updated", res.detail)
        self.assertIn("v0.5.1/" + name, after)

    def test_forjen_070_requires_sums_and_attestation(self):
        name = "forjen-v0.7.0-aarch64-apple-darwin.tar.gz"
        self.net.add_release("luisfarfan/forjen", "v0.7.0", [name, name + ".sha256"], sums=f"{DIGEST}  {name}\n")
        res, _, _ = self.run_one(FORJEN)
        self.assertEqual(res.status, "refused")
        self.assertIn("missing assets: SHA256SUMS", res.detail)

    def test_desktop_tags_do_not_count_as_forjen_releases(self):
        self.net.add_release("luisfarfan/forjen", "v0.5.0", [])
        self.net.add_release("luisfarfan/forjen", "desktop-v9.0.0", [])
        res, _, _ = self.run_one(FORJEN)
        self.assertEqual(res.status, "current")

    def test_unpublished_desktop_cask_is_skipped(self):
        self.net.add_release("luisfarfan/forjen", "v0.5.0", [])
        res, _, after = self.run_one(DESKTOP)
        self.assertEqual(res.status, "unpublished")
        self.assertIsNone(after)

    def test_first_desktop_release_publishes_the_cask(self):
        name = "FORJEN-Desktop-0.1.0-aarch64-apple-darwin.app.zip"
        self.net.add_release("luisfarfan/forjen", "desktop-v0.1.0", [name, "SHA256SUMS"], sums=f"{DIGEST}  {name}\n")
        self.net.attested.add(DIGEST)
        res, _, after = self.run_one(DESKTOP)
        self.assertEqual(res.status, "updated", res.detail)
        self.assertIn('version "0.1.0"', after)
        self.assertIn(f'sha256 "{DIGEST}"', after)
        self.assertEqual(self.net.verified[0][2], "desktop-v0.1.0")
        self.assertFalse((self.tmp / DESKTOP.template).exists())

    # ---------------------------------------------------------------- rein / PyPI

    def pypi(self, version, sha=DIGEST):
        self.net.pypi_data = {
            "info": {"version": version},
            "urls": [{
                "filename": f"rein_agentic_kit-{version}.tar.gz",
                "packagetype": "sdist",
                "url": f"https://files.pythonhosted.org/packages/aa/bb/rein_agentic_kit-{version}.tar.gz",
                "digests": {"sha256": sha},
                "yanked": False,
            }],
        }

    def test_rein_310_requires_github_release(self):
        self.pypi("3.1.0")
        res, _, _ = self.run_one(REIN)
        self.assertEqual(res.status, "refused")
        self.assertIn("GitHub release rein--v3.1.0 not found", res.detail)

    def test_rein_310_cross_checked_and_attested(self):
        self.pypi("3.1.0")
        sdist, wheel = "rein_agentic_kit-3.1.0.tar.gz", "rein_agentic_kit-3.1.0-py3-none-any.whl"
        self.net.add_release(
            "luisfarfan/rein-agentic-kit", "rein--v3.1.0", [sdist, wheel, "SHA256SUMS"], sums=f"{DIGEST}  {sdist}\n"
        )
        self.net.attested.add(DIGEST)
        res, _, after = self.run_one(REIN)
        self.assertEqual(res.status, "updated", res.detail)
        self.assertIn("files.pythonhosted.org/packages/aa/bb/rein_agentic_kit-3.1.0.tar.gz", after)

    def test_rein_pypi_digest_mismatch_is_refused(self):
        self.pypi("3.0.1", sha="2" * 64)
        res, _, _ = self.run_one(REIN)
        self.assertEqual(res.status, "refused")
        self.assertIn("PyPI says", res.detail)

    def test_rein_prerelease_on_pypi_is_refused(self):
        self.pypi("3.1.0rc1")
        res, _, _ = self.run_one(REIN)
        self.assertEqual(res.status, "refused")
        self.assertIn("not a stable", res.detail)

    def test_parse_sums_formats(self):
        sums = update.parse_sums(f"{'A' * 64}  dir/x.tar.gz\n{'b' * 64} *y.zip\ngarbage\n")
        self.assertEqual(sums, {"x.tar.gz": "a" * 64, "y.zip": "b" * 64})


if __name__ == "__main__":
    unittest.main()
