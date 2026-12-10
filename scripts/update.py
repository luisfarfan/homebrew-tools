#!/usr/bin/env python3
"""Bump the tap's formulae and casks to the latest verified upstream release.

Standard library only. For every product this:

1. finds the newest stable release (GitHub Releases, or PyPI for rein, cross-checked
   against the matching GitHub release when it exists);
2. requires every expected asset to be present;
3. downloads the pinned asset and checks its sha256 against SHA256SUMS (per-file
   ``.sha256`` only for forjen < 0.7.0), the GitHub asset digest and, for rein, PyPI;
4. verifies the GitHub build-provenance attestation with ``gh attestation verify``
   whenever one exists, and refuses when one is mandatory but missing;
5. refuses downgrades and ignores pre-releases and drafts;
6. rewrites version/url/sha256 in the formula or cask.

Nothing is written with ``--dry-run``. Already-current products are a no-op.

Exit codes: 0 all fine (changed or not), 3 at least one product refused (the others
were still processed), 1 unexpected error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parent.parent
GITHUB_API = "https://api.github.com"
PYPI_API = "https://pypi.org/pypi"
USER_AGENT = "homebrew-tools-updater"
STABLE = r"(\d+\.\d+\.\d+)"


@dataclass(frozen=True)
class Product:
    name: str
    kind: str  # "formula" | "cask"
    path: str  # relative to the tap root
    repo: str  # GitHub owner/repo
    tag: str  # tag template, e.g. "v{version}"
    asset: str  # the asset the formula/cask pins
    extra_assets: tuple = ()  # also required in the GitHub release
    sums_from: Optional[str] = "0.0.0"  # SHA256SUMS mandatory from this version
    attest_from: Optional[str] = "0.0.0"  # attestation mandatory from this version
    pypi: Optional[str] = None  # PyPI project: version comes from PyPI
    template: Optional[str] = None  # unpublished cask, rendered on its first release

    def tag_for(self, version: str) -> str:
        return self.tag.format(version=version)

    def tag_regex(self) -> re.Pattern:
        return re.compile("^" + re.escape(self.tag).replace(re.escape("{version}"), STABLE) + "$")

    def asset_for(self, version: str) -> str:
        return self.asset.format(version=version)


PRODUCTS = (
    Product(
        name="forjen",
        kind="formula",
        path="Formula/forjen.rb",
        repo="luisfarfan/forjen",
        tag="v{version}",
        asset="forjen-v{version}-aarch64-apple-darwin.tar.gz",
        sums_from="0.7.0",
        attest_from="0.7.0",
    ),
    Product(
        name="aegis",
        kind="formula",
        path="Formula/aegis.rb",
        repo="luisfarfan/aegis",
        tag="v{version}",
        asset="aegis-{version}-aarch64-apple-darwin.tar.gz",
    ),
    Product(
        name="rein",
        kind="formula",
        path="Formula/rein.rb",
        repo="luisfarfan/rein-agentic-kit",
        tag="rein--v{version}",
        asset="rein_agentic_kit-{version}.tar.gz",
        extra_assets=("rein_agentic_kit-{version}-py3-none-any.whl",),
        sums_from="3.1.0",
        attest_from="3.1.0",
        pypi="rein-agentic-kit",
    ),
    Product(
        name="aegis-studio",
        kind="cask",
        path="Casks/aegis-studio.rb",
        repo="luisfarfan/aegis",
        tag="v{version}",
        asset="AEGIS-Studio-{version}-aarch64-apple-darwin.app.zip",
    ),
    Product(
        name="forjen-desktop",
        kind="cask",
        path="Casks/forjen-desktop.rb",
        repo="luisfarfan/forjen",
        tag="desktop-v{version}",
        asset="FORJEN-Desktop-{version}-aarch64-apple-darwin.app.zip",
        template="pending/forjen-desktop.rb.in",
    ),
)


class Refused(Exception):
    """The release must not be adopted; the formula/cask is left untouched."""


def vtuple(version: str) -> tuple:
    if not re.fullmatch(STABLE, version):
        raise Refused(f"{version!r} is not a stable X.Y.Z version (pre-release?)")
    return tuple(int(p) for p in version.split("."))


def at_least(version: str, floor: Optional[str]) -> bool:
    return floor is not None and vtuple(version) >= vtuple(floor)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_sums(text: str) -> dict:
    """`<hex>  <name>` or `<hex> *<name>` lines, as written by shasum/sha256sum."""
    sums = {}
    for line in text.splitlines():
        m = re.fullmatch(r"\s*([0-9a-fA-F]{64})\s+\*?(\S.*?)\s*", line)
        if m:
            sums[Path(m.group(2)).name] = m.group(1).lower()
    return sums


# --------------------------------------------------------------------------- network


class Net:
    """Everything that leaves the machine. Unit tests replace it."""

    def __init__(self) -> None:
        self.token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")

    def _open(self, url: str, api: bool):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        if api and url.startswith(GITHUB_API):
            req.add_header("Accept", "application/vnd.github+json")
            req.add_header("X-GitHub-Api-Version", "2022-11-28")
            if self.token:
                req.add_header("Authorization", f"Bearer {self.token}")
        return urllib.request.urlopen(req, timeout=60)

    def json(self, url: str):
        """Parsed JSON, or None on 404."""
        try:
            with self._open(url, api=True) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise

    def text(self, url: str) -> str:
        with self._open(url, api=False) as r:
            return r.read().decode("utf-8")

    def download(self, url: str, dest: Path) -> None:
        with self._open(url, api=False) as r, dest.open("wb") as f:
            shutil.copyfileobj(r, f)

    def releases(self, repo: str) -> list:
        return self.json(f"{GITHUB_API}/repos/{repo}/releases?per_page=100") or []

    def pypi(self, project: str):
        return self.json(f"{PYPI_API}/{project}/json")

    def has_attestation(self, repo: str, digest: str) -> bool:
        data = self.json(f"{GITHUB_API}/repos/{repo}/attestations/sha256:{digest}")
        return bool(data and data.get("attestations"))

    def verify_attestation(self, path: Path, repo: str, tag: str) -> tuple:
        cmd = [
            "gh", "attestation", "verify", str(path),
            "--repo", repo,
            "--signer-repo", repo,
            "--source-ref", f"refs/tags/{tag}",
            "--deny-self-hosted-runners",
        ]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        except FileNotFoundError:
            return False, "gh is not installed"
        return p.returncode == 0, (p.stdout + p.stderr).strip()


# --------------------------------------------------------------------------- files


def asset_version_regex(product: Product) -> re.Pattern:
    return re.compile(
        re.escape(product.asset).replace(re.escape("{version}"), r"(?P<v>[0-9][0-9A-Za-z.\-]*)")
    )


def read_current(product: Product, root: Path) -> Optional[dict]:
    path = root / product.path
    if not path.exists():
        return None
    text = path.read_text()
    sha = re.search(r'^  sha256 "([0-9a-f]{64})"$', text, re.M)
    if product.kind == "cask":
        ver = re.search(r'^  version "([^"]+)"$', text, re.M)
        version = ver.group(1) if ver else None
    else:
        url = re.search(r'^  url "([^"]+)"$', text, re.M)
        m = asset_version_regex(product).search(url.group(1)) if url else None
        version = m.group("v") if m else None
    if not version or not sha:
        raise Refused(f"cannot read the current version/sha256 of {product.path}")
    return {"version": version, "sha256": sha.group(1)}


def render(product: Product, text: str, version: str, url: str, sha: str) -> str:
    def sub(pattern: str, repl: str, s: str) -> str:
        new, n = re.subn(pattern, lambda _m: repl, s, count=1, flags=re.M)
        if n != 1:
            raise Refused(f"{product.path}: no line matches {pattern!r}")
        return new

    if product.kind == "cask":
        text = sub(r'^  version "[^"]+"$', f'  version "{version}"', text)
    else:
        text = sub(r'^  url "[^"]+"$', f'  url "{url}"', text)
    return sub(r'^  sha256 "[0-9a-f]{64}"$', f'  sha256 "{sha}"', text)


# --------------------------------------------------------------------------- policy


@dataclass
class Result:
    name: str
    status: str  # current | updated | would-update | refused | unpublished
    current: Optional[str] = None
    latest: Optional[str] = None
    detail: str = ""
    path: str = ""
    kind: str = ""
    checks: list = field(default_factory=list)


def newest_github_release(product: Product, net: Net) -> Optional[dict]:
    rx = product.tag_regex()
    best = None
    for rel in net.releases(product.repo):
        if rel.get("draft") or rel.get("prerelease"):
            continue
        m = rx.match(rel.get("tag_name", ""))
        if not m:
            continue
        if best is None or vtuple(m.group(1)) > vtuple(best[0]):
            best = (m.group(1), rel)
    if best is None:
        return None
    return {"version": best[0], "release": best[1]}


def github_release_for(product: Product, version: str, net: Net) -> Optional[dict]:
    tag = product.tag_for(version)
    rel = net.json(f"{GITHUB_API}/repos/{product.repo}/releases/tags/{tag}")
    if rel and (rel.get("draft") or rel.get("prerelease")):
        raise Refused(f"GitHub release {tag} is a draft or pre-release")
    return rel


def pypi_latest(product: Product, net: Net) -> dict:
    data = net.pypi(product.pypi)
    if not data:
        raise Refused(f"PyPI project {product.pypi} not found")
    version = data["info"]["version"]
    vtuple(version)  # refuses pre-releases
    files = data.get("urls") or data.get("releases", {}).get(version, [])
    name = product.asset_for(version)
    sdist = next((f for f in files if f["filename"] == name and f["packagetype"] == "sdist"), None)
    if sdist is None:
        raise Refused(f"PyPI {product.pypi} {version} has no sdist {name}")
    if sdist.get("yanked"):
        raise Refused(f"PyPI {product.pypi} {version} sdist is yanked")
    return {"version": version, "url": sdist["url"], "sha256": sdist["digests"]["sha256"]}


def assets_by_name(release: dict) -> dict:
    return {a["name"]: a for a in release.get("assets", [])}


def check(product: Product, root: Path, net: Net, workdir: Path) -> tuple:
    """Return (Result, new file text or None)."""
    res = Result(product.name, "current", path=product.path, kind=product.kind)
    cur = read_current(product, root)
    if cur is None and product.template is None:
        raise Refused(f"{product.path} does not exist")
    res.current = cur["version"] if cur else None

    # 1. the newest stable version
    pypi = None
    if product.pypi:
        pypi = pypi_latest(product, net)
        version = pypi["version"]
        release = github_release_for(product, version, net)
    else:
        found = newest_github_release(product, net)
        if found is None:
            if cur is None:
                res.status = "unpublished"
                res.detail = f"no stable {product.tag_for('*')} release yet"
                return res, None
            raise Refused(f"no stable release matching {product.tag} in {product.repo}")
        version, release = found["version"], found["release"]
    res.latest = version

    # 2. idempotence and downgrades
    if cur is not None:
        if vtuple(version) == vtuple(cur["version"]):
            res.detail = "up to date"
            return res, None
        if vtuple(version) < vtuple(cur["version"]):
            raise Refused(f"downgrade {cur['version']} -> {version} refused")

    tag = product.tag_for(version)
    name = product.asset_for(version)
    sums_required = at_least(version, product.sums_from)
    attest_required = at_least(version, product.attest_from)

    # 3. every expected asset present
    assets = assets_by_name(release) if release else {}
    if release is None and (sums_required or not pypi):
        raise Refused(f"GitHub release {tag} not found in {product.repo}")
    expected = [] if release is None else [name, *(a.format(version=version) for a in product.extra_assets)]
    sums_asset = None
    if release is not None:
        if sums_required or "SHA256SUMS" in assets:
            sums_asset = "SHA256SUMS"
        elif name + ".sha256" in assets or not pypi:
            sums_asset = name + ".sha256"  # legacy per-file checksum (forjen < 0.7.0)
        if sums_asset:
            expected.append(sums_asset)
    missing = [a for a in expected if a not in assets]
    if missing:
        raise Refused(f"release {tag} is missing assets: {', '.join(missing)}")
    if expected:
        res.checks.append(f"assets present: {', '.join(expected)}")

    # 4. download and checksum
    path = workdir / name
    url = pypi["url"] if pypi else assets[name]["browser_download_url"]
    net.download(url, path)
    digest = sha256_file(path)

    if sums_asset:
        source = sums_asset
        sums = parse_sums(net.text(assets[source]["browser_download_url"]))
        if name not in sums:
            raise Refused(f"{source} of {tag} has no entry for {name}")
        if sums[name] != digest:
            raise Refused(f"checksum mismatch for {name}: {source} says {sums[name]}, download is {digest}")
        res.checks.append(f"sha256 matches {source}")
    if release is not None:
        gh_digest = (assets.get(name, {}).get("digest") or "").removeprefix("sha256:")
        if gh_digest and gh_digest != digest:
            raise Refused(f"checksum mismatch for {name}: GitHub asset digest is {gh_digest}")
    if pypi:
        if pypi["sha256"] != digest:
            raise Refused(f"checksum mismatch for {name}: PyPI says {pypi['sha256']}, download is {digest}")
        res.checks.append("sha256 matches PyPI" + (" and the GitHub release" if release else ""))

    # 5. provenance
    if net.has_attestation(product.repo, digest):
        ok, out = net.verify_attestation(path, product.repo, tag)
        if not ok:
            raise Refused(f"attestation verification failed for {name}: {out}")
        res.checks.append(f"attestation verified ({product.repo}, refs/tags/{tag})")
    elif attest_required:
        raise Refused(f"{name} has no build-provenance attestation in {product.repo} (mandatory)")
    else:
        res.checks.append("no attestation (not mandatory for this version)")

    # 6. rewrite
    if cur is None:
        text = (root / product.template).read_text()
    else:
        text = (root / product.path).read_text()
    pinned_url = pypi["url"] if pypi else assets[name]["browser_download_url"]
    new = render(product, text, version, pinned_url, digest)
    res.status = "would-update"
    res.detail = f"{res.current or 'unpublished'} -> {version}"
    return res, new


def run(products, root: Path, net: Net, dry_run: bool, log: Callable = print) -> list:
    results = []
    with tempfile.TemporaryDirectory(prefix="tap-update-") as tmp:
        for product in products:
            workdir = Path(tmp) / product.name
            workdir.mkdir()
            try:
                res, new = check(product, root, net, workdir)
            except Refused as e:
                res = Result(product.name, "refused", detail=str(e), path=product.path, kind=product.kind)
                new = None
            except (urllib.error.URLError, OSError, ValueError, KeyError) as e:
                res = Result(product.name, "refused", detail=f"error: {e}", path=product.path, kind=product.kind)
                new = None
            if new is not None and not dry_run:
                (root / product.path).parent.mkdir(parents=True, exist_ok=True)
                (root / product.path).write_text(new)
                if product.template and res.current is None:
                    (root / product.template).unlink()  # published: the cask now lives in Casks/
                res.status = "updated"
            results.append(res)
            log(f"{res.name:15} {res.status:12} {res.detail}")
            for c in res.checks:
                log(f"{'':15}   - {c}")
    return results


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="verify everything, write nothing")
    ap.add_argument("--only", action="append", default=[], help="limit to these products")
    ap.add_argument("--summary", type=Path, help="write a JSON summary here")
    ap.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)

    products = [p for p in PRODUCTS if not args.only or p.name in args.only]
    unknown = set(args.only) - {p.name for p in PRODUCTS}
    if unknown:
        ap.error(f"unknown product(s): {', '.join(sorted(unknown))}")

    results = run(products, args.root, Net(), args.dry_run)
    summary = {
        "changed": [
            {"name": r.name, "kind": r.kind, "path": r.path, "from": r.current, "to": r.latest}
            for r in results
            if r.status in ("updated", "would-update")
        ],
        "refused": [{"name": r.name, "reason": r.detail} for r in results if r.status == "refused"],
        "results": [r.__dict__ for r in results],
    }
    if args.summary:
        args.summary.write_text(json.dumps(summary, indent=2) + "\n")
    return 3 if summary["refused"] else 0


if __name__ == "__main__":
    sys.exit(main())
