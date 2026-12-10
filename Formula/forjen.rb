class Forjen < Formula
  desc "Engineering discipline for AI-assisted software work"
  homepage "https://github.com/luisfarfan/forjen"
  url "https://github.com/luisfarfan/forjen/releases/download/v0.8.0/forjen-v0.8.0-aarch64-apple-darwin.tar.gz"
  sha256 "1a285571e2ca151af5b4af546e1eb8ac54fc61b74be19caf7a2f78c2a035c16b"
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
