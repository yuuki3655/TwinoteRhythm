# Web player

`web/` is a page that runs the game in a browser, in
[binjgb](../web/vendor/binjgb/README.md), a Game Boy emulator compiled to
WebAssembly. The core game's is <https://yuuki3655.github.io/TwinoteRhythm/>.

```sh
make web       # build/web: the page, the emulator and the core ROM
make run-web   # the same, and serve it at http://127.0.0.1:8000 (WEB_PORT=...)
make test-web  # the same, and run the player's tests (needs Node 20 or later)
```

`build/web` is a complete static site: any web server can serve it over HTTPS
(or from localhost; browsers refuse to run it from a file). It only has the core
ROM; an expansion has a page of its own (below).

## How it works

| File | What it does |
|---|---|
| `index.html`, `style.css` | the page (its `{{...}}` are filled in), and the touch controls |
| `page.toml` | what the core's page says |
| `../tools/build_web.py` | puts a page together |
| `player.js` | keyboard, gamepad and touch, the picture, the save, the volume |
| `emulator-worklet.js` | the emulator, in the browser's audio thread |
| `vendor/binjgb/` | the emulator itself, unmodified |
| `tests/` | tests: the worklet with the real ROM, and the workflow below |

- **Sound delay:** the player hears the notes they play, so the time from a key
  to its sound matters more than in other games, and the timing offset in the
  options can't remove it. The emulator therefore runs in an AudioWorklet and
  makes each piece of sound when the browser asks for it, instead of filling
  a queue ahead. What remains is the game's frame (it reads the keys once per
  frame) and the delay of the browser and the device, which the page shows.
- **Speed:** the audio clock drives the game. The picture is drawn at the
  display's next refresh.
- **Sound blocks:** binjgb's blocks can be a sample longer or shorter than
  asked for, and it doesn't export their length. Its samples end at 240, so the
  worklet fills the buffer with 255 and reads up to the first 255 left.
- **Short taps:** a key stays in each state for at least a frame, so the game
  sees a tap that is shorter than that.
- **Save:** the cartridge's RAM is kept in `localStorage`, under a key with the
  ROM's name (`data-rom` in `index.html`): the pages of one GitHub account share
  one storage.
- **Download:** the page links to the ROM it plays, for other emulators and flash
  cartridges, if `page.toml` says so.
- **Colors** are the Game Boy Color's own, without a screen filter, like the
  README's screenshots.
- **Opposite directions** are never down together: the press of one waits for
  the release of the other.

## An expansion's page

An [expansion](expansions.md) gets a page of its own, with the same player, when
its folder has a `web/page.toml`. Without one there is no page: whoever owns the
songs decides whether they go on a page, and what it says about their terms.

```sh
make web-mine EXPANSIONS=../twinoterhythm_mine_songs       # build/web-mine
make run-web-mine EXPANSIONS=../twinoterhythm_mine_songs   # and serve it
```

| Key | What it is |
|---|---|
| `title`, `heading`, `description` | text: the browser tab, the page's heading, for search engines |
| `notice` | HTML: the terms of everything in the ROM, the engine's included (its license is there as `LICENSE.txt`) |
| `subtitle` | text after the heading (optional) |
| `banner` | HTML above the game (optional) |
| `download` | `true` to link to the ROM (default `false`) |
| `files` | `{ "published-name" = "path in the expansion" }`: its license files (optional) |

To publish it, the expansion's repository calls the engine's workflow:

```yaml
jobs:
  web-player:
    uses: yuuki3655/TwinoteRhythm/.github/workflows/web-player.yml@v1.0.0
    with:
      repository: you/your-songs    # the only one that may publish
      expansion: mine               # twinoterhythm_<this>_songs
      engine_ref: v1.0.0            # the engine to build with: the same tag
    permissions:
      contents: read
      pages: write
      id-token: write
```

## Publishing

`.github/workflows/web-player.yml` builds, tests and publishes a player on GitHub
Pages. `pages.yml` calls it for the engine when `main` changes; an expansion's
repository calls it too. A Pages site is public even when its repository isn't,
so it runs only in the repository its caller names, and only while that is
public. A fork that wants its own site has to change that name in `pages.yml`.
Pages must be set to deploy from GitHub Actions in the repository's settings
(Settings → Pages → Source).
