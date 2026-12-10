cask "forjen-desktop" do
  version "0.0.0"
  sha256 "0000000000000000000000000000000000000000000000000000000000000000"

  url "https://github.com/luisfarfan/forjen/releases/download/desktop-v#{version}/FORJEN-Desktop-#{version}-aarch64-apple-darwin.app.zip"
  name "FORJEN Desktop"
  desc "Desktop console for the FORJEN engineering harness"
  homepage "https://github.com/luisfarfan/forjen"

  livecheck do
    url :url
    regex(/^desktop-v(\d+(?:\.\d+)+)$/i)
    strategy :github_releases
  end

  depends_on arch: :arm64
  depends_on macos: ">= :ventura"

  app "FORJEN.app"

  uninstall quit: "dev.forjen.desktop"

  # Only the app's own preferences and macOS window state. Repository harness
  # files, run history and packs are never removed.
  zap trash: [
    "~/Library/Application Support/dev.forjen.desktop",
    "~/Library/Saved Application State/dev.forjen.desktop.savedState",
  ]

  caveats <<~EOS
    FORJEN Desktop is ad-hoc signed: it has no Apple Developer ID signature
    and is not notarized. Homebrew keeps the quarantine attribute, so macOS
    Gatekeeper blocks the first launch. To approve it once:
      1. Open "FORJEN" (macOS reports it cannot verify the developer).
      2. Open System Settings > Privacy & Security, scroll to Security and
         click "Open Anyway" next to "FORJEN", then confirm.
    Ad-hoc signatures change with every build, so macOS asks again after
    each upgrade. Do not disable Gatekeeper or strip quarantine.
  EOS
end
