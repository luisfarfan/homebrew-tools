class Rein < Formula
  include Language::Python::Virtualenv

  desc "Stack-aware agentic development flow for Claude Code"
  homepage "https://github.com/luisfarfan/rein-agentic-kit"
  url "https://files.pythonhosted.org/packages/7f/cf/042104c4e64f793a011ce85bbb1286a73435bd8351ea32b1f5c644235ce3/rein_agentic_kit-3.1.0.tar.gz"
  sha256 "f62e261a2b3e99ea5756b2b24e7b4fb2c77c399830f32f1376345a88adfc41df"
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
