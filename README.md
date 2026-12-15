# Drakora client configuration

Public network configuration and release metadata for the Drakora player mod and staff client packs on Minecraft 1.20.1 and 1.21.1. Mod source and private signing keys remain private.

Clients supporting signed configuration fetch [network.signed.json](https://raw.githubusercontent.com/DrakoraNetwork/DrakoraUpdates/main/network.signed.json) at startup, before opening a new connection, and periodically while running. A connector waits at most 4.5 seconds for a refresh. Network requests run outside the render and packet threads. Unavailable or invalid responses preserve the last verified configuration, with a bundled configuration available for the first offline launch.

The released modpack builds that contain only a fixed endpoint list need one initial client update to gain this capability. Changing this repository cannot patch an older JAR that does not fetch configuration.

## Current proxy endpoints

The NA proxies use `163.123.60.26:25570` (primary) and `185.213.243.143:25572` (standby), and the EU proxy uses `144.76.99.105:25829`. Players should connect through `play.drakora.org` or the regional Drakora hostnames. The retired node-1, UltraServers, and PebbleHost proxy addresses are no longer advertised.

The previous public configuration URL remains a signed bootstrap recovery source for installed clients.

## Files and settings

`network.json` is the editable configuration. `network.signed.json` contains its exact bytes and an Ed25519 signature. `network-config.pub` is the public verification key. Clients pin that key and reject unsigned changes, reused revision numbers with different content, and older revisions than their current verified snapshot.

| Field | Meaning |
| --- | --- |
| `schemaVersion` | Configuration format, currently `1`. |
| `revision` | Positive integer increased for every configuration change. Never reuse it. |
| `domains` | Network domain roots, including their subdomains. |
| `addresses` | Trusted numeric IP addresses and their exact permitted ports. Hostnames cannot substitute for this check. |
| `configurationSources` | Ordered HTTPS configuration sources. The bundled bootstrap URL remains a recovery source. |
| `downloadRoots` | HTTPS release download roots ending in `/`. Downloads must have exactly a release tag and filename below a root. |
| `downloadRedirectHosts` | HTTPS hosts allowed to serve redirected release assets. |
| `curseforgeProject` | Official CurseForge project URL used to validate release links. |
| `releases` | Published player releases. An empty array advertises no update. |
| `staffPack` | Optional staff client pack catalog (`matchUuidHashes`, `matchNameHashes`, and per-loader `releases`). Verified PVelocity `0.3.3+` clients auto-sync the matching JAR only for matched/server-verified staff accounts, while `DrakoraStaffClient 0.2.1+` refuses to enable its features without live Velocity staff confirmation. |

A release records `loader`, `minecraft`, `version`, `fileName`, `size`, `sha256`, and `downloadUrl`. The optional `build` number distinguishes patches with the same version. Legacy clients match it against the JAR's embedded `assets/progressivevelocity/release.properties`. Downloads must use the matching loader, Minecraft version, archive identity, byte count, checksum and signed location.

`updates.json` lists releases for older updater implementations. These releases require both a GitHub download and a CurseForge file page. A GitHub release marked `"startupOnly": true` omits `curseforgeUrl` and appears only in the signed catalog used by the startup bootstrap.

## Publish a configuration change

Requires Python 3.9 or newer and OpenSSL with Ed25519 support.

1. Edit `network.json` and increase `revision`.
2. Sign it with the private key kept outside this repository:

   ```sh
   python3 tools/network_config.py sign --key /private/network-config.key
   python3 tools/network_config.py verify
   ```

3. Review and publish `network.json`, `network.signed.json`, and `updates.json` together through the normal repository review process.

Editing the plain JSON alone does not activate a change. Never upload the private signing key or put it in a release, issue, build artifact or source archive. The public key, protocol identifiers and signature verification remain client trust anchors rather than remotely editable settings.

## Client updates

Update notices appear only on the verified Drakora network. The player chooses whether to install. Downloads have a fixed deadline and byte limit. A failed check retries; a missing player or screen does not consume the notice. Installation replaces the actual loader reported mod path and keeps a backup with a `.bak` suffix, so a second mod copy is not loaded.

The running JAR stays untouched on every operating system. A separate installer waits for Minecraft to exit, verifies that the original and downloaded files are unchanged, and performs the atomic replacement. This also handles the loaded archive lock on Windows. Close Minecraft before reopening it. A launcher changed file, invalid download, lost authorization before preparation, or unsupported atomic replacement preserves the original. A failed deferred attempt leaves its prepared files and `.drakora-update-result.properties` beside the mod for diagnosis and manual recovery.

## Russian connection route

PVelocity 0.2.8 can use the optional signed `russianTunnel` settings. Auto mode checks the connection country through Drakora's HTTPS trace endpoint and selects the alternate entry only for `RU`. The direct EU endpoint remains unchanged. Players can use `/pvelocity route auto`, `/pvelocity route direct`, or `/pvelocity route tunnel` while connected to Drakora. A reconnect applies a changed preference. Country detection reflects the public connection address and can differ when a VPN is in use.

The relay is a fixed Minecraft destination, not a general VPN or open proxy. Relay transport to EU requires mutual TLS. The EU ingress accepts forwarded source addresses only after that authentication. Country lookup failure keeps the direct connection; the manual preference remains available. No country or player IP is stored in the preference file.
