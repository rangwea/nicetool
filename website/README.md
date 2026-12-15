# NiceTool Open website

Run from the repository root.

```sh
python3 -m http.server 8088 --bind 127.0.0.1 --directory website
```

[English](http://127.0.0.1:8088/?lang=en) · [简体中文](http://127.0.0.1:8088/?lang=zh-CN)

Serve this directory as static files at any URL prefix. The site needs no backend, npm install or build step. It uses the URL language first, then the saved selection, then the browser language. The link to port 8000 opens the visitor’s own local NiceTool installation.

Edit bilingual copy in `index.html` and `site.js`. Keep the setup commands in sync with the root README. After updating the README screenshots, refresh both galleries from the repository root.

```sh
for lang in en zh-CN; do
  for image in market workspace workbench orders chat model; do
    cp "docs/assets/$lang/$image.png" "website/assets/$lang/"
  done
done
```
