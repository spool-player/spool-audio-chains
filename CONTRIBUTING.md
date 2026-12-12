# Contributing a chain

## From Spool (recommended)

1. In **Playback → Audio filters → Library**, open your chain and choose **Share to catalog**.
2. Spool checks the chain on your device and tells you what to fix. It also warns when a chain with the
   same name or slug is already in the catalog.
3. Review the file Spool shows you. It contains only the chain, its name and description, the tags and
   use you chose, and an author name if you entered one. Spool adds no device or account identifiers.
4. Agree to release the chain under **CC0 1.0**. Catalog chains are public domain so anyone can use them.
5. Spool opens the submission page in your browser, or shows a QR code on a TV. Scan it with your phone.
   The chain travels in the link's `#` fragment, which your browser never sends to any server.
6. On the page, choose **Open the pull request on GitHub**. Sign in, then confirm GitHub's
   "Propose new file" and "Create pull request" steps. GitHub makes your own copy (fork) of this repository.

Your GitHub account name is public on the pull request.

## By hand

Add `chains/<slug>.json` in the format the [README](README.md#what-a-chain-file-holds) describes, then run
`python3 tools/catalog.py check`. To get the canonical spelling, run
`build/checker/spool-chain-check --canonical chains/<slug>.json`.

## Review

A maintainer listens to every chain before merging. Checks must pass, and a contribution adds one new
`chains/<slug>.json` and changes nothing else. A merged chain appears in Spool's catalog after the Pages
site rebuilds, usually within minutes.

Updating, renaming or removing a published chain goes through a maintainer for now: open an issue
describing the change (or a pull request a maintainer can take over), and they will make it.

By opening a pull request you confirm that you made the chain or may release it, and you dedicate it
to the public domain under [CC0 1.0](chains/LICENSE).
