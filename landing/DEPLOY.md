# Deploying the Yuva Sangrakshan Yojana Landing Page

This folder (`ysy-landing/`) is a **zero-build static site** (`index.html`, `styles.css`, `app.js`, `download-config.js`, and `assets/`). You can deploy it anywhere in under a minute.

> **Important:** Static hosts (GitHub Pages, Cloudflare Pages, Vercel, Netlify) are ideal for the landing page, while the ~55 MB Windows installer (`.exe`) and portable `.zip` should be hosted on **GitHub Releases**, **Cloudflare R2**, or **Amazon S3**.

---

## Step 1 — Host the Installer & Update `download-config.js`

1. Create a GitHub Release (e.g., tag `v1.0.0`) and attach:
   - `YuvaSangrakshanYojana-Setup-v1.0.exe`
   - `YuvaSangrakshanYojana-Windows-v1.0.zip`
2. Compute the installer SHA-256 on Windows PowerShell:
   ```powershell
   Get-FileHash .\YuvaSangrakshanYojana-Setup-v1.0.exe -Algorithm SHA256
   ```
3. Open `download-config.js` and update `installerUrl`, `portableZipUrl`, and `sha256`:
   ```js
   installerUrl: "https://github.com/YOUR_USER/YOUR_REPO/releases/download/v1.0.0/YuvaSangrakshanYojana-Setup-v1.0.exe",
   portableZipUrl: "https://github.com/YOUR_USER/YOUR_REPO/releases/download/v1.0.0/YuvaSangrakshanYojana-Windows-v1.0.zip",
   sha256: "PASTE_64_CHAR_SHA256_HERE",
   ```

---

## Step 2 — Deploy the Static Page (Pick Any Host)

### Option A: GitHub Pages (Recommended with GitHub Releases)
1. Push the contents of `ysy-landing/` to a GitHub repository (or a `gh-pages` branch).
2. Go to **Settings → Pages → Build and deployment**.
3. Select **Deploy from a branch**, pick your branch and `/ (root)` (or `/docs` if placed there), and click **Save**.
4. Live in ~30 seconds at `https://YOUR_USER.github.io/YOUR_REPO/`.

### Option B: Cloudflare Pages
1. In the Cloudflare dashboard, open **Workers & Pages → Create → Pages**.
2. Connect your Git repo (Build command: *empty*, Output directory: `.`) **or** use **Direct Upload** and drag-and-drop the `ysy-landing/` folder.
3. Optional: host the `.exe` and `.zip` in **Cloudflare R2** with a custom domain for zero-egress downloads.

### Option C: Vercel
```bash
npx vercel --prod
```
Run inside `ysy-landing/` (accept defaults; no build step or framework preset needed), or import the repo in the Vercel dashboard with **Framework Preset: Other** and **Output Directory: `.`**.

### Option D: Netlify
- **Drag & Drop:** Open [app.netlify.com/drop](https://app.netlify.com/drop) and drop the `ysy-landing/` folder.
- **CLI:** Run `npx netlify-cli deploy --prod --dir=.` inside `ysy-landing/`.
