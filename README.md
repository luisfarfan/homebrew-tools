# luisfarfan/tools

Homebrew tap for the FORJEN, AEGIS and REIN toolchain. **macOS on Apple Silicon only** for now.

| Name | Type | What it installs | Upstream |
| --- | --- | --- | --- |
| `forjen` | formula | `forjen` (prebuilt release binary) | [luisfarfan/forjen](https://github.com/luisfarfan/forjen) releases |
| `aegis` | formula | `aegis`, `aegis-presence`, shell completions (prebuilt) | [luisfarfan/aegis](https://github.com/luisfarfan/aegis) releases |
| `rein` | formula | `rein` in a private virtualenv (pure Python, no compilation) | PyPI [`rein-agentic-kit`](https://pypi.org/project/rein-agentic-kit/) |
| `aegis-studio` | cask | `AEGIS Studio.app` (needs the `aegis` formula) | luisfarfan/aegis releases |
| `forjen-desktop` | cask | `FORJEN.app` | not released yet: it appears here on the first `desktop-v*` release |

## Install

```bash
brew tap luisfarfan/tools
brew install luisfarfan/tools/forjen luisfarfan/tools/aegis luisfarfan/tools/rein
brew install --cask luisfarfan/tools/aegis-studio
```

Each tool is independent: install only the ones you need.

Homebrew 6 and later load third-party taps only when trusted
([Tap Trust](https://docs.brew.sh/Tap-Trust)). Installing a fully qualified name such as
`luisfarfan/tools/aegis` trusts that item. To use short names (`brew install aegis`), or if Homebrew
refuses to load an item, trust the tap once: `brew trust luisfarfan/tools`.

### AEGIS isolation

The AEGIS gateway can run as a hidden custodian user so that agents running as you cannot reach the
vault. That service runs a root-owned copy in `/usr/local/libexec/aegis`, which setup downloads and
verifies as root (it never copies the user-owned Homebrew binary):

```bash
sudo "$(brew --prefix)/opt/aegis/bin/aegis" isolation setup --apply     # once
sudo "$(brew --prefix)/opt/aegis/bin/aegis" isolation refresh --apply   # after every brew upgrade aegis
```

`aegis doctor` reports when the gateway runs another version than the CLI. `brew info aegis` repeats this.

## Upgrade

```bash
brew update
brew upgrade luisfarfan/tools/forjen luisfarfan/tools/aegis luisfarfan/tools/rein
brew upgrade --cask luisfarfan/tools/aegis-studio
```

Releases that ship `self check` / `self update` detect a Homebrew installation and print the
`brew upgrade` command instead of replacing files. Homebrew has no rollback: to go back, install
the previous release from GitHub Releases (standalone).

## Uninstall

```bash
brew uninstall --cask luisfarfan/tools/aegis-studio
brew uninstall luisfarfan/tools/forjen luisfarfan/tools/aegis luisfarfan/tools/rein
brew untap luisfarfan/tools
```

Uninstalling removes only what Homebrew installed. Your data stays where it is:

| Tool | Data that is kept |
| --- | --- |
| forjen | harness files in your repositories, its machine state in `$XDG_STATE_HOME/forjen` (default `~/.local/state/forjen`), local packs |
| aegis | the vault, identities and settings in `~/.local/share/aegis` (or `$AEGIS_HOME`), the macOS Keychain item "aegis", and with isolation `/var/aegis` plus the root-owned copy in `/usr/local/libexec/aegis` (remove it with `sudo "$(brew --prefix)/opt/aegis/bin/aegis" isolation remove --apply`, which still keeps the vault) |
| rein | everything it wrote into your projects and `~/.claude` |
| aegis-studio | `~/Library/Application Support/dev.aegis.studio` (preferences only) |

`brew uninstall --zap --cask aegis-studio` additionally deletes Studio's preferences and saved window
state. It never touches the AEGIS vault, keys or identities.

## Gatekeeper: first launch of the apps

AEGIS Studio and FORJEN Desktop are **ad-hoc signed**: there is no Apple Developer ID signature and
no notarization yet. Homebrew keeps the macOS quarantine attribute on cask downloads, so Gatekeeper
blocks the first launch. To approve the app once:

1. Open the app. macOS says it cannot verify the developer; close the dialog.
2. Open **System Settings → Privacy & Security**, scroll to **Security**, click **Open Anyway** next
   to the app's name, and confirm with your password or Touch ID.

An ad-hoc signature changes with every build, so macOS asks again after each upgrade.
Do not disable Gatekeeper and do not strip the quarantine attribute.

## How updates reach this tap

`.github/workflows/update.yml` runs every 30 minutes (and on demand) with only `contents: write` and
no other secrets. `scripts/update.py` (Python standard library only) adopts a release only if:

- it is the newest **stable** release (pre-releases and drafts are ignored; a lower version than the
  current one is refused as a downgrade). For `rein` the version comes from PyPI and is cross-checked
  with the GitHub release of the same version;
- **every expected asset** is present (the archive or app zip, `SHA256SUMS`; for `rein` also the
  sdist and wheel on GitHub from 3.1.0);
- the downloaded file's **sha256** matches `SHA256SUMS` (forjen before 0.7.0: the per-file
  `.sha256`), the digest GitHub records for the asset, and for `rein` the digest PyPI publishes;
- its **build-provenance attestation** verifies with
  `gh attestation verify <file> --repo <repo> --signer-repo <repo> --source-ref refs/tags/<tag> --deny-self-hosted-runners`.
  The attestation is mandatory for aegis and AEGIS Studio, forjen 0.7.0 and later, rein 3.1.0 and
  later, and FORJEN Desktop; any attestation that exists is always verified.

Then, on an Apple Silicon runner, the changed items must pass `brew style`,
`brew audit --strict --online`, `brew install` with `brew test` (formulae) or
`brew install --cask` (casks). Only then does `github-actions[bot]` commit to `main`. When nothing is
new, the run changes nothing. A refused release fails the run with the reason and leaves the tap
as it was.

Check locally (writes nothing):

```bash
GH_TOKEN=$(gh auth token) python3 scripts/update.py --dry-run
python3 -m unittest discover -s tests
```

## License

The tap's own files (formulae, casks, scripts, workflows) are under the [MIT License](LICENSE).
The software they install keeps its own license: forjen and aegis are Apache-2.0, rein is MIT.
