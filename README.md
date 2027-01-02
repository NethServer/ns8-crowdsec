# ns8-crowdsec

CrowdSec is an open-source and lightweight software that allows you to detect peers with malevolent behaviors and block them from accessing your systems at various levels (infrastructural, system, applicative).
To achieve this, CrowdSec reads logs from different sources (files, streams ...) to parse, normalize and enrich them before matching them to threats patterns called scenarios.

ns8-crowdsec installs the LAPI (local api) on the node, composed of agent (to read logs) and a list of collections to parse them (scenarios, parsers...), the notifications can be sent by email.
When crowdsec detects an IP which is abusing it triggers an alert and then a decision (ban) to block the IP with a bouncer (iptable with IPSET). The bouncer is installed on the node however it could be installed to another Linux machine.

## Documentation

https://docs.crowdsec.net/docs/intro

## Install

**You can install only one crowdsec instance on the node**, other crowdsec instance will conflict with crowdsec1 and fail to start

Instantiate the module with:

    add-module ghcr.io/nethserver/crowdsec:latest 1

The output of the command will return the instance name.
Output example:

    {"module_id": "crowdsec1", "image_name": "crowdsec", "image_url": "ghcr.io/nethserver/crowdsec:latest"}

## Configure email notification

ns8-crowdsec detects changes in the event smarthost-changed and adapt to the new settings to send email when the alerts or decisions come.

First of all, you need to set the smarthost credentials in the `Settings > Smarthost` panel of the cluster-admin UI

then trigger the action configure-module (see below)

The "View Active Decisions" link in the email points to the cluster-admin UI of the leader node. The leader hostname is read when the service starts. After a leader switch, restart the module to update the link:

    systemctl restart crowdsec1

## Configure

Let's assume that the crowdsec instance is named `crowdsec1`. Once installed the container is up, nothing is needed, customisation can be done :

- by editing a file inside /var/lib/nethserver/crowdsec1/state/crowdsec_config where all config files are stored
- by editing a file inside the container use the wrapper with the name of the container : `podman exec -ti crowdsec1 bash`

then restart the container : `systemctl restart crowdsec1`

You can also modify settings with the configure-module action

    api-cli run configure-module --agent module/crowdsec1 --data - <<EOF
    {
        "helo_host": "foo.domain.com",
        "receiver_emails": ["user@domain.com","user@domain.org"],
        "group_threshold": 100,
        "daily_report": true,
        "threshold_window": 0,
        "bantime": "1",
        "dyn_bantime": true,
        "whitelists":["10.10.10.0/8","1.2.3.4","foo.com","foo.foo.org","12123564.org"],
        "enable_online_api": true,
        "ban_local_network": false
    }
    EOF

- `bantime`: set the ban time in minutes
- `dyn_bantime`: enable a dynamic ban_time ((number of ban +1) *4) (same unit as ban_time)
- `receiver_emails`: all emails account you want to notice when decisions or alert come
- `group_threshold`: send an email as soon as this number of new alerts is reached (default is 100)
- `daily_report`: also send the new alerts every 24 hours, even below `group_threshold` (true/false default is true). When false, alerts are counted until `group_threshold` is reached, however long it takes
- `threshold_window`: send the `group_threshold` email only if the threshold is reached within this number of minutes (0-1440, default is 0, no time limit)
- `helo_host`: set a fully qualified domain name to use the relevant helo with postfix.(could be empty `""`)
- `whitelists`: whitelist domain, ip or network to crowdsec, no ban will occurs for that list
- `enable_online_api`: enable/disable to  push signals and receive bad IPs from crowdsec hub (true/false default is true)
- `ban_local_network`: enable/disable to ban on private IP address range

## Threat Shield premium blocklists

Nethesis **Threat Shield** blocklists, imported as CrowdSec decisions and
enforced by the firewall bouncer.

- **Subscription**: this node sends its own bans to Nethesis Insights and
  receives the Nethesis global allowlist. The push is on by default while the
  cluster has a subscription, even with no blocklist enabled; see below to
  turn it off.
- **Threat Shield entitlement**: required to download the blocklists below.
  Without it, their previously imported entries are removed.
- Custom allowlists and blocklists need neither, see below.

Available blocklists:

| Key | Description | Confidence |
|---|---|---|
| `yoroimallvl1` | Yoroi malware - Level 1 | 10 |
| `yoroimallvl2` | Yoroi malware - Level 2 | 8 |
| `yoroisusplvl1` | Yoroi suspicious - Level 1 | 10 |
| `yoroisusplvl2` | Yoroi suspicious - Level 2 | 8 |
| `nethesislvl3` | Nethesis suspicious - Level 3 | 6 |
| `nethesis-insights` | Nethesis community - Level 2 | 8 |

