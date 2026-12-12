#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Check, index and publish the Spool audio chain catalog.

    python3 tools/catalog.py checker            build or fetch the pinned spool-chain-check
    python3 tools/catalog.py check [--base REF] validate chains (all, or those changed since REF)
    python3 tools/catalog.py site _site         build what GitHub Pages serves
    python3 tools/catalog.py bump               move the checker pin to Spool's newest one

Every rule about what a chain may contain lives in Spool itself
(src/app/AudioChainFile.cpp and src/player/AudioFilters.cpp). This script only
adds catalog policy: unique names, a runtime smoke render and the index.
"""
import argparse
import hashlib
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import unicodedata
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHAINS = ROOT / "chains"
PIN = ROOT / "tools" / "spool.json"
BUILD = ROOT / "build" / "checker"
CHECKER = BUILD / "spool-chain-check"
SPOOL = "spool-player/spool"
ASSET = "spool-chain-check-linux-x86_64"
SOURCES = ("src/app/AudioChainFile.cpp", "src/app/AudioChainFile.h", "src/player/AudioFilters.cpp",
           "src/player/AudioFilters.h", "tools/chain-check/CMakeLists.txt", "tools/chain-check/main.cpp")
TRUE_PEAK_LIMIT = 0.0  # dBTP; Spool's own headroom limiter sits well below this.


def fail(message):
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(1)


def fetch(url, limit=64 << 20):
    request = urllib.request.Request(url, headers={"User-Agent": "spool-audio-chains"})
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=60) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        fail(f"{url} is larger than expected")
    return data


def pin():
    return json.loads(PIN.read_text())


def build_checker():
    """Build spool-chain-check from the pinned Spool commit, or fetch the pinned release asset."""
    spec = pin()
    stamp = BUILD / "pin.json"
    if CHECKER.exists() and stamp.exists() and json.loads(stamp.read_text()) == spec:
        return
    shutil.rmtree(BUILD, ignore_errors=True)
    BUILD.mkdir(parents=True)
    if "url" in spec:
        data = fetch(spec["url"])
        if hashlib.sha256(data).hexdigest() != spec["sha256"]:
            fail("the downloaded spool-chain-check does not match tools/spool.json")
        CHECKER.write_bytes(data)
        CHECKER.chmod(0o755)
    else:
        commit = spec["commit"]
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            fail("tools/spool.json needs a full commit hash")
        archive = fetch(f"https://codeload.github.com/{SPOOL}/tar.gz/{commit}")
        source = BUILD / "spool"
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
            for member in tar.getmembers():
                relative = member.name.partition("/")[2]
                if member.isfile() and relative in SOURCES:
                    target = source / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(tar.extractfile(member).read())  # type: ignore[union-attr]
        missing = [path for path in SOURCES if not (source / path).exists()]
        if missing:
            fail(f"Spool {commit[:12]} has no {', '.join(missing)}")
        for command in (["cmake", "-S", source / "tools/chain-check", "-B", BUILD / "cmake", "-G", "Ninja",
                         "-DCMAKE_BUILD_TYPE=Release"], ["cmake", "--build", BUILD / "cmake"]):
            result = subprocess.run(command, capture_output=True, text=True)
            if result.returncode != 0:
                print(result.stdout[-6000:], result.stderr[-4000:], sep="\n", file=sys.stderr)
                fail("could not build spool-chain-check")
        shutil.copy2(BUILD / "cmake" / "spool-chain-check", CHECKER)
    stamp.write_text(json.dumps(spec))


def fold(name):
    """Names that read the same to a person collide: case, accents, spacing and punctuation."""
    decomposed = unicodedata.normalize("NFKD", name)
    plain = "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()
    return " ".join(re.sub(r"[\W_]+", " ", plain).split())


def run_checker(paths):
    if not paths:
        return []
    result = subprocess.run([CHECKER, *map(str, paths)], capture_output=True, text=True, timeout=120)
    reports = [json.loads(line) for line in result.stdout.splitlines()]
    if len(reports) != len(paths):
        fail(f"spool-chain-check did not report on every file: {result.stderr.strip()}")
    return reports


def duplicate_names(reports):
    seen = {}
    problems = []
    for report in sorted(reports, key=lambda r: r["slug"]):
        key = fold(report["name"])
        if key in seen:
            problems.append(f"{report['file']}: the name \"{report['name']}\" is already used by {seen[key]}")
        else:
            seen[key] = report["slug"]
    return problems


def true_peak(graph, layout):
    """Render 5 s of pink noise through a graph and return the output's true peak (dBTP)."""
    channels = {"stereo": "FL=c0|FR=c0", "5.1": "FL=c0|FR=c0|FC=c0|LFE=c0|BL=c0|BR=c0"}[layout]
    source = f"anoisesrc=color=pink:sample_rate=48000:amplitude=0.7:duration=5:seed=1,pan={layout}|{channels}"
    command = ["ffmpeg", "-hide_banner", "-nostats", "-f", "lavfi", "-i", source,
               "-af", f"{graph},ebur128=peak=true:framelog=quiet", "-f", "null", "-"]
    result = subprocess.run(command, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        tail = result.stderr.strip().splitlines()[-3:]
        raise ValueError("FFmpeg could not run the graph: " + " / ".join(tail))
    summary = result.stderr.rpartition("True peak:")[2]
    match = re.search(r"Peak:\s+(-?inf|-?[0-9.]+|nan)", summary, re.IGNORECASE)
    if not match or match.group(1).lower() == "nan":
        raise ValueError("FFmpeg reported no usable true peak")
    return float(match.group(1))


def smoke(report):
    problems = []
    cases = (("stereo", "stereo"), ("5.1", "stereo"), ("5.1", "5.1"))
    for source, output in cases:
        try:
            peak = true_peak(report["graphs"][output], source)
        except ValueError as error:
            problems.append(f"{report['file']}: {source} → {output}: {error}")
            continue
        if peak > TRUE_PEAK_LIMIT:
            problems.append(f"{report['file']}: {source} → {output} peaks at {peak:+.2f} dBTP")
    return problems


def chain_files():
    return sorted(path for path in CHAINS.glob("*") if path.name != "LICENSE")


def changes(base):
    """(status, path) for every file the branch changes since it left base; renames list the old path too."""
    output = subprocess.run(["git", "diff", "--name-status", "-M", f"{base}...HEAD"],
                            cwd=ROOT, check=True, capture_output=True, text=True).stdout
    entries = []
    for line in output.splitlines():
        status, *paths = line.split("\t")
        if status.startswith("R"):
            entries += [("D", paths[0]), ("A", paths[1])]
        else:
            entries.append((status[0], paths[-1]))
    return entries


def scope_problems(entries):
    """A contributor's pull request adds new chain files and nothing else."""
    problems = []
    for status, path in entries:
        relative = pathlib.PurePosixPath(path)
        if status != "A":
            problems.append(f"{path}: contributions only add new chains; a maintainer updates, renames or removes them")
        elif relative.parent != pathlib.PurePosixPath("chains") or relative.suffix != ".json":
            problems.append(f"{path}: contributions change only chains/<slug>.json")
    return problems


def check(base=None, contributor=False):
    build_checker()
    problems = []
    files = chain_files()
    unexpected = [path for path in files if path.suffix != ".json"]
    problems += [f"{path.relative_to(ROOT)}: chains/ holds only <slug>.json files" for path in unexpected]
    reports = run_checker([path for path in files if path.suffix == ".json"])
    problems += [f"{r['file']}: {r['error']}" for r in reports if not r["ok"]]
    valid = [r for r in reports if r["ok"]]
    problems += duplicate_names(valid)
    targets = {str(path) for path in files}
    if base:
        entries = changes(base)
        if contributor:
            problems += scope_problems(entries)
        targets = {str(ROOT / path) for status, path in entries if status != "D"}
    for report in valid:
        if str(pathlib.Path(report["file"]).resolve()) in targets or report["file"] in targets:
            problems += smoke(report)
    for problem in problems:
        print(f"::error::{problem}" if os.environ.get("GITHUB_ACTIONS") else problem)
    if problems:
        raise SystemExit(1)
    print(f"{len(valid)} chains valid")


def index():
    build_checker()
    files = chain_files()
    reports = run_checker(files)
    if any(not r["ok"] for r in reports):
        fail("invalid chains cannot be published; run check")
    chains = []
    for path, report in zip(files, reports):
        data = path.read_bytes()
        entry = json.loads(data)
        entry.update(sha256=hashlib.sha256(data).hexdigest(), requires=report["requires"], steps=report["steps"])
        chains.append(entry)
    return {"format": 1, "chains": chains}


def site(output):
    output = pathlib.Path(output)
    shutil.rmtree(output, ignore_errors=True)
    shutil.copytree(ROOT / "submit", output / "submit")
    text = json.dumps(index(), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    (output / "index.json").write_text(text + "\n", encoding="utf-8")
    (output / ".nojekyll").write_text("")


def bump():
    """Prefer the newest Spool release that ships the checker; else the newest master commit that has its sources."""
    current = pin()
    for release in json.loads(fetch(f"https://api.github.com/repos/{SPOOL}/releases?per_page=10")):
        if release.get("draft") or release.get("prerelease"):
            continue
        assets = {asset["name"]: asset["browser_download_url"] for asset in release.get("assets", [])}
        if ASSET in assets and f"{ASSET}.sha256" in assets:
            digest = fetch(assets[f"{ASSET}.sha256"]).decode().split()[0]
            proposed = {"version": release["tag_name"], "url": assets[ASSET], "sha256": digest}
            break
    else:
        commit = json.loads(fetch(f"https://api.github.com/repos/{SPOOL}/commits/master"))["sha"]
        try:
            fetch(f"https://raw.githubusercontent.com/{SPOOL}/{commit}/tools/chain-check/main.cpp")
        except OSError:
            print("Spool master has no spool-chain-check yet; keeping the pin")
            return
        proposed = {"commit": commit}
    if proposed != current:
        PIN.write_text(json.dumps(proposed, indent=2) + "\n")
        print(f"spool-chain-check pinned to {proposed.get('version') or proposed['commit'][:12]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("checker")
    checking = commands.add_parser("check")
    checking.add_argument("--base", help="smoke-test only chains changed since this ref")
    checking.add_argument("--contributor", action="store_true", help="also require changes to stay in chains/")
    commands.add_parser("site").add_argument("output")
    commands.add_parser("bump")
    arguments = parser.parse_args()
    if arguments.command == "checker":
        build_checker()
    elif arguments.command == "check":
        check(arguments.base, arguments.contributor)
    elif arguments.command == "site":
        site(arguments.output)
    else:
        bump()


if __name__ == "__main__":
    main()
