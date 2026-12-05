# Your personal changes

The sync script **replaces** `custom_components/proxmoxve/` with the upstream
files on every run, so never rely on committing edits straight into it.
Keep your changes here as patches; they are re-applied after each sync.

## Create a patch

1. Run `python scripts/sync_upstream.py --force` and commit the clean result.
2. Edit the files in `custom_components/proxmoxve/`.
3. `git diff -- custom_components > patches/0001-my-change.patch`
4. `git checkout -- custom_components` (optional, the next sync re-applies it)

Patches are applied in alphabetical order (`0001-...`, `0002-...`).
If upstream changes the same lines, the sync fails and tells you which
patch to rebase.

## Optional patches

`patches/optional/` is **not** applied by the sync. To use one, move it up:
`mv patches/optional/enable-all-entities-by-default.patch patches/`

- `enable-all-entities-by-default.patch`: removes every
  `entity_registry_enabled_default=False`, so new installs get all the sensors.
  Entities already in your registry stay disabled: enable them once in
  Settings > Devices & services > Entities > (filter: disabled) > select > Enable.
