#!/bin/sh
set -eu
api_base="${API_BASE:-/api}"
printf 'window.__CONFIG__ = { API_BASE: "%s" };\n' "$api_base" > /tmp/config.js
dns_resolver="$(awk '/^nameserver / { print $2; exit }' /etc/resolv.conf)"
test -n "$dns_resolver"
printf 'resolver %s valid=5s ipv6=off;\n' "$dns_resolver" > /tmp/resolver.conf
