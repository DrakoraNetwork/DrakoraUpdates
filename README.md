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

A release records `loader`, `minecraft`, `version`, `build`, `fileName`, `size`, `sha256`, `downloadUrl`, and `curseforgeUrl`. `build` permits a rebuilt patch to update an older build with the same mod version. Its value must match the JAR's embedded `assets/progressivevelocity/release.properties`. Downloads must use the matching loader, Minecraft version, archive identity, byte count, checksum and signed location.

`updates.json` mirrors the release catalog for older updater implementations. It does not change their endpoint trust rules. Do not add releases until both their download and CurseForge file page exist.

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

## Runtime policy for PVelocity 0.2.12

The optional `runtimePolicy` object in `network.json` holds 25 settings. Publish it through the signing procedure above. Updated clients and server plugins poll the verified policy during normal operation. Server plugins check both GitHub mirrors about once a minute. An invalid signature, older revision, or malformed value keeps the last verified policy. Remove an override in a **higher** signed revision to restore its default.

Use lowercase backend IDs such as `terra`, `luna`, and `hub`. Routing maps also accept `*` for destinations with no specific entry. Region IDs refer to the authenticated endpoints provisioned in Velocity's local `regional.properties`, for example `eu` or `na`. The signed `russianTunnel` object above separately manages relay addresses, order, countries, and direct fallback for initial player connections.

| Setting | Effect and default |
| --- | --- |
| `regionalRoutingEnabled` | Velocity can arrange regional handoffs for capable clients. Defaults to `true` where local regional routing is configured. |
| `preferredProxyByDestination` | Prefer one region when the client and backend both respond to its probes. Defaults to measured selection. Existing handoff cooldown still applies. |
| `fallbackProxiesByDestination` | Try the listed measured, permitted regions in order if the preferred region cannot be used. Defaults to normal latency selection. This selects a route before the handoff. If login fails after a handoff, the existing authenticated return to Hub still applies. |
| `blockedProxiesByDestination` | Excludes listed regions from selection and from new joins to that destination on those regions. Defaults to empty. |
| `pausedDestinations` | Pauses new joins and transfers into listed destinations. Defaults to empty. Players already there can continue playing. |
| `maintenanceMessage` | Plain text for a paused or blocked join, up to 240 characters. Defaults to a generic unavailability message. |
| `routeProbeTimeoutMs` | Velocity's regional route preparation deadline, 1,000–12,000 ms. Default 12,000 ms. |
| `allowLocalOnProbeFailure` | After a failed regional probe, allow a separately verified local backend under the existing mode-aware transfer protocol. Production defaults to `true` to preserve the existing recovery path. |
| `hubMapIsolation` | Separate Xaero world-map storage for Hub, per pack. Default `true`. |
| `hubWaypointIsolation` | Separate Hub minimap and waypoint handling, per pack. Default `true`. |
| `hubAccessoryGuard` | Hub accessory compatibility for Prom2 Trinkets/Accessories or RH Curios, per pack. Default `true`. |
| `hubRollGuard` | Hub Combat Roll input and display suppression, per pack. Default `true`. |
| `hubSkillHudGuard` | Hide the Simply Skills HUD in Hub when installed. Prom2 only. Default `true`. |
| `emiReload` | EMI Hub compatibility and recipe reload when returning to Prom2. Default `true`. |
| `guidebookReload` | Patchouli compatibility and guidebook refresh on the modded backend, per pack. Default `true`. |
| `diagnosticsVerbose` | Adds route, probe, and connection evidence to the client and proxy logs. Default `false`. |
| `autoSupportUpload` | Send saved reports over the verified Drakora session. Default `true`. When paused, local files and the pending queue are still saved. |
| `pingSampleIntervalMs` | Client play-connection sampling interval, 500–10,000 ms. Default 1,000 ms. |
| `supportHints` | Plain-text advice appended for specific diagnostic codes, for example `pv-timeout`. Defaults to no additional advice. |
| `disabledArcadeGames` | Pauses new runs and invites for listed Arcade game IDs. Defaults to empty. Existing scores and runs are retained. |
| `arcadeDuelsEnabled` | Allows new duel invitations and acceptances. Defaults to `true`. Existing duels finish normally. |
| `dailyChallengeTargets` | Overrides daily targets for `creeper_run`, `flappy_chicken`, and `minecart_rush`. Omitted games keep their current daily rotation. Creeper Run requires at least 1,000 points. The target applies to scores recorded after the change. |
| `dailyChallengeRewards` | Base Mystery Dust per daily game, 0–25 before rank multipliers. Defaults to 25 and keeps the existing payout ceiling. A zero reward pauses new payouts for that game. Previously earned rewards remain unchanged. |
| `hubWelcome` | Optional plain-text message shown once per proxy session on reaching Hub. Default empty. |
| `arcadeMenuTitle` | Title of the Paper Hub's Arcade menu, up to 48 characters. Default `Drakora Arcade`. |

Client compatibility values are objects with optional `prom2` and `rh` booleans. A missing pack uses its default. Change map isolation before switching servers because Xaero establishes storage when the world loads. Keep an older-revision copy of the settings for recovery and publish it with a newer revision when needed.

```json
{
  "preferredProxyByDestination": {"terra": "eu"},
  "fallbackProxiesByDestination": {"terra": ["na"]},
  "hubWaypointIsolation": {"prom2": true, "rh": true},
  "supportHints": {"pv-timeout": "Include your support ID when opening a ticket."},
  "dailyChallengeTargets": {"creeper_run": 1200}
}
```
