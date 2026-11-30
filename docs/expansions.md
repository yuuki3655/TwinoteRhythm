# Expansions

An expansion is a folder of songs kept outside this repository, with the same
layout as `songs/`. It is how you add your own songs without changing the
engine, and it keeps them out of this repository: their music has its own
owners and rules.

```
twinoterhythm_<name>_songs/
    <stem>.py                  a score (see tools/songc/README.md)
    <stem>.asm                 or a hand-written song
    scenes/<stem>.asm          optional: the song's scene (see custom-scenes.md)
    scenes/<stem>/*.png        optional: its art (indexed PNGs)
    web/page.toml              optional: a web player's page (see web-player.md)
```

The Makefile builds the expansions listed in `EXPANSIONS` (none by default).
Each builds **its own ROM**: every song of `songs/` plus the expansion's songs,
never another expansion's. The folder's name, without `twinoterhythm_` and
`_songs`, names the ROM and the make targets. For a folder
`../twinoterhythm_mine_songs`:

```sh
make EXPANSIONS=../twinoterhythm_mine_songs            # the core ROM and build/twinote_rhythm_mine.gbc
make mine EXPANSIONS=../twinoterhythm_mine_songs       # only the expansion's ROM
make run-mine EXPANSIONS=../twinoterhythm_mine_songs   # open it in SameBoy
make test EXPANSIONS=../twinoterhythm_mine_songs       # the song tests also play its songs
```

List several folders in quotes: `EXPANSIONS="../a_songs ../b_songs"`.

An expansion can't be named `all`, `run`, `smoke`, `test`, `clean`, `web`,
`obj`, `songs` or `scenes`. An expansion's songs can't have the name
(`Song(name=...)`) of a song in `songs/`, or the ROM won't link.
`build/twinote_rhythm.gbc` never contains expansion songs.

## License

An expansion is a separate work, and this repository's license does not cover
it: each one states its own terms. A ROM built with an expansion also contains
that expansion's songs, so sharing it is subject to those terms too.
