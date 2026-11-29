# Build a Darkride server on Synology

A community build guide for running a Darkride world server in Synology Container Manager, with persistent world data, disk-backed temporary space, verified backups and a recoverable upgrade process.

Example release: **1.1.5-beta**. Checked: **29 November 2026**. The Ubuntu 24.04 runtime and disk-backed temporary-storage approach were validated on an x86-64 Synology deployment. The companion templates use the standard ports for a new installation; an existing server must retain its own ports, identity and data layout.

All host names, accounts, addresses and world details are generic. This package contains no world data, credentials, private logs or personal deployment configuration.

Start with [the new-install steps](#1-prepare-the-project-folder). For maintenance, see [full recovery backups](#full-recovery-backups-on-synology), [safe upgrades](#a-safe-upgrade-sequence) and [troubleshooting](#troubleshooting).

## Before starting

Use a Synology NAS with an **x86-64 processor**, Container Manager and enough RAM and disk for the world. Check `uname -m` over SSH: the official Linux package used here requires `x86_64`. An ARM NAS needs a different supported server build; this recipe does not provide one. Darkride specifies Ubuntu 24.04 or newer for its Linux server; Ubuntu runs inside this container. See the [official server guide](https://darkride.ai/docs/worlds/your-own-server).

Install Container Manager from Package Center. Enable SSH for setup and sign in using your own administrator account. Commands below run **on the NAS in a Linux shell**, not in Windows PowerShell. The NAS needs Python 3 and outbound access to the official release downloads and Ubuntu package repositories.

This is a new-install build kit and a manual upgrade procedure. It does not automatically discover, migrate or update an existing installation.

## What runs where

| Component | Purpose |
| --- | --- |
| Ubuntu 24.04 image | Runtime dependencies and the official Darkride server binaries |
| Domain server | World identity, settings and visitor connections |
| Assignment clients | Audio, avatars, assets, messages, entity scripts and entities; optional vehicle physics |
| NAS data directory mounted at `/data` | World objects, uploaded assets, settings, accounts and backups |
| Separate NAS directory mounted at `/tmp` | Scratch space for ZIP assembly and other temporary work |

The container runs as a numeric non-root user, with a read-only application filesystem. Its writable data and temporary directories live on the NAS. Host networking lets the server use its fixed UDP ports directly; Compose therefore has no `ports:` section. [Docker host networking](https://docs.docker.com/engine/network/drivers/host/).

## 1 Prepare the project folder

Use GitHub's **Code → Download ZIP** button, or clone this repository. Extract the build files into a new NAS folder such as `/volume1/docker/darkride-server`, including the hidden example and ignore files. Use File Station permissions to restrict the project to the administrator accounts that manage it. Synology inherited ACLs can grant access beyond what a simple `chmod` command suggests.

The kit contains:

- [Dockerfile](./Dockerfile): builds a fresh image from Ubuntu and the official server archive.
- [compose.yaml](./compose.yaml): runtime configuration with disk-backed temporary space.
- [.env.example](./.env.example): generic paths, version and numeric user IDs.
- [run-server.sh](./run-server.sh): starts the services and shuts clients down before the domain server.
- [fetch-release.py](./fetch-release.py): verifies and extracts an official release.
- [verify-copy.py](./verify-copy.py): compares a stopped source with a backup or restored copy, including Synology ACLs.

In that directory:

```sh
cd /volume1/docker/darkride-server
cp .env.example .env
mkdir data tmp
sudo chown 10001:10001 data tmp
sudo chmod 0700 data
sudo chmod 1777 tmp
```

These ownership commands are for the **new, empty directories** just created. When upgrading, preserve the existing owner, group and ACLs rather than applying these commands recursively to world data. If your volume is not `volume1`, edit both paths in `.env`.

Keep the project folder private, including `.env`, generated configuration, container inspection exports and backups. Add the world token through the server settings page rather than putting it in these build files.

## 2 Download and verify the release

```sh
python3 fetch-release.py 1.1.5-beta
```

The script reads the official GitHub release metadata, selects the exact Linux x64 server archive, checks its SHA-256 digest, rejects unsafe archive paths and extracts `server.AppDir`. It records public download provenance in `release-provenance.json`. It refuses to overwrite an existing extracted server; use a new build directory for another release.

The published SHA-256 for the **1.1.5-beta Linux server archive** is:

```text
2e1880ea665eae8936d98e3697e832e17e1e30fc17d5e6c0cfe5d724827a0415
```

For a different version, check that version's [official release page](https://github.com/caitlynmeeks/darkride-interface/releases). A hash for one release does not verify another.

## 3 Build and check the image

On Synology, Docker is commonly installed at `/usr/local/bin/docker`. The commands below use that path and `sudo`; adapt them if your account already has Docker access or your installation uses a different location.

```sh
sudo /usr/local/bin/docker compose --env-file .env -f compose.yaml config --quiet
sudo /usr/local/bin/docker compose --env-file .env -f compose.yaml build --pull
```

The Dockerfile installs the runtime libraries and copies the verified official binaries into a clean Ubuntu image. It does not build on top of an old world-server image. `libharfbuzz0b` and `libopengl0` are included because shared-library checks identified them as required.

For the example release, check both executables before starting a world:

```sh
sudo /usr/local/bin/docker run --rm --network none --read-only \
  --entrypoint /usr/bin/ldd darkride-synology:1.1.5-beta \
  /opt/darkride/server.AppDir/usr/bin/domain-server \
  /opt/darkride/server.AppDir/usr/bin/assignment-client
```

There should be no `not found` entries. This checks linked libraries; starting a test world is still required to verify application behavior. A future release may require different libraries. Record the built image ID as well as its version tag, since base-image and package updates can change a later build.

## 4 Start the server and secure its settings

Before starting, ensure the NAS firewall and router do not expose TCP **40100 or 40101** to the internet. Host networking exposes listeners on the NAS itself. Keep the administration interface behind local access or an SSH tunnel.

```sh
sudo /usr/local/bin/docker compose --env-file .env -f compose.yaml up -d --no-build
sudo /usr/local/bin/docker logs --tail 100 darkride
```

From your own computer, create a tunnel using your own NAS account and address:

```sh
ssh -N -L 40100:127.0.0.1:40100 your-admin@NAS_LAN_IP
```

Open `http://localhost:40100`. Set an admin username and password before adding the world access token. Darkride 1.1.5 restricts an unprotected settings page to local access; the tunnel supplies that access. Follow [Darkride's connection instructions](https://darkride.ai/docs/worlds/your-own-server#_3-connect-it-to-your-world).

The launcher initializes a minimal configuration only when `/data/config.json` does not exist. It never replaces an existing configuration, and refuses a mismatch between the configured domain port and the environment. This recipe puts the active domain configuration at `/data/config.json`; other installations can use a different layout.

If you prefer the DSM interface after building, Container Manager's **Project** feature accepts a Compose file. Keep the same project path, `.env`, image tag and mounts. Use one project to manage a deployment rather than creating a second instance alongside it. [Synology Project documentation](https://kb.synology.com/en-global/DSM/help/ContainerManager/docker_project).

## 5 Connect a world and allow visitors

For a **new world**, create it under My Worlds on darkride.ai, disable hosted instances for that world, and generate its World ID and access token. Connect the self-hosted server using its settings page. For an **existing world**, preserve its ID and token; an upgrade does not require creating a replacement world.

Choose access permissions on the self-hosted server, set the connection method to **My address only**, and complete the checks in the [official guide](https://darkride.ai/docs/worlds/your-own-server#_4-let-visitors-in).

For the unmodified example configuration:

| Port | Purpose | Router forwarding |
| --- | --- | --- |
| UDP 40102 | Domain server | Required for internet visitors |
| UDP 40110 to 40115 | Six assignment clients | Required for internet visitors |
| UDP 40116 | Optional physics client | Required when vehicle physics is enabled |
| TCP 40100 and 40101 | Administration | Keep off the public internet |

Forward only the required UDP ports to the NAS's reserved LAN address, and allow them in its firewall. For LAN-only use, router forwarding is unnecessary. Changing these ports requires matching the server configuration, environment, firewall and router rules.

For vehicles, set `ENABLE_PHYSICS_CLIENT=1` in `.env`, recreate the service with `compose up -d --no-build`, and enable **Run vehicle physics on the server** in Darkride's settings. Allow UDP 40116. This launcher assigns six consecutive client ports, adding the seventh for physics. It does not start general-purpose scripted agents or bots.

## 6 Verify the world and backups

Join from a viewer and inspect several objects, textures and sounds. Open the Asset Browser and check that mapped assets are listed. After a server replacement, leave and rejoin the world; restart the viewer if its server connections have not refreshed. An empty view alone does not prove that stored assets have been deleted.

Check the settings page and assignment list: expect six fulfilled roles, or seven with physics. A running container or a password prompt proves only part of the system is working. Check scripts, vehicle behavior and a second visitor where those features matter.

Under **World content**, create a new backup and use **Download**. Test the resulting ZIP with an archive checker, and confirm that it contains world objects, asset mappings and the referenced asset files. For example:

```sh
python3 -m zipfile -t downloaded-backup.zip
```

A CRC check catches damaged ZIP entries; it does not by itself prove every mapped asset is present. For a stronger check, compare the mappings against the archived asset hashes, and test restoration in an isolated server.

## Why temporary space uses disk

Docker `tmpfs` uses memory. A container can exhaust a 256 MiB `/tmp` limit while the NAS volume still has abundant free disk. Increasing a `tmpfs` limit increases the potential RAM use; it does not turn that storage into disk. [Docker tmpfs documentation](https://docs.docker.com/engine/storage/tmpfs/).

The Compose file instead bind-mounts the separate `TMP_DIR` directory at `/tmp`. That gives ZIP assembly access to the NAS filesystem. The mount remains writable while application files stay read-only. [Docker bind mounts](https://docs.docker.com/engine/storage/bind-mounts/).

Check it with:

```sh
sudo /usr/local/bin/docker exec darkride df -h /tmp /data
```

`/tmp` should report the NAS filesystem rather than a small `tmpfs`. It shares the volume's available capacity unless you separately configure a quota. Keep working headroom for temporary archives, the downloaded ZIP, world data and retained backups; several copies may coexist. Do not delete scratch files while a backup or server process is using them.

## Full recovery backups on Synology

Keep both a native content ZIP and a **full backup of the persistent data and deployment settings**. The ZIP is convenient for content transfer; it does not replace the configuration, world identity, account state and container settings needed for full recovery.

For a consistent full copy, stop the Darkride container gracefully and confirm it is stopped before capturing the data. The included supervisor stops assignment clients before the domain server. Copy all mounted persistent data, not just the entity file or assets directory. Record the image ID, Compose file, environment, numeric ownership and any additional mounts privately.

On a compatible Btrfs NAS, a quiescent snapshot with a separately verified writable restore or clone can preserve filesystem metadata. Synology Snapshot Replication and supported backup products are alternatives; check the feature support of the particular NAS and shared folder. Keep an additional independent backup for disk or NAS failure: a snapshot on the same device is primarily rollback protection.

Synology ACLs and extended attributes matter. A tar archive that lists successfully is not proof of a restorable ACL-preserving backup, particularly if tar reports that POSIX ACL support is unavailable. Likewise, `rsync -a` alone omits ACL and xattr preservation. A Synology rsync build may support `-aHAX --syno-acl --numeric-ids`; check that build's options and prove the restore rather than assuming them.

After making a backup, restore it into a **new, separate directory**. While both trees are quiescent, the supplied comparator can check them:

```sh
sudo python3 verify-copy.py /ABSOLUTE/STOPPED_SOURCE /ABSOLUTE/RESTORED_COPY
```

It reads both trees without changing them and checks file hashes, ownership, modes, file timestamps, links, xattrs and Synology ACL metadata. It fails on unreadable metadata or differences, including inherited ACL differences. Diagnose those differences rather than suppressing the check. The helper's Linux-mode recognition is intentionally narrow; an unfamiliar DSM ACL-tool response requires review.

## A safe upgrade sequence

1. **Prepare while the old server runs.** Use a fresh build directory and a new version tag. Download and verify the official release, build a clean image and check dependencies. Keep the current image and configuration.
2. **Back up before testing.** Export a content ZIP if possible, then stop the original server long enough to capture a consistent full backup. Verify a separate restore, including Synology permissions. Restart the old server while preparing the candidate if needed.
3. **Test an isolated restored copy.** Give the candidate separate data and temporary directories. Remove the production identity, tokens, admin credentials and external scripts from that disposable test copy, and use an internal-only Docker network with no published ports. Do not run the test on host networking beside production. Loopback-only `--network none` is useful for library checks but can prevent Darkride clients from establishing their normal connections. An internal network is not a complete sandbox for hostile content; restrict host access too where necessary.
4. **Exercise the candidate.** Check fulfilled assignments, loaded entities, mapped assets and native ZIP creation, download and restoration. A large ZIP tests the temporary-space arrangement. Keep the immutable backup outside the candidate's writable data.
5. **Capture the final live state.** Stop the original again, make and verify a final backup of all changes since the earlier snapshot, and prepare a separate writable data copy for the new version. Do not let the new version write into the only pre-upgrade data copy.
6. **Switch deliberately.** Retain the original container under a unique rollback name and disable its automatic restart before leaving it stopped. Start the new image against the new data and its disk-backed temporary directory. Preserve the old ports, world identity, token and access permissions. Keep only one live server for that world.
7. **Accept or roll back.** Verify world access in the viewer, assets, scripts and backups. On failure, stop the candidate before restarting the preserved original with its untouched data. Keep failed candidate data separately for diagnosis.

This is a sequence to implement for the actual installation, not a claim that the build kit performs unattended upgrades. Existing data layouts and Compose projects must be inspected before issuing cutover commands.

## Rollback principles

An older server must use its **pre-upgrade data**, because a newer release can migrate file formats. Retaining only the old image is insufficient.

Stop the new server, preserve its changed data separately, return the retained old container to its intended name if necessary, and start it with the original data path and settings. Prevent both versions from starting automatically together. A later rollback returns the world to the backup's point in time, so preserve intervening edits before choosing it.

Keep rollback copies until the world, backups and any specialized features have passed acceptance checks. Delete old images, snapshots and directories only after identifying which ones the active container actually uses.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| ZIP creation fails although the NAS has free space | Inspect `df -h /tmp`; confirm `/tmp` is disk-backed and writable by the container UID |
| Missing `libharfbuzz.so.0` or `libOpenGL.so.0` | Confirm the Dockerfile includes `libharfbuzz0b` and `libopengl0`, rebuild, then repeat `ldd` |
| World appears empty just after an upgrade | Reconnect or restart the viewer; then inspect entity and asset assignments before changing data |
| Container runs but assets are missing | Check the real `/data` bind source, configured paths, mapping inventory, permissions and the asset-server assignment |
| Settings page rejects remote access | Use the SSH tunnel; set or use the existing admin sign-in |
| Server reports a configured-port mismatch | Preserve the existing port or reconcile configuration and environment while stopped |
| Isolated test assignments do not connect | Use an internal Docker bridge with a real internal address, rather than loopback-only networking |
| Copy contents match but ACL verification fails | Compare Synology ACL entries, inheritance, ownership and xattrs before treating the copy as a recovery backup |

Server-side files and scripts must also comply with the current Darkride URL and asset-size rules. Consult the release notes before changing script-engine or network settings.

## Validation

The launcher was tested on Synology with fresh disposable data: six fulfilled roles on UDP 40110 to 40115, and seven on 40110 to 40116 with vehicle physics enabled. The installed Synology Compose plugin accepted the template. The restore comparator passed against an independent Btrfs restore, including Synology ACLs. Archive checks rejected traversal paths, unsafe symlinks and duplicate entries. These tests used isolated networking and did not interrupt the live world.

## Official references

- [Run your own world server](https://darkride.ai/docs/worlds/your-own-server)
- [Darkride 1.1.5 release and checksums](https://github.com/caitlynmeeks/darkride-interface/releases/tag/v1.1.5-beta)
- [Synology Container Manager projects](https://kb.synology.com/en-global/DSM/help/ContainerManager/docker_project)
- [Docker host networking](https://docs.docker.com/engine/network/drivers/host/)
- [Docker bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker tmpfs storage](https://docs.docker.com/engine/storage/tmpfs/)
