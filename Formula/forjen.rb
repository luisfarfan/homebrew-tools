class Forjen < Formula
  desc "Engineering discipline for AI-assisted software work"
  homepage "https://github.com/luisfarfan/forjen"
  url "https://github.com/luisfarfan/forjen/releases/download/v0.12.0/forjen-v0.12.0-aarch64-apple-darwin.tar.gz"
  sha256 "a01a4d785173b21bb663856cbfa1f606a843df921744b4d7fa5622336630392a"
  license "Apache-2.0"

  # desktop-v* tags in the same repository belong to the forjen-desktop cask
  livecheck do
    url :stable
    regex(/^v?(\d+(?:\.\d+)+)$/i)
    strategy :github_releases
  end

  depends_on arch: :arm64
  depends_on :macos

  def install
    bin.install "forjen"
    doc.install "THIRD_PARTY.md"
  end

  test do
    assert_match "forjen #{version}", shell_output("#{bin}/forjen --version")
  end
end
