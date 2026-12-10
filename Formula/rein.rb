class Rein < Formula
  include Language::Python::Virtualenv

  desc "Stack-aware agentic development flow for Claude Code"
  homepage "https://github.com/luisfarfan/rein-agentic-kit"
  url "https://files.pythonhosted.org/packages/8e/35/969459c666739d1ac78ee6d1f81c7cf7d6806061949f48c992440fcb1bb6/rein_agentic_kit-3.0.0.tar.gz"
  sha256 "a522ed6d88f3ab743de036f43a152696b7309903190b761b2a6571aaef661bf5"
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
