"""The project's own web addresses on Vercel, and the DNS records each one still needs. Stdlib only.

    python scripts/vercel_domains.py                                  # each address, and whether its DNS is right
    python scripts/vercel_domains.py add fichua.co                    # add an address to the project
    python scripts/vercel_domains.py add www.fichua.co --to fichua.co # add one that sends visitors on (308)

Reads VERCEL_TOKEN from .env (never printed). Adding an address changes nothing for the others:
fichuapilot.vercel.app keeps working. The DNS records themselves are set where each domain is registered.
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

from vercel_status import PROJECT, TOKEN, team_id


def api(method: str, path: str, body: dict | None = None):
    req = urllib.request.Request("https://api.vercel.com" + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        sys.exit(f"Vercel API error {e.code}: {e.read()[:400]!r}")


def records(domain: dict, team: str) -> tuple[bool, list[str]]:
    """(whether Vercel already sees the DNS right, the records to set where the domain is registered)"""
    name, apex = domain["name"], domain.get("apexName", domain["name"])
    config = api("GET", f"/v6/domains/{name}/config?teamId={team}")
    wanted = []
    for step in domain.get("verification") or []:   # only when another Vercel account claimed the domain first
        wanted.append(f"{step['type']:<6} {step['domain']:<28} {step['value']}")
    if name == apex:
        ips = next((r["value"] for r in sorted(config.get("recommendedIPv4") or [], key=lambda r: r["rank"])),
                   ["76.76.21.21"])
        wanted += [f"{'A':<6} {'@ (' + name + ')':<28} {ip}" for ip in ips]
    else:
        cname = next((r["value"] for r in sorted(config.get("recommendedCNAME") or [], key=lambda r: r["rank"])),
                     "cname.vercel-dns.com.")
        wanted.append(f"{'CNAME':<6} {name[: -len(apex) - 1] + ' (' + name + ')':<28} {cname}")
    return not config.get("misconfigured", True), wanted


def main() -> int:
    team = team_id()
    args = sys.argv[1:]
    if args[:1] == ["add"]:
        body = {"name": args[1]}
        if "--to" in args:
            body |= {"redirect": args[args.index("--to") + 1], "redirectStatusCode": 308}
        added = api("POST", f"/v10/projects/{PROJECT}/domains?teamId={team}", body)
        print(f"added {added['name']}" + (f" -> {added['redirect']}" if added.get("redirect") else ""))
    for d in api("GET", f"/v9/projects/{PROJECT}/domains?teamId={team}")["domains"]:
        if d["name"].endswith(".vercel.app"):
            print(f"{d['name']}: Vercel's own address, nothing to set")
            continue
        ok, wanted = records(d, team)
        where = f" (sends visitors on to {d['redirect']})" if d.get("redirect") else ""
        print(f"{d['name']}{where}: {'DNS is right' if ok else 'waiting for DNS'}"
              + ("" if d.get("verified", True) else ", and Vercel needs the TXT record below to confirm ownership"))
        if not ok or not d.get("verified", True):
            for line in wanted:
                print("    " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
