#!/bin/sh
# SBA 7(a) FOIA loan data, US Government Works (public domain). About 700 MB.
# The file names carry the as-of date: newer releases live at
# https://data.sba.gov/dataset/7a-504-foia
set -eu
mkdir -p data/raw
base=https://data.sba.gov/sites/default/files/uploaded_resources
for f in FY1991_FY1999 FY2000_FY2009 FY2010_FY2019; do
  name="FOIA_7a_${f}_asof_260930.csv"
  [ -f "data/raw/$name" ] || { curl -sSL --fail -o "data/raw/$name.part" "$base/$name" && mv "data/raw/$name.part" "data/raw/$name"; }
done
(cd data/raw && shasum -a 256 -c ../../scripts/checksums.txt)
