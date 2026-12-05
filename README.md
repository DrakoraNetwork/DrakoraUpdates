# Drakora client configuration

Public network configuration and release metadata for the Drakora player mod on Minecraft 1.20.1. Player mod source remains private. Internal staff mods and private signing keys are not distributed here.

Clients supporting signed configuration fetch [network.signed.json](https://raw.githubusercontent.com/DrakoraNetwork/DrakoraUpdates/main/network.signed.json) at startup, before opening a new connection, and periodically while running. A connector waits at most 4.5 seconds for a refresh. Network requests run outside the render and packet threads. Unavailable or invalid responses preserve the last verified configuration, with a bundled configuration available for the first offline launch.

The released modpack builds that contain only a fixed endpoint list need one initial client update to gain this capability. Changing this repository cannot patch an older JAR that does not fetch configuration.

## Current proxy endpoints

The NA proxy uses `185.213.243.143:25572`, and the EU proxy uses `144.76.99.105:25829`. Players should connect through `play.drakora.org` or the regional Drakora hostnames. The retired node-1, UltraServers, and PebbleHost proxy addresses are no longer advertised.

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

### Relay policy for PVelocity 0.2.12 and later

| Field in `russianTunnel` | Meaning |
| --- | --- |
| `relays` | Ordered list of up to eight objects with `id`, numeric `host`, and `port`. Put the preferred endpoint first. Use unique lowercase IDs and distinct endpoints from `addresses`. An empty list disables tunneling for 0.2.12 and later. Omitting the list uses the legacy relay. |
| `autoCountries` | Up to 32 unique two-letter uppercase country codes. The default is `["RU"]`. An empty list disables automatic selection while allowing a manual tunnel preference. |
| `autoFallbackToDirect` | Defaults to `false`. Enable this to let Auto use the direct route when no configured relay answers the bounded Minecraft status check. Manual Tunnel keeps trying the preferred relay when no relay can be verified. |
| `relayHost` and `relayPort` | Legacy endpoint used by PVelocity 0.2.8 through 0.2.11. Keep this pair approved while supporting those clients. Remove the entire `russianTunnel` object to disable tunneling across supported versions. |

To add or replace a relay, provision it first, add its numeric IP and port to `addresses`, and set its position in `relays`. To remove a relay, remove that entry and update the legacy endpoint if it uses the same address. Remove the old address from `addresses` once it has no remaining role. Increase the revision and publish the signed update. Installed clients refresh the policy before a supported connection and periodically while connected. Existing sessions switch on their next connection.

For multiple relays, the client tries the first endpoint that answers a bounded Minecraft status check. Each connection decision lists the policy revision, selected route, reason, and any earlier relays that did not answer. The same information appears in the client's disconnect diagnostics.

The relay is a fixed Minecraft destination, not a general VPN or open proxy. Relay transport to EU requires mutual TLS. The EU ingress accepts forwarded source addresses only after that authentication. Country lookup failure keeps the direct connection; the manual preference remains available. No country or player IP is stored in the preference file.
