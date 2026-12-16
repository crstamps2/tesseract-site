# tesseract.sawnee.works

Marketing site + privacy policy for the **Tesseract Launcher** Android app.

Plain static HTML/CSS — no build step, no frameworks, and no third-party
requests (no external fonts, analytics, or CDNs).

```
index.html          landing page
privacy/index.html  privacy policy  ->  https://tesseract.sawnee.works/privacy/
terms/index.html    terms of service -> https://tesseract.sawnee.works/terms/
sitemap.xml         page list for search engines (update when adding a page)
robots.txt          points crawlers at the sitemap
styles.css          shared styles
assets/             icon, logo, social card (og-image.jpg)
assets/shots/       app screenshots, built by marketing/build.py
marketing/screens/  raw phone screenshots (the source for assets/shots/)
CNAME               custom domain for GitHub Pages
```

## Deploy (GitHub Pages)

1. Create a repo (e.g. `tesseract-site`) and push this folder to `main`.
2. Repo **Settings → Pages**: set *Source* = "Deploy from a branch", branch
   `main`, folder `/ (root)`.
3. **Settings → Pages → Custom domain**: enter `tesseract.sawnee.works`
   (the `CNAME` file already pins this), then tick **Enforce HTTPS** once the
   certificate provisions.
4. At your DNS provider for `sawnee.works` (Porkbun), add:

   ```
   CNAME   tesseract   crstamps2.github.io.
   ```

   (Use your GitHub username’s `*.github.io` host.) Allow a few minutes for DNS +
   the Let’s Encrypt certificate. GitHub Pages issues the certificate; keep
   **Enforce HTTPS** on.

## After it’s live

Put the privacy URL into the Play Console listing:

```
https://tesseract.sawnee.works/privacy/
```

## To update

Edit the HTML and push — GitHub Pages redeploys on every push to `main`.
### App images

1. Drop full-size phone screenshots in `marketing/screens/`, named for the
   shot (`home.png`, `folder.png`, `drawer.png`, ...).
2. Run `python3 marketing/build.py` (needs Pillow). It writes 480px and 960px
   WebPs to `assets/shots/` and rebuilds the 1200x630 social card
   `assets/og-image.jpg` from the home and drawer shots.
3. The phone frame is CSS (`.phone` in `styles.css`), so the images stay plain
   screenshots. A new feature row in `index.html` is one `.tour-row` block.
