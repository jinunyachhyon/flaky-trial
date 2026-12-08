#!/usr/bin/env bash
# Fetch the pinned upstream research inputs without vendoring them.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p data/idoft
bench=https://raw.githubusercontent.com/UT-SE-Research/FlakyLens/ec87cc2a8734eb03c9b13e6a9eed6b4ad2f10086/FlakeBench
for name in FlakeBench_dataset filtered_tests_with_owner_sha; do
    curl -fsSL "$bench/$name.csv" -o "data/$name.csv"
done
curl -fsSL https://raw.githubusercontent.com/Amal-AK/FLAKYCAT/43a99748ada4552ea28ba0b657c41c58004bf0a4/data/Dataset_informations.xlsx -o data/FlakyCat.xlsx
idoft=https://raw.githubusercontent.com/TestingResearchIllinois/idoft/4903dc9233eead4e4191c66f9ed0b14eea091052
for name in pr-data gr-data; do
    curl -fsSL "$idoft/$name.csv" -o "data/idoft/$name.csv"
done
sha256sum -c <<'SUMS'
55a727177cfcfb97494feafa98a80fe22635a344e2a98881d2b9e6f3be867998  data/FlakeBench_dataset.csv
2b4be34373dd5a98ff5434a78963994894588ad409bec53ab023d787b2dac9f6  data/filtered_tests_with_owner_sha.csv
bd9eeb590275ef957222cc68a79fe90642603203b02ea08c9217ecedbf612a79  data/FlakyCat.xlsx
SUMS
