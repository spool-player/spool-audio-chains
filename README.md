# Spool audio chains

Audio filter chains for [Spool](https://github.com/spool-player/spool): night modes, speaker EQ,
headphone and dialogue presets. Spool reads the catalog from this repository's GitHub Pages site,
<https://spool-player.github.io/spool-audio-chains/index.json>, and lets you browse, try and add
chains under **Playback → Audio filters → Library**.

Every chain is one file in [`chains/`](chains) and reaches the catalog through a reviewed pull request.

## Licences

- Chains in `chains/` are dedicated to the public domain under
  [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) ([text](chains/LICENSE)). By submitting a
  chain you agree to release it under CC0, so anyone can copy it into their own setup.
- The tooling (`tools/`, `submit/`, `tests/`, workflows) is under the [MPL 2.0](LICENSE).

## Sharing a chain

In Spool, open a chain in your library and choose **Share to catalog**. Spool checks it, shows you
the exact file, and opens [the submission page](https://spool-player.github.io/spool-audio-chains/submit/)
in your browser, or shows a QR code on a TV. The page opens GitHub's "new file" form, which makes your
own copy of this repository and offers the pull request. See [CONTRIBUTING.md](CONTRIBUTING.md).

## What a chain file holds

```json
{
    "chain": "highpass=f=50:p=2:t=q:w=0.7071,equalizer=f=98:t=q:w=6:g=-9",
    "description": "Rumble cut and a room-mode dip.",
    "format": 1,
    "licence": "CC0-1.0",
    "name": "Living-room speaker EQ",
    "slug": "living-room-speaker-eq",
    "use": "speaker-eq"
}
```

Optional fields are `author` (a public display name), `version`, `tags` and `finalizer` (steps that
run after every chain's main steps, such as a speaker limiter). `use` is one of `night`,
`speaker-eq`, `headphones`, `dialogue`, `loudness` or `other`. The file name is `<slug>.json`.
There are no ids, device names or account details, and the checker rejects any other field.

## How the catalog is checked

`spool-chain-check` is built from Spool's own validator (`src/app/AudioChainFile.cpp` and
`src/player/AudioFilters.cpp`), at the commit or release pinned in [`tools/spool.json`](tools/spool.json),
so the catalog accepts exactly what Spool accepts. Checks run on every pull request:

- the checker: allowed filters and options, numeric ranges, step and size limits, required fields,
  the CC0 licence, the slug and canonical formatting;
- unique names, ignoring case, accents and punctuation;
- a render of stereo and 5.1 pink noise through the graph Spool would build, with FFmpeg, which must
  run and stay below 0 dBTP;
- a contribution only adds new `chains/<slug>.json` files; maintainers update, rename or remove chains and label such pull requests `tooling`.

A weekly job re-checks every chain against Spool's newest checker.

```
python3 tools/catalog.py checker     # build the pinned checker (`nix develop` provides cmake, ninja, Spool’s Qt and FFmpeg)
python3 tools/catalog.py check       # check every chain (needs ffmpeg)
python3 tools/catalog.py site _site  # build what Pages serves
python3 tests/test_catalog.py && node --test tests/submit.test.mjs
```

Spool re-validates every chain it downloads with the same code and hides chains that need a filter its
platform lacks (`requires` in the index).