Confidence goes from 1 to 10; it is not shown for community subscriptions.
All lists are refreshed every 30 minutes.

Enable blocklists from the **Threat Shield IP** page of the UI, or with:

    api-cli run module/crowdsec1/set-threat-shield --data '{
      "feeds": ["yoroimallvl1", "nethesislvl3", "nethesis-insights"]
    }'

Disable all blocklists and remove their entries:

    api-cli run module/crowdsec1/set-threat-shield --data '{"feeds": []}'

Sending bans and the global allowlist do not depend on this selection.

Show blocklists, entry counts, confidence and last update:

    api-cli run module/crowdsec1/list-threat-shield

Check whether an address is blocked by a Threat Shield blocklist (exact
addresses only, see the known limitation below):

    api-cli run module/crowdsec1/search-threat-shield-decision --data '{"ip": "185.220.101.5"}'

Show the imported blocklist entries enforced by the firewall:

    nft list set crowdsec crowdsec-blacklists-cscli-import

The "Blocked" column counts the packets the firewall dropped from each list's
addresses in the last 24 hours. An address on several lists is counted for the
one with the highest confidence. Show the counts of the last 24 hours:

    api-cli run module/crowdsec1/list-threat-shield | jq '.feeds[] | {key, blocked_24h}'

Show the firewall counters not yet saved by the import (it saves and resets
them every 30 minutes):

    nft list counters table inet threat_shield

Known limitation: the firewall bouncer, in nftables mode, cannot enforce
network (CIDR) entries: it would block only the first address of each network
([cs-firewall-bouncer#396](https://github.com/crowdsecurity/cs-firewall-bouncer/issues/396)).
The import therefore skips every network wider than one address, so the
UI entry counts and the search above cover single addresses only. The
Yoroi lists hold single addresses only, while `nethesislvl3` includes
about 3,000 networks that are not imported.

Show the Nethesis global allowlist:

    runagent -m crowdsec1 cscli allowlists inspect nethesis_threat_shield

The Nethesis global allowlist is always imported while the cluster has a
subscription: it can't be turned off.

Stop sending this node's bans to Nethesis Insights (command line only):

    runagent -m crowdsec1 sh -c 'echo NETHESIS_INSIGHTS_PUSH=False >> "$AGENT_STATE_DIR/environment"'
    systemctl reload crowdsec1

All blocklists, `nethesis-insights` included, and the global allowlist keep
working. To send bans again, remove that line from
`/var/lib/nethserver/crowdsec1/state/environment` and reload the service.

Test servers only: change the `nethesis-insights` URL in
`/var/lib/nethserver/crowdsec1/etc/threat-shield-feeds.json`, then run
`systemctl reload crowdsec1`. The server certificate must be trusted, and
module updates restore the file.

### Custom allowlists and blocklists

Plain lists, one IP address or CIDR per line, downloaded over `http` or
`https` every 30 minutes. They work without a subscription and are never
sent the subscription credentials.

    api-cli run module/crowdsec1/set-threat-shield --data '{
      "feeds": ["yoroimallvl1", "custom-mylist"],
      "custom_allowlists": [{"name": "office", "url": "https://example.org/allow.txt", "description": "Office IPs", "enabled": true}],
      "custom_blocklists": [{"name": "mylist", "url": "https://example.org/block.txt", "description": "My list"}]
    }'

- `name`: 3 to 16 lowercase letters and digits, starting with a letter,
  unique per kind; names starting with `nethesis`, `yoroi` or `crowdsec`
  are reserved.
- A missing `custom_allowlists` or `custom_blocklists` keeps the current
  rows; an empty array removes them all.
- Each enabled allowlist is the cscli allowlist `threat_shield_<name>`. If
  a download fails, the last good copy stays.
- A custom blocklist is the feed `custom-<name>`: enable it in `feeds`.
  Its confidence is not rated and it is ranked after the catalog feeds.
  Networks wider than one address are skipped, see the known limitation
  above.
  Loopback, link-local, multicast and reserved addresses are skipped too,
  and private ones unless Local network blocking is enabled in Settings.
- At most 100,000 entries per list are imported; the rest is reported
  under `last_import` in `list-threat-shield`.
- A custom allowlist that was never downloaded only reports its error;
  blocklists are still imported.
- A URL can hold credentials (`https://user:pass@...`, `@` and `:` in them
  percent-encoded): they are sent as HTTP Basic authentication, never after
  a redirect. They are stored in plain text, backups included.

The lists are saved in `threat_shield_lists.json`, included in the backup.

### Request an allowlist exception

Available from the command line only. Ask Nethesis to remove a false positive
from the `nethesis-insights` blocklist:

    api-cli run module/crowdsec1/request-allowlist --data '{
      "cidr": "203.0.113.7",
      "reason": "This is our office egress IP"
    }'

