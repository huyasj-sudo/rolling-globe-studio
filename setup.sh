#!/usr/bin/env bash
# Downloads fonts (OFL) and Natural Earth map data, installs Python deps.
set -euo pipefail
cd "$(dirname "$0")"
pip install -q -r requirements.txt
mkdir -p assets
[ -f assets/BlackHanSans.ttf ] || curl -sSLf -o assets/BlackHanSans.ttf https://raw.githubusercontent.com/google/fonts/main/ofl/blackhansans/BlackHanSans-Regular.ttf
[ -f assets/NotoSansKR.ttf ] || curl -sSLf -o assets/NotoSansKR.ttf "https://raw.githubusercontent.com/google/fonts/main/ofl/notosanskr/NotoSansKR%5Bwght%5D.ttf"
[ -f assets/countries10.geojson ] || curl -sSLf -o assets/countries10.geojson https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_0_countries.geojson
echo "setup ok"
