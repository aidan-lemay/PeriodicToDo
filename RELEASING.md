# Releasing Periodic ToDo

Use this checklist to publish a Periodic ToDo version that the Home Assistant Marketplace and HACS can install and update. The Marketplace reads the latest published GitHub release, not a bare tag.

## Before the first release

Set the GitHub repository metadata that the Marketplace checks. Run these settings once.

1. Set the repository description, topics, and issues state.

```bash
gh repo edit aidan-lemay/PeriodicToDo \
  --description "Home Assistant integration for recurring reminders that restart when completed." \
  --add-topic home-assistant \
  --add-topic hacs \
  --add-topic periodic-todo \
  --enable-issues
```

2. Confirm the repository is public and GitHub detects the MIT license from `LICENSE`.
3. Confirm GitHub Actions are enabled for the repository.
4. Push the current branch so `.github/workflows/validate.yml` runs.
5. Confirm both validation jobs pass without ignored checks.
   - `HACS validation` runs `hacs/action` with category `integration`.
   - `hassfest validation` runs the Home Assistant integration validator.

## Release steps

Publish a full GitHub release whose tag matches `manifest.json`. The `v` prefix on the tag is standard; the numeric version MUST match `custom_components/periodic_todo/manifest.json`.

1. Set the new version in `custom_components/periodic_todo/manifest.json`.
2. Add the release entry to `CHANGELOG.md`.
3. Run the tests.

```bash
.venv/bin/python -m pytest -q
```

4. Commit the version and changelog changes.

```bash
git add custom_components/periodic_todo/manifest.json CHANGELOG.md
git commit -m "Release 0.1.0"
```

5. Create an annotated tag.

```bash
git tag -a v0.1.0 -m "v0.1.0"
```

6. Push the branch and tag.

```bash
git push origin main
git push origin v0.1.0
```

7. Publish a full GitHub release from the tag. A tag alone does not create a release.

```bash
gh release create v0.1.0 --title "v0.1.0" --notes-file CHANGELOG.md
```

8. Confirm the `Validate` workflow passes on the release commit.
9. Confirm the Marketplace or HACS shows the new version.

## Install as a custom repository

Users can install the repository before it is in the Marketplace catalog. The Marketplace validates custom repositories with the same rules as catalog entries.

1. Open **Settings** > **Marketplace** on Home Assistant 2026.11 or newer.
2. Select **Add from link**.
3. Enter `https://github.com/aidan-lemay/PeriodicToDo`.
4. Select **Add** with type **Integration** when prompted.
5. Open **Settings** > **Devices & services** > **Add integration** and select **Periodic ToDo**.

Home Assistant 2026.10 and older use HACS instead. Add the same URL as a custom repository with category **Integration**.

## Submit to the Marketplace catalog

Catalog inclusion makes the repository visible to all users without a link. The review queue can take months.

1. Confirm both validation workflows pass on the latest release commit without `ignore` settings.
2. Fork `hacs/default`.
3. Create a branch from `master`.
4. Add `"aidan-lemay/PeriodicToDo"` to the `integration` JSON file in alphabetical order.
5. Open a pull request from your own account.
6. Include links to the latest GitHub release, the passing `hacs/action` run, and the passing hassfest run in the pull request template.

References:

- [Get into the catalog](https://contributors.home-assistant.io/marketplace/guides/catalog/)
- [Marketplace validation checks](https://contributors.home-assistant.io/marketplace/reference/validation/)
- [Releases and updates](https://contributors.home-assistant.io/marketplace/guides/releases/)
- [HACS integration publishing](https://www.hacs.xyz/docs/publish/integration/)