- `cidr`: an address or a network, at most `/24` (IPv4) or `/48` (IPv6).
- `reason`: why the address should be allowed.

Returns `{"accepted": true, "requests": N}`, where `N` is how many systems
have asked for the same address. Repeating a request has no effect. Requires
the Threat Shield entitlement; if the server rejects the request, the task
fails with the server's error.

## Permanent bans (local blocklist)

The Local blocklist of the Threat Shield IP page holds addresses banned
permanently. CrowdSec has no endless decision: each address gets a ban of
`876000h` (~100 years) with reason `permanent: local blocklist`.

    api-cli run module/crowdsec1/set-local-blocklist --data '{"local_blocklist": ["203.0.113.7", "2001:db8::7"]}'

- `local_blocklist`: the whole list, single IPv4 or IPv6 addresses (networks
  are refused, at most 1000); it replaces the previous one.
- An invalid line fails with `not_valid`, an allowlisted address with
  `ip_allowlisted`.
- The list is saved in `LOCAL_BLOCKLIST` (backed up) and applied again at
  every service start and after deleting all detections: removed addresses
  are unbanned, missing ones are banned again.
- `get-configuration` returns it as `local_blocklist`.

Temporary bans are unbanned from the Activity page. `unban-ip` with
`"action": "unban"` deletes the temporary bans of one address, never the
permanent and Threat Shield ones; `"unban_all"` keeps them too:

    api-cli run module/crowdsec1/unban-ip --data '{"action": "unban", "ip": "203.0.113.7"}'

## get-configuration

Display the configuration

    api-cli run get-configuration --agent module/crowdsec1 | jq

## Disable whitelist

By default whitelist is enabled to never ban IP on the local network, for test purpose you could disable it

    runagent -m crowdsec1 cscli parsers remove crowdsecurity/whitelists
    systemctl restart crowdsec1

### cscli

Crowdsec come with a cli tool, available within the application environment. Get a shell with:

    runagent -m crowdsec1 bash -l

Then run the tool as

    cscli --help

- help on a specific command:  `cscli <command> --help`
- get a glance : `cscli metrics`
- see the state of installed bouncers : `cscli bouncers list`
- see the active decisions(ban): `cscli decisions list`
- see the alerts (discovered IP): `cscli alerts list`
- see the details of an alert: `cscli alerts inspect <alert_ID> -d`
- see installed collections : `cscli collections list` or `cscli collections list --all`
- upgrade collections (a systemd timer does upgrade the collection every 15 days): `cscli hub update && cscli hub upgrade`

- ban manually an IP: `cscli decision add -i 1.2.3.4`
- unban an IP `cscli decision delete -i 1.2.3.4`
- ban a network `cscli decision add -r 1.2.3.0/24`
- unban a network `cscli decision delete -r 1.2.3.0/24`
- unban from a scenario `cscli decisions delete -s crowdsecurity/ssh-bfcscli`
- unban all decisions `cscli decisions delete --all`

- inspect a collection: `cscli collections inspect crowdsecurity/sshd`
- inspect a scenario: `cscli scenarios inspect crowdsecurity/ssh-bf`
- inspect a parser: `cscli parsers inspect crowdsecurity/sshd-logs`

## WebTop scenario

ns8-crowdsec ships a custom parser and scenario that ban an IP after repeated failed WebTop logins. They read the `webtop-auth` lines logged by WebTop, which carry the real client IP.

The parser and scenario are exposed as the `nethesis/webtop` collection. It is enabled by default, for new and existing installations, and can be disabled from the Web interface.

From CLI, set the `WEBTOP_COLLECTION_ENABLED` variable, then restart the module:

    runagent -m crowdsec1 python3 -c 'import agent ; agent.set_env("WEBTOP_COLLECTION_ENABLED", "False")'
    systemctl restart crowdsec1

## NethVoice / Kamailio scenarios

Besides the CrowdSec hub collections, ns8-crowdsec ships custom parsers/scenarios to detect:

- HTTP brute-force and exploit-scan attacks against the NethVoice CTI middleware
- Brute-force attacks against the NethVoice admin API login endpoint (`/freepbx/rest/login`)
- Brute-force attacks against the NethVoice reports application login (`reports-api`)
- SIP brute-force attacks against Kamailio authentication

These protections are enabled by default for new installations.
For existing installations, the protections are disabled by default and can be managed from the Web interface.

From CLI, the protection can be enabled/disabled by setting the `NETHVOICE_COLLECTION_ENABLED=True` variable in the module's `.env` file:

    runagent -m crowdsec1 python3 -c 'import agent ; agent.set_env("NETHVOICE_COLLECTION_ENABLED", "True")'

