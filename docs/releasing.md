# Releasing the SDK

The [Release SDK to GitHub and PyPI workflow](https://github.com/videogames-ai/videogames-ai/actions/workflows/publish.yml) is manual. Pushing to `main` runs tests only.

## Prepare a version

1. Set the version in `pyproject.toml` and add one `## X.Y.Z` section to [CHANGELOG.md](../CHANGELOG.md). The workflow uses that section for the GitHub release notes. Check that the public guides and `docs/navigation.json` describe this version.
2. Review the changes and merge them into `main`. Leave the tag and GitHub release creation to the workflow.
3. Run the workflow from `main` with the version field blank. Review the notes in the job summary and check the wheel, source distribution, SDK tests and CLI smoke test. A dry run keeps the files as a workflow artifact only.

## Publish

Run the same workflow from the reviewed version on `main`. Enter the exact version, such as `0.2.0`, without a leading `v`. Check the selected commit before approving any environment prompt.

The workflow builds and tests the package once in that run. It creates a GitHub draft for the tested commit and checks both attached files. PyPI receives the same wheel and source archive through Trusted Publishing. Keep the workflow filename `publish.yml` and environment `pypi` aligned with the PyPI publisher settings. This job needs no saved PyPI API token.

The final job compares both services’ SHA-256 digests to the build artifacts. It publishes the draft and verifies the GitHub tag, such as `v0.2.0`, points at the tested commit. The website can then use that tag for the public guides. Website deployment is separate.

## Recover a failed run

- **Before publishing to PyPI**. Inspect any existing draft and tag before retrying. A conflicting release, tag or package version stops the run. If GitHub already staged a draft, rerun only failed jobs in that workflow run to retain the tested artifacts and draft ID.
- **PyPI succeeded but the last job failed**. Check the files on both services. Once the cause is resolved, rerun the failed `finish` job in the original run. It can verify an already public release without rewriting it. Starting another full run would build new archives.
- **Incomplete uploads or mismatched files**. Stop and inspect the original artifacts, both published checksums and the source commit. Do not move an existing tag or replace files to force a match.
