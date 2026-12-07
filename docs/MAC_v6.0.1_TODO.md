# macOS v6.0.1: still to do

v6.0.1 (GitHub #4, #5: Industry field and related job titles in search) was released for **Windows only** on 2026-12-08.
The macOS DMGs were deliberately left out, so Mac users still download **v6.0.0**.

## Current state
- Tag `v6.0.1` and the GitHub release exist. The release has only the Windows Setup.exe and the zip.
- The tag push started `.github/workflows/release-macos.yml` (run 47907401475), and it was **cancelled**. No DMGs were built or attached.
- The website's Mac buttons and filenames (`landing/download-config.js`, `landing/app.js`, `landing/index.html`) and `README.md` point to the **v6.0.0** DMGs:
  `releases/download/v6.0.0/YuvaSangrakshanYojana-macOS-{arm64,x64}-v6.0.dmg`
- `desktop/build-macos.sh` now names DMGs with the **full** version (`-v6.0.1.dmg`, not `-v6.0.dmg`), the same as the Windows files.

## To finish the Mac release
1. Build the DMGs: re-run the workflow for the tag, e.g. `gh workflow run release-macos.yml --ref v6.0.1`.
   - A manual dispatch only uploads workflow artifacts. Only a tag push runs the attach-to-release job. Either download the artifacts and run
     `gh release upload v6.0.1 YuvaSangrakshanYojana-macOS-arm64-v6.0.1.dmg* YuvaSangrakshanYojana-macOS-x64-v6.0.1.dmg*`,
     or delete and re-push the tag (`git push origin :refs/tags/v6.0.1 && git push origin v6.0.1`). That also re-runs the attach job, which updates the existing release.
2. Check that both DMGs (and their `.sha256` files) are attached to the v6.0.1 release, and note their sizes.
3. Point the website at v6.0.1:
   - `landing/download-config.js`: `macArmFilename`/`macArmUrl`/`macArmSizeLabel` and `macX64Filename`/`macX64Url`/`macX64SizeLabel`, using `releases/download/v6.0.1/...-v6.0.1.dmg`
   - same fallbacks in `landing/app.js` and the hard-coded `href`s and filenames in `landing/index.html` (search for `macOS-`)
   - `README.md` lines for the macOS DMGs
4. Copy `landing/` into `D:\Yuva Sangrakshan Yojana\ysy-landing` (keep its `downloads/`, `.vercel`), then run `npx vercel@latest deploy --prod --yes` there.
5. Edit the v6.0.1 release notes (`gh release edit v6.0.1 --notes-file ...`) to add the macOS rows back.
6. Delete this file.
