# Moe Pocket

Mix 407 layers across 13 categories to create a 1000×1100 portrait. No wallet or minting.

![Moe Pocket showing the hair selector](preview.png)

## Start here

**Live Demo** —
[Launch Moe Pocket Web](https://trincept.github.io/MoePocket/)

**Windows, macOS and Linux** — Open `MoePocket.html` from GitHub Releases in a modern browser. The file works offline. Click or scroll to browse and use **+ / −** to zoom.

**Cardputer Zero** — Extract `MoePocket.zip` from Releases into `~/MoePocket` on the Zero. Run these commands as the device user to ensure the correct environment and add it to the home launcher.

```sh
cd ~/MoePocket
sudo apt install curl ca-certificates python3 librsvg2-2 libcairo2 fonts-dejavu-core
sh install-menu.sh
```

Keep the folder in place and open **Moe Pocket** from the Home launcher. Reboot if the icon hasn't appeared. All artwork is included.

## Controls

| Action | Keys |
|---|---|
| Change category | ◀ ▶ or Z / C |
| Change trait | ▲ ▼ or F / X |
| Randomize | R |
| Save | E or Enter |
| Load | L |
| Help | H, also Fn+H on the Zero |

**On the Cardputer Zero**, saves go to `~/Pictures/Moe/` as `moe1.png` and `moe1.json`. Keep both files. Press **L**, browse with **F / X**, then **Enter** to load or **B** to cancel. **Q** quits.

**In a browser**, save an editable PNG with **E**. Press **J** for a separate JSON recipe. Drop a desktop PNG or a JSON from either edition onto the maker to reopen it.

<details>
<summary>Updates, repairs and custom layers on the Zero</summary>

- **U** checks for new traits. **Enter** installs additions. **V** checks local files before offering repairs. Only downloads and update checks need a connection.
- To upgrade, quit and extract the new ZIP over the existing folder. Keep `layers/` and `moe-live.csv`. Rerun the installer to refresh the icon.
- For a custom pack, copy `traits.example.csv` to `traits.csv`. List aligned PNGs in back-to-front order. A blank file field gives a transparent choice. Remove the custom CSV to restore the artist catalog and updates.
- [Launcher setup](https://github.com/CardputerZero/launcher) requires framebuffer and keyboard access. Override device paths with `MOE_FB` and `MOE_KEYS` if necessary. Download errors are logged in `~/moe-download.log`.

</details>

<details>
<summary>Web hosting and development</summary>

Serve `index.html` and `layers/` together over HTTP or GitHub Pages. The web edition fetches individual layers on demand. For offline use, open the standalone release HTML instead.

From the source repository on Linux with the dependencies above, run `python3 build_desktop.py` to regenerate both HTML editions. Run `python3 -m unittest`, `node test_desktop.cjs` and `node test_desktop.cjs --hosted` to check them.

</details>

## Credits and license

Independent project featuring [moemoe LLC](https://moemoe.llc/) artwork by [@bluudmg](https://x.com/bluudmg). Keep the complete [Viral Public License](LICENSE) with redistributions and derivative works. Do not add restrictions.
