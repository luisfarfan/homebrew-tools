cask "aegis-studio" do
  version "2.3.0"
  sha256 "1ced3c0ba8a4d7a003dc2f35c9090cb2087f70d06db54421db608ba471a502b5"

  url "https://github.com/luisfarfan/aegis/releases/download/v#{version}/AEGIS-Studio-#{version}-aarch64-apple-darwin.app.zip"
  name "AEGIS Studio"
  desc "Desktop console for the AEGIS secret custodian"
  homepage "https://github.com/luisfarfan/aegis"

  livecheck do
    url :url
    strategy :github_latest
  end

  depends_on arch: :arm64
  depends_on formula: "luisfarfan/tools/aegis"
  depends_on macos: :monterey

  app "AEGIS Studio.app"

  uninstall quit: "dev.aegis.studio"

  # Only Studio's own preferences and macOS window state. The vault, keys and
  # identities (~/.local/share/aegis, $AEGIS_HOME, /var/aegis) are never removed.
  zap trash: [
    "~/Library/Application Support/dev.aegis.studio",
    "~/Library/Saved Application State/dev.aegis.studio.savedState",
  ]

  caveats <<~EOS
    AEGIS Studio is ad-hoc signed: it has no Apple Developer ID signature and
    is not notarized. Homebrew keeps the quarantine attribute, so macOS
    Gatekeeper blocks the first launch. To approve it once:
      1. Open "AEGIS Studio" (macOS reports it cannot verify the developer).
      2. Open System Settings > Privacy & Security, scroll to Security and
         click "Open Anyway" next to "AEGIS Studio", then confirm.
    Ad-hoc signatures change with every build, so macOS asks again after
    each upgrade. Do not disable Gatekeeper or strip quarantine.
  EOS
end
