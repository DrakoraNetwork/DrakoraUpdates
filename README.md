# Drakora client configuration

Public signed network routing and endpoint configuration for `ProgressiveVelocity` on Minecraft 1.20.1 and 1.21.1. Mod source and private signing keys remain private.

`ProgressiveVelocity 0.3.7+` distributes all mod updates exclusively through moderated CurseForge (`project 1717834`) and Modrinth (`fcXYNtAi`) releases with player consent and opt-out (`/clientmod`). `network.signed.json` no longer distributes client or staff `.jar` downloads.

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
| `downloadRoots` | Optional legacy HTTPS release download roots ending in `/`. Omitted because `network.signed.json` no longer distributes client or staff `.jar` downloads. |
| `downloadRedirectHosts` | Optional legacy HTTPS hosts for redirected release assets. Omitted alongside `downloadRoots`. |
| `curseforgeProject` | Official CurseForge project URL (`https://www.curseforge.com/minecraft/mc-mods/progressivevelocity`). |
| `releases` | Legacy release array, kept as `[]` so `network.signed.json` advertises no `.jar` downloads. |
| `staffPack` | Retired optional staff client pack catalog, omitted because `network.signed.json` no longer distributes client or staff `.jar` downloads. |

`releases` remains `[]` and `updates.json` stays `{"schemaVersion": 1, "releases": []}` for compatibility with older clients. `ProgressiveVelocity 0.3.7+` distributes all mod updates exclusively through moderated CurseForge (`project 1717834`) and Modrinth (`fcXYNtAi`) releases rather than GitHub Releases `.jar` entries.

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

`ProgressiveVelocity 0.3.7+` distributes all mod updates exclusively through moderated CurseForge (`project 1717834`) and Modrinth (`fcXYNtAi`) releases with player consent and opt-out (`/clientmod`). `network.signed.json` no longer distributes client or staff `.jar` downloads, and both `releases` and `updates.json` remain empty (`[]`).

When a player consents to an update from CurseForge or Modrinth, installation verifies the moderated release metadata and replaces the loader-reported mod path after Minecraft exits, keeping a `.bak` backup so a second mod copy is not loaded. Players can opt out or manage client update notices at any time with `/clientmod`.

## Russian connection route

PVelocity 0.2.8 can use the optional signed `russianTunnel` settings. Auto mode checks the connection country through Drakora's HTTPS trace endpoint and selects the alternate entry only for `RU`. The direct EU endpoint remains unchanged. Players can use `/pvelocity route auto`, `/pvelocity route direct`, or `/pvelocity route tunnel` while connected to Drakora. A reconnect applies a changed preference. Country detection reflects the public connection address and can differ when a VPN is in use.

The relay is a fixed Minecraft destination, not a general VPN or open proxy. Relay transport to EU requires mutual TLS. The EU ingress accepts forwarded source addresses only after that authentication. Country lookup failure keeps the direct connection; the manual preference remains available. No country or player IP is stored in the preference file.
