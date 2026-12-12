class Rein < Formula
  include Language::Python::Virtualenv

  desc "Stack-aware agentic development flow for Claude Code"
  homepage "https://github.com/luisfarfan/rein-agentic-kit"
  url "https://files.pythonhosted.org/packages/42/28/8452bc67948c55ec711bd6e169467ba88e923971b4ee834ed32acc04ed67/rein_agentic_kit-3.3.1.tar.gz"
  sha256 "17bff256c09f0770b44ee7fd500af204ce11b14b369f9cdf7678091d53a766c6"
  license "MIT"

  livecheck do
    url :stable
  end

  depends_on arch: :arm64
  depends_on :macos
  depends_on "python@3.14"

  def install
    virtualenv_install_with_resources
  end

  test do
    assert_match "rein #{version}", shell_output("#{bin}/rein --version")
  end
end
