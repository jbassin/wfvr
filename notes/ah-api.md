# Forever auction house API (researched 2026-11-23)

Blizzard has not announced or documented it. Community developers found it working from about 2026-11-06.
Nothing below has been tested from here yet: it needs a Battle.net developer client (develop.battle.net, client ID and secret).

- Auth: Battle.net OAuth client credentials (game data). Tokens last ~24h.
- Namespaces: `dynamic-forever-{region}` (auctions), `static-forever-{region}` (items etc.), `profile-forever-{region}` (characters).
  Region `us` for me (Config.wtf `portal "US"`). All the worked examples are EU; the US namespace is reported but nobody posted results for it.
- Forever has rulesets, not realms: 1 PvP, 2 Normal, 3 Roleplay, 15 RP-PvP. `/data/wow/realm/index` and `/data/wow/connected-realm/*` return 404.
- Endpoints (host `{region}.api.blizzard.com`):
  - `/data/wow/ruleset/index`
  - House list: `/data/wow/ruleset/{id}/auctions/` (trailing slash; one report uses `/auctions/index`; bare `/auctions` is 404)
  - `/data/wow/ruleset/{id}/auctions/{houseId}`: `id, item{id, context, bonus_lists, modifiers}, buyout, bid?, quantity, time_left`
  - `/data/wow/ruleset/{id}/auctions/{houseId}/commodities`: `unit_price` instead of buyout
- Houses 110-121, 123-125: five each of Alliance, Horde and Blackwater (neutral). Which house group belongs to which ruleset is unknown.
  Every ruleset ID returns the same 15 houses, so the ruleset in the path doesn't pick the market.
  Some houses (112/115/118) are empty, with no `auctions` key. Busy houses hold 50-68k auctions (~9 MB per response).
- Known gap: ~43% of listed item IDs return 404 from `/data/wow/item/{id}` in `static-forever`, so names and stats have to come from elsewhere (`tools/tooltip.py`, QuestieDB).
- Update frequency isn't documented. forever-prices polls hourly and skips the snapshot when `Last-Modified` hasn't changed.

Sources:
- https://us.forums.blizzard.com/en/blizzard/t/wow-forever-api-what-works-so-far-plus-a-ts-client/60334 (2026-11-05/06; TS client https://github.com/Pinta365/blizzard_api)
- https://github.com/mkborik-cloud/forever-prices (EU only, hourly, `cloud/fetch_all.py`)
- https://github.com/jkc-be/goldbook/issues/67 (namespace and route tests, 2026-10-28 to 11-06)
- https://github.com/michaelwhelehan/forever-build-coach/pull/10 (2026-11-10)
