"""Release checks for publish.yml. Only the draft and finish jobs can write to GitHub."""

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import tomllib


def release_notes(version):
    sections = re.split(r"^## (.+)$", Path("CHANGELOG.md").read_text(), flags=re.MULTILINE)
    entries = [
        text.strip() for heading, text in zip(sections[1::2], sections[2::2]) if heading == version
    ]
    if len(entries) != 1 or not entries[0]:
        raise SystemExit(f"Expected one CHANGELOG.md entry for {version}")
    return (
        f"{entries[0]}\n\n"
        f"[PyPI](https://pypi.org/project/videogames-ai/{version}/) · "
        f"[Guides](https://github.com/videogames-ai/videogames-ai/tree/v{version}/docs)\n\n"
        f"```sh\npython -m pip install videogames-ai=={version}\n```\n"
    )


def check_version(project, requested, ref):
    version = project["version"]
    if project["name"] != "videogames-ai" or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise SystemExit("Expected a videogames-ai release version like 0.2.0")
    if requested and (ref != "refs/heads/main" or requested != version):
        raise SystemExit(f"Publish {version} from main only")
    return version


def distributions(version):
    names = {f"videogames_ai-{version}-py3-none-any.whl", f"videogames_ai-{version}.tar.gz"}
    files = list(Path("dist").iterdir())
    if {path.name for path in files} != names:
        raise SystemExit(f"Expected exactly the {version} wheel and source distribution")
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in files}


def pypi_files(version):
    try:
        with urlopen(f"https://pypi.org/pypi/videogames-ai/{version}/json", timeout=15) as response:
            data = json.load(response)
    except HTTPError as error:
        if error.code == 404:
            return None
        raise
    return {file["filename"]: file["digests"]["sha256"] for file in data["urls"]}


def api(path, *options):
    result = subprocess.check_output(
        ["gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}", *options],
        text=True,
    )
    return json.loads(result)


def check_tag(tag, sha, *, required=False):
    refs = api(f"git/matching-refs/tags/{tag}")
    matches = [ref["object"]["sha"] for ref in refs if ref["ref"] == f"refs/tags/{tag}"]
    if (matches or required) and matches != [sha]:
        raise SystemExit(f"Expected {tag} to point to {sha}. Refusing to move an existing tag.")


def check_release(release, tag, sha, files):
    if release["tag_name"] != tag or release["target_commitish"] != sha:
        raise SystemExit("Release tag or target differs from the tested commit")
    assets = {asset["name"]: asset.get("digest") for asset in release["assets"]}
    if assets != {name: f"sha256:{digest}" for name, digest in files.items()}:
        raise SystemExit("GitHub release assets differ from the tested distributions")


def draft(version, sha, files, notes):
    tag = f"v{version}"
    check_tag(tag, sha)
    if pypi_files(version) is not None:
        raise SystemExit("This version already exists on PyPI. Resume the original release run.")
    pages = api("releases?per_page=100", "--paginate", "--slurp")
    if any(item["tag_name"] == tag for page in pages for item in page):
        raise SystemExit(
            f"A release or draft already exists for {tag}. Inspect it before retrying."
        )

    subprocess.run(
        [
            "gh",
            "release",
            "create",
            tag,
            "--draft",
            "--target",
            sha,
            "--title",
            f"videogames-ai {version}",
            "--notes-file",
            "-",
            *(f"dist/{name}" for name in files),
        ],
        input=notes,
        text=True,
        check=True,
    )
    release_id = subprocess.check_output(
        ["gh", "release", "view", tag, "--json", "databaseId", "--jq", ".databaseId"],
        text=True,
    ).strip()
    release = api(f"releases/{int(release_id)}")
    check_release(release, tag, sha, files)
    if not release["draft"]:
        raise SystemExit("Expected an unpublished GitHub draft")
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        print(f"release_id={release_id}", file=output)


def finish(version, sha, files):
    tag = f"v{version}"
    path = f"releases/{int(os.environ['RELEASE_ID'])}"
    for attempt in range(12):
        published = pypi_files(version)
        if published == files:
            break
        if published and not published.items() <= files.items():
            raise SystemExit("PyPI files differ from the tested distributions")
        time.sleep(5)
    else:
        raise SystemExit("PyPI has not listed both files yet. Retry the finish job.")

    release = api(path)
    check_release(release, tag, sha, files)
    check_tag(tag, sha)
    if release["draft"]:
        release = api(
            path, "--method", "PATCH", "-F", "draft=false", "-f", f"target_commitish={sha}"
        )
        check_release(release, tag, sha, files)
    if release["draft"]:
        raise SystemExit("The GitHub release is still a draft")
    check_tag(tag, sha, required=True)
    print(release["html_url"])


def main(command):
    project = tomllib.loads(Path("pyproject.toml").read_text())["project"]
    requested = os.environ["REQUESTED_VERSION"]
    version = check_version(project, requested, os.environ["GITHUB_REF"])
    notes = release_notes(version)
    if command == "check":
        print(notes)
        return
    if not requested:
        raise SystemExit("A dry run cannot publish")
    files = distributions(version)
    if command == "draft":
        draft(version, os.environ["GITHUB_SHA"], files, notes)
    elif command == "finish":
        finish(version, os.environ["GITHUB_SHA"], files)
    else:
        raise SystemExit("Expected check, draft or finish")


if __name__ == "__main__":
    main(sys.argv[1])
