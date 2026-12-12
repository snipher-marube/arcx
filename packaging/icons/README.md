# Icons and logos

Every icon and logo is made from the two originals in `docs/assets/brand/`: `launcher.jpg` (the square app icon) and `logo.jpg` (the wordmark with "Assisted Reading and Counting"). To remake them after the originals change, from the repo root, with ImageMagick:

```bash
B=docs/assets/brand T=$(mktemp -d)
# The icon: crop to the rounded square, make the white corners transparent.
convert $B/launcher.jpg -crop 824x824+100+100 +repage -alpha set -fill none -fuzz 12% \
  -draw "color 0,0 floodfill" -draw "color 823,0 floodfill" -draw "color 0,823 floodfill" \
  -draw "color 823,823 floodfill" $T/icon.png
for s in 512 192; do convert $T/icon.png -resize ${s}x${s} -strip -colors 256 PNG8:frontend/public/icon-$s.png; done
convert -size 512x512 xc:'#47206f' \( $T/icon.png -resize 430x430 \) -gravity center -composite \
  -strip -colors 256 PNG8:frontend/public/icon-maskable-512.png   # Android crops this to a circle
convert $T/icon.png -resize 64x64 -strip PNG32:frontend/public/favicon.png
convert $T/icon.png -resize 128x128 -strip PNG32:docs/assets/icon.png
convert $T/icon.png -resize 256x256 -strip -colors 256 PNG8:packaging/icons/arcx.png   # Linux
convert $T/icon.png -strip -define icon:auto-resize=256,48,32,16 packaging/icons/arcx.ico   # Windows
# The wordmark: trimmed, for the README and the docs.
convert $B/logo.jpg -fuzz 10% -trim +repage -bordercolor white -border 40 -resize 1200x \
  -strip -colors 128 PNG8:docs/assets/logo.png
# The app's header: only "ARCx", with the white around it transparent (the white inside the letters stays).
convert $B/logo.jpg -crop 540x260+30+250 +repage -fuzz 10% -trim +repage -bordercolor white -border 6 \
  -alpha set -fill none -fuzz 12% -draw "color 0,0 floodfill" -resize x120 -strip \
  PNG32:frontend/src/assets/logo-mark.png
```

When the icons change, also change `CACHE` in `frontend/public/sw.js`: devices keep cached icons otherwise.
