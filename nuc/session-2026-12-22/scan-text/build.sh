#!/bin/bash
# build.sh: src-ocrworker.js + textlayout.js -> dist/ (one worker file, the reading engine and the two models). Versions pinned in bake/package.json.
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p dist/ocr
echo 'const cv = self.cv; export default cv;' > bake/cv-shim.js
NODE_PATH=bake/node_modules bake/node_modules/.bin/esbuild src-ocrworker.js --bundle --format=iife --minify --outfile=dist/ocrworker.js "--alias:@techstark/opencv-js=./bake/cv-shim.js" "--alias:onnxruntime-web=./bake/node_modules/onnxruntime-web/dist/ort.wasm.min.mjs" "--define:import.meta.url=\"\"" --external:fs --external:path --external:crypto --banner:js='importScripts("/opencv.js?v=4100");' --log-level=warning
bake/node_modules/.bin/esbuild textlayout.js --bundle --format=iife --global-name=TextLayout --minify --outfile=dist/textlayout.js --log-level=warning
cp bake/www/m/PP-OCRv6_tiny_{det,rec}.tar dist/ocr/
cp bake/node_modules/onnxruntime-web/dist/ort-wasm-simd-threaded.{wasm,mjs} dist/ocr/
ls -la dist dist/ocr
