class Aegis < Formula
  desc "Secret and configuration custodian for AI coding agents"
  homepage "https://github.com/luisfarfan/aegis"
  url "https://github.com/luisfarfan/aegis/releases/download/v2.3.0/aegis-2.3.0-aarch64-apple-darwin.tar.gz"
  sha256 "5a8d3fa3414c99a602f33318e66fc48a33a5aae6b19b12d7f5e8069e2eaf6564"
  license "Apache-2.0"

  livecheck do
    url :stable
    strategy :github_latest
  end

  depends_on arch: :arm64
  depends_on :macos

  def install
    bin.install "aegis", "aegis-presence"
    bash_completion.install "completions/aegis.bash" => "aegis"
    zsh_completion.install "completions/aegis.zsh" => "_aegis"
    fish_completion.install "completions/aegis.fish"
    pkgshare.install "isolation"
    doc.install "SECURITY.md", "THIRD_PARTY_NOTICES.md"
  end

  def caveats
    <<~EOS
      Your vault, identities and settings live in ~/.local/share/aegis (or $AEGIS_HOME).
      Homebrew never touches them: not on upgrade, not on uninstall.

      Separate-user isolation (recommended when AI agents run as your user):
        sudo "#{opt_bin}/aegis" isolation setup --apply
      The gateway runs a root-owned copy in /usr/local/libexec/aegis, which setup
      downloads and verifies as root (it never copies this user-owned binary).
      After every `brew upgrade aegis`, refresh that copy and restart the gateway:
        sudo "#{opt_bin}/aegis" isolation refresh --apply
      `aegis doctor` reports when the gateway runs a different version than the CLI.
      Without --apply both commands only print their plan.
      See https://github.com/luisfarfan/aegis/blob/main/docs/isolation.md
    EOS
  end

  test do
    assert_match "aegis #{version}", shell_output("#{bin}/aegis --version")
    assert_match "usage: aegis-presence", shell_output("#{bin}/aegis-presence 2>&1", 2)
  end
end