Then restart the module for changes to take effect:

    systemctl restart crowdsec1

To disable, remove the variable from `.env`, then restart:

    runagent -m crowdsec1 python3 -c 'import agent ; agent.set_env("NETHVOICE_COLLECTION_ENABLED", "False")'
    systemctl restart crowdsec1

## Instance enroll request

You can see the metrics of crowdsec at https://app.crowdsec.net/, for this purpose you need to create a login for a single user or an organization in the website, then in the top right menu click in `enroll an instance` and retrieve the keys, then enroll your container and restart it.

    runagent -m crowdsec1 cscli console enroll <key>
    systemctl restart crowdsec1

you can force the enrollment with another key

    runagent -m crowdsec1 cscli console enroll --overwrite <key>
    systemctl restart crowdsec1

Once done you need to accept inside the website the `Instance enroll request`

## Ban analytics in Grafana

When the Metrics and Loki modules are installed, the `CrowdSec Bans` dashboard shows where local bans come from: a world map per country, bans over time, top countries, top providers (AS number), scenarios, ban durations and the IPs banned most often. Click an IP to show only its bans. The `CrowdSec` variable switches between all instances of the cluster and a single one.

The dashboard reads the line CrowdSec already logs for each ban, so history goes as far back as the cluster log retention (365 days by default). Nothing new is written:

    (localhost/crowdsec) crowdsecurity/ssh-bf by ip 198.51.100.7 (FR/16276) : 4h ban on Ip 198.51.100.7

Only bans decided by the local agent are counted. Bans from the community blocklist, the console, Threat Shield and `cscli decisions add` are left out. The banned IP address stays in Loki for the whole retention period, and anyone with Grafana access can read it.

## Uninstall

To uninstall the instance:

    remove-module --no-preserve crowdsec1

## Inspect active bans (nftables)

Since version 1.0.6 the firewall bouncer runs in a privileged container with
`--network=host` and writes host **nftables** sets — one set per decision
origin, split by IP family (table `crowdsec` for IPv4, `crowdsec6` for IPv6).
Run these on the host as root:

    # list every crowdsec set (names + element counts)
    nft list sets table ip crowdsec
    nft list sets table ip6 crowdsec6

    # dump the community (CAPI) blocklist contents
    nft list set ip crowdsec crowdsec-blacklists-CAPI
    nft list set ip6 crowdsec6 crowdsec6-blacklists-CAPI

Sets follow the pattern `crowdsec-blacklists-<ORIGIN>` / `crowdsec6-blacklists-<ORIGIN>`
(e.g. `CAPI` for the community blocklist, `cscli` for manual bans, `crowdsec`
for local scenario decisions). Each element carries a `timeout`/`expires` value
matching the decision duration.

Disabling the Central API or the community blocklist purges the CAPI decisions
(`cscli decisions delete --all --origin CAPI`) and flushes the matching
`*-blacklists-CAPI` sets immediately, so bans clear without waiting for the
bouncer to resync.

## Uninstall the old crowdsec binary bouncer

Previous to the version 1.0.6 the bouncer was installed on the host following a repository method, after this version the bouncer is shipped in a full container.
With the upgrade the service `crowdsec-firewall-bouncer` has been stopped but not removed from the host. For a full cleaning you can

- remove firewalld permanent sets:

      firewall-cmd --permanent --delete-ipset=crowdsec-blacklists
      firewall-cmd --permanent --delete-ipset=crowdsec6-blacklists

- remove the bouncer on rocky linux

      dnf remove -y crowdsec-firewall-bouncer-iptables
      rm -rvf /etc/yum.repos.d/crowdsec_crowdsec.repo /etc/crowdsec /usr/local/sbin/cscli

- remove the bouncer on debian

      apt-get -y remove crowdsec-firewall-bouncer-iptables
      rm -rvf /etc/apt/sources.list.d/crowdsec_crowdsec.list /etc/crowdsec /usr/local/sbin/cscli


## Running tests locally

This module uses the NS8 standard testing infrastructure. For instructions on how to run the test suite locally, refer to the [Running tests locally](https://github.com/NethServer/ns8-github-actions/blob/v1/README.md#running-tests-locally) section of the ns8-github-actions repository.

## UI translation

Translated with [Weblate](https://hosted.weblate.org/projects/ns8/).

To setup the translation process:

- add [GitHub Weblate app](https://docs.weblate.org/en/latest/admin/continuous.html#github-setup) to your repository
- add your repository to [hosted.weblate.org](https://hosted.weblate.org) or ask a NethServer developer to add it to ns8 Weblate project
