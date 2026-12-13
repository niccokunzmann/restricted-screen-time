#!/bin/sh
# Create a GPG key for signing the Flatpak repository and print what to put
# into the GitHub repository secret FLATPAK_GPG_PRIVATE_KEY.
set -eu
HOME_DIR=$(mktemp -d)
export GNUPGHOME="$HOME_DIR"
gpg --batch --passphrase '' --quick-gen-key "Child Time Keeper Flatpak repo" ed25519 sign never
gpg --armor --export-secret-keys > flatpak-repo-private.asc
gpg --armor --export > flatpak-repo-public.asc
rm -rf "$HOME_DIR"
cat <<EOF

Created flatpak-repo-private.asc and flatpak-repo-public.asc.

1. GitHub -> repository -> Settings -> Secrets and variables -> Actions
   -> New repository secret
      Name:  FLATPAK_GPG_PRIVATE_KEY
      Value: the full content of flatpak-repo-private.asc
2. Keep flatpak-repo-private.asc somewhere safe and delete it here.
   Never commit it.
EOF
