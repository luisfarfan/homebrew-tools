class Forjen < Formula
  desc "Engineering discipline for AI-assisted software work"
  homepage "https://github.com/luisfarfan/forjen"
  url "https://github.com/luisfarfan/forjen/releases/download/v0.16.0/forjen-v0.16.0-aarch64-apple-darwin.tar.gz"
  sha256 "40c4a88835c5c7ac9a52fb9dc3807109def24ee2b50149d07d60e7cd883d5993"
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
