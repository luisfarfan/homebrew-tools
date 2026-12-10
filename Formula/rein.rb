class Rein < Formula
  include Language::Python::Virtualenv

  desc "Stack-aware agentic development flow for Claude Code"
  homepage "https://github.com/luisfarfan/rein-agentic-kit"
  url "https://files.pythonhosted.org/packages/cd/98/0a5b521616c695690750742a92eba0ddc95e40429049766a4cc57700783b/rein_agentic_kit-3.2.0.tar.gz"
  sha256 "6044eb0fb64d2c847421dd4bfef480641383e7fe4ef5c9f50a727c66381cd050"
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
