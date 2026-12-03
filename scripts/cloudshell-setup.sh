#!/usr/bin/env bash
# Run inside AWS CloudShell: installs Terraform into ~/bin (persists across CloudShell sessions).
set -euo pipefail
TF_VERSION="${TF_VERSION:-1.9.8}"
case "$(uname -m)" in
  x86_64)  ARCH=amd64 ;;
  aarch64) ARCH=arm64 ;;
  *) echo "unsupported arch $(uname -m)"; exit 1 ;;
esac
mkdir -p ~/bin
cd /tmp
curl -sSfLo tf.zip "https://releases.hashicorp.com/terraform/${TF_VERSION}/terraform_${TF_VERSION}_linux_${ARCH}.zip"
unzip -oq tf.zip -d ~/bin && rm tf.zip
grep -q 'HOME/bin' ~/.bashrc || echo 'export PATH="$HOME/bin:$PATH"' >> ~/.bashrc
export PATH="$HOME/bin:$PATH"
terraform version
echo "Region: ${AWS_REGION:-unknown}"
