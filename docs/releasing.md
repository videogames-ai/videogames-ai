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

Check which job failed in the original run. Stop if a tag points at a different commit, an uploaded file has a different checksum or you cannot establish which run created the draft.

### The draft job failed

The `draft` job refuses to reuse an existing release. If the job stopped after creating a partial draft, a retry alone will fail again.

1. Confirm the run's `build` job succeeded, its `distributions` artifact is still available and `publish` never ran. Verify that this version has no files on PyPI. If the job failed before creating a draft, skip to step 4.
2. In GitHub Releases, check that the release is still marked **Draft**. Match its release ID or draft URL and target commit to the failed run. Compare any uploaded assets with the original artifact.
3. Only if those checks pass, delete that unpublished draft from [Releases](https://github.com/videogames-ai/videogames-ai/releases). Leave any Git tag intact.
4. In the original Actions run, select **Re-run failed jobs**. The draft job will use the original tested distributions.

### The publish job failed

Keep the successful GitHub draft. If PyPI received no files, fix the publishing issue and re-run failed jobs in the original run to reuse the draft ID and artifacts. If PyPI received any files, stop and reconcile their checksums with the original build before attempting recovery. An uploaded version cannot simply be overwritten.

### The finish job failed

If PyPI succeeded, check both services and resolve the failure. Re-run only `finish` in the original run. It can verify an already public release without rewriting it. Starting another full run would build new archives.
