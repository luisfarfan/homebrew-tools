class Aegis < Formula
  desc "Secret and configuration custodian for AI coding agents"
  homepage "https://github.com/luisfarfan/aegis"
  url "https://github.com/luisfarfan/aegis/releases/download/v2.2.0/aegis-2.2.0-aarch64-apple-darwin.tar.gz"
  sha256 "b2c220c8ac6e5793130dcef6cb60eb0299d9c8cf20f91b25826f899ea4b1e0ba"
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
      the gateway service runs as a hidden custodian user and must execute a
      root-owned binary, so it cannot use the Homebrew copy (owned by you).
      Install a root-owned copy outside Homebrew and set isolation up from it:
        sudo install -o root -g wheel -m 0755 "#{opt_bin}/aegis" /usr/local/bin/aegis
        sudo /usr/local/bin/aegis isolation setup --apply
      Re-run both commands after every `brew upgrade aegis`, so the gateway runs
      the same version as the CLI. Without --apply the setup only prints its plan.
      See https://github.com/luisfarfan/aegis/blob/main/docs/isolation.md
    EOS
  end

  test do
    assert_match "aegis #{version}", shell_output("#{bin}/aegis --version")
    assert_match "usage: aegis-presence", shell_output("#{bin}/aegis-presence 2>&1", 2)
  end
end
