#!/bin/sh
set -eu
cd "$(dirname "$0")"
version=$(sed -e 's/^V//' -e 's/ .*//' version.txt)
name=enigma2-plugin-extensions-myupdater
base="usr/lib/enigma2/python/Plugins/Extensions/MyUpdater"
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
mkdir -p "$d/data/$base" "$d/control" packages
cp "$base/plugin_enhanced.py" "$d/data/$base/plugin.py"
cp "$base/aio_bouquets.py" "$base/__init__.py" "$base"/*.png "$base/install_archive_script.sh" diagnostic.sh "$d/data/$base/"
chmod 755 "$d/data/$base/"*.sh
chmod 644 "$d/data/$base/"*.py "$d/data/$base/"*.png
cat > "$d/control/control" <<EOF
Package: $name
Version: $version
Maintainer: Paweł Pawełek
Depends: enigma2, wget, tar, unzip, bash
Architecture: all
Section: base
Priority: optional
Description: MyUpdater Enhanced for Enigma2
EOF
printf '2.0\n' > "$d/debian-binary"
for f in control data; do
  tar --sort=name --format=gnu --owner=0 --group=0 --mtime=@0 -C "$d/$f" -czf "$d/$f.tar.gz" .
done
(cd "$d" && ar rcD package.ipk debian-binary control.tar.gz data.tar.gz)
cd packages
for ext in ipk deb; do cp "$d/package.ipk" "${name}_${version}_all.$ext"; done
sha256sum "${name}_${version}_all."* > SHA256SUMS
