# Child Time Keeper on FlatPark

[FlatPark](https://flatpark.org) is a Flatpak remote that never builds apps
itself: its package downloads a release asset from the app's developer at
install time (Flatpak *extra-data*) and unpacks it into `/app/extra`.

So each release carries one more file,
`child-time-keeper-<version>-flatpark-x86_64.tar.xz`:

- **What it is:** our own Flatpak manifest, built in the same runtime
  (`org.freedesktop.Platform` 26.08) with every module installed under
  `/app/extra/child-time-keeper` instead of `/app`: the app, its Python wheels
  for the runtime's Python 3.14, and PortAudio.
- **How it is built:** `make flatpark-payload` (`tools/flatpark_payload.py`),
  locally or in the `flatpak` job of `.github/workflows/build.yml`.
- **How it reaches FlatPark:** the `flatpark` job of the release workflow calls
  `flatpark/publish-action`, and FlatPark's `resolve-update.sh` finds the file
  on the latest GitHub release by its exact name. Renaming the file breaks the
  FlatPark package's updates.

## The package

The files in this folder are the FlatPark package
(`registry/io.github.childtimekeeper.ChildTimeKeeper` in
[flatpark/flatpark](https://github.com/flatpark/flatpark)):

| File | Purpose |
|---|---|
| `flatpark.yml` | FlatPark's descriptor: catalogue entry, the declared permission, the update resolver. |
| `io.github.childtimekeeper.ChildTimeKeeper.yml` | The manifest; `@URL@`, `@SHA256@` and `@SIZE@` are filled in by `make flatpark-registry`. Its `finish-args` are the same as our own manifest's: keep them in step. |
| `apply_extra.sh` | Unpacks the tree at install time and checks it fits the runtime's Python. |
| `child-time-keeper-wrapper` | Puts the tree's site-packages on `PYTHONPATH` and starts `bin/child-time-keeper`. |
| `resolve-update.sh` | Finds the latest release and its tree for FlatPark's update check. |

`make flatpark-registry` assembles the folder in
`build-flatpark/registry/io.github.childtimekeeper.ChildTimeKeeper`, pinned to
the tree of the current version's GitHub release, with the desktop file, icon
and the metainfo (only its newest release: FlatPark adds the later ones). To
try it before a release exists, serve the tarball and point `PAYLOAD_URL` at it:

```sh
make flatpark-payload
python3 -m http.server 18766 --bind 127.0.0.1 &
make flatpark-registry PAYLOAD_URL=http://127.0.0.1:18766/child-time-keeper-<version>-flatpark-x86_64.tar.xz
```

Then copy the folder into a checkout of flatpark/flatpark and follow its
[submitting an app](https://github.com/flatpark/flatpark/blob/main/docs/packagers/submitting.md)
checks: `node scripts/audit-descriptor.mjs`, `./scripts/check-apply-extra.sh`
and `./scripts/publish.sh --verify` (it needs `ostree`; without it, add
`out/repo` as a remote and install from it by hand).

Once listed, FlatPark updates the package itself. Change the files here and
send them to FlatPark only when the packaging changes: new permissions, a new
runtime, another layout of the tree.
