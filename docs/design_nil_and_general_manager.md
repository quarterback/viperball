# NIL and the General Manager: a design study

Design only. Nothing in the repo was changed. Line numbers are from the current main checkout.

## 1. What Viperball's NIL does today

`engine/nil_system.py` gives each team a yearly budget (market tier range times a prestige multiplier, plus $20k per win over five, plus $300k for a title, plus or minus 10 percent noise). `auto_allocate` splits it 50/30/20 into recruiting, portal and retention pools. `NILDeal` records spending. `assess_retention_risks` flags players likely to leave and suggests an amount.

Where it is wired:

* `engine/dynasty.py:1595` builds a program for every team each offseason, adds buy game bonuses (1627), and stores only a summary in `nil_history` (saved in `engine/db.py:1354`).
* Recruiting: `recruiting.py:1372` scores an offer as a share of the largest offer in the class, weighted by `prefers_nil`, which is drawn at 0.01 to 0.08 (`recruiting.py:1100`). Prestige weights run 0.2 to 0.6, so money barely matters.
* Portal: `transfer_portal.py:315` scores money the same way; `auto_portal_offers` (1089) gives CPU teams fixed shares of the portal pool.
* Stats site: only the My Team builder pages show it (`stats_site/router.py:8480`, `8589`, the portal bid page), plus the offseason NIL phase (1528).

Gaps:

1. Market tier is always "medium". The loop meant to find a team's state never sets it (`dynasty.py:1599`, same pattern at `api/main.py:3350`).
2. Retention money does nothing. A "lock" appends to `retained_players` (`router.py:8685`) and nothing reads it. `populate_portal` already takes a `retention_bonus` (`transfer_portal.py:389`, 473) but NIL never feeds it.
3. Every deal is one year. The program is rebuilt from scratch each offseason, so no commitments carry over and there is nothing like cap space.
4. Overspend warnings have no consequence.
5. Players have no market value of their own. Money is only a tiebreak in decisions.
6. The DraftyQueenz NIL top up exists (`draftyqueenz.py:100`) but is switched off ("DQ decoupled", `api/main.py:3336`).
7. No league view: you cannot see who spends, who gets paid, or why a recruit chose a school.

## 2. Ideas worth taking

**Tennis** (`tennis-team-manager/app/`)

* Budget bands by tier with a per world jitter that holds steady, and only the top tier redrawing each year (`recruit_economy.py:158`, `program_budget`). Gives each program a stable financial identity.
* Floors: a program must be funded past a level to attract a tier at all (`_TIER_FLOOR`, line 46), plus a steep cost curve. This is what makes elite talent cluster without hard rules.
* `scout_intel.py:403` `scholarship_watch`: players outplaying funded teammates. Becomes a "pay watch".
* `scout_intel.py:455` `playing_time_watch`: buried players and where they would start. Becomes portal intel and a retention warning.
* Fall portal as a proposal slate: the sim proposes moves, the user can redirect or add, then commits; cascades are rederived (`world.py:2639` to 2801).
* Its own AAR left a hook "if a future NIL layer ever wants money" (`docs/AAR-scholarship-economy-and-program-cities.md:103`).

**Baseball** (`hybrid-baseball/o27v2/`)

* `economy.py`: league knobs stored per season (`budget_per_team`, `demand_scale`, `bid_aggression`), a convex asking price curve (`player_ask`, line 199) and a hard `max_bid` from remaining budget. Exactly the tuning surface NIL needs.
* `front_office.py`: persistent front office personas (contend, win now, balanced, develop, rebuild) with an aggression scalar and a yearly drift by record. A ready model for AI GMs.
* `college.py:240` `sign_to_pro`: a clear handoff moment from college to pro.
* `web/fantasy/wallet.py`: lifetime earnings drive a status ladder that never drops. Useful for GM reputation.

**Viperball pro league** (`engine/wvl_owner.py`)

* Revenue split into tickets, broadcast, sponsorship, merchandise, with a fanbase that grows on wins and marketing (`compute_fanbase_update`, line 510). Good shape for booster money.
* `TeamPresident` already has a `budget_mgmt` rating and archetypes (line 91). That is a GM in all but name.
* Free agency pays in salary tiers 1 to 5 against budgets of 1 to 20 (`wvl_free_agency.py:35`, 244). Too coarse to link to college money yet.

## 3. Proposed design

### The general manager

Staff today is four core roles (HC, OC, DC, STC, `coach_roles.py:9`) plus six position coaches. The GM is a new front office seat, not a coaching role. It should be its own small card, not a `CoachCard` with a new role, so it never enters the teaching loops in `dev_stock.py` or the coaching match by accident.

Ratings, 25 to 95 like coaches:

* **Budgeting**: how close spending lands to plan; how much overspend leaks into next year.
* **Negotiation**: the discount off asking price, and the share of contested targets won at equal money.
* **Booster relations**: how much of the booster pool shows up each year, and how fast it recovers after a bad season.
* **Evaluation**: how accurate the GM's price is. Ties into the existing scouting fog (`engine/scouting.py`): a weak evaluator pays for the estimate, not the truth.
* Hidden **ambition**, reusing the coach career ambition idea (`coach_career.py:17`).

### Where the money comes from

Each team's yearly pool is the sum of:

* **Collective base**: a tier band by prestige with a fixed per world jitter, tennis style.
* **Boosters**: last season's results times the GM's booster relations, with a one year lag. This is where good years and bad years swing.
* **Local market**: the existing tier table, once the state lookup is fixed.
* **Team success**: the current win and title bonuses, buy game bonus kept.
* **Player profile**: outside endorsements paid to a player by third parties, from stats, awards, hometown and position. This money never comes out of the team pool. It raises what the player expects and how content he is.

Commitments carry over. A two year deal for a portal player shows as committed money next year, which is the cap space idea from baseball. Asking prices follow a convex curve on overall and stars with a league `demand_scale` knob.

### Coach wants, GM money

Each offseason the head coach builds a want list for recruits, portal targets and players to keep, ranked by fit using what already exists (`program_policy.py` `recruit_preference`, `portal_preference`, `roster_horizon`). The GM prices every name and decides what gets funded. They disagree when:

* The GM's evaluation sets a lower value than the coach's (fog cuts both ways).
* The budget runs out before the list does.
* A GM persona prefers depth or young players over a win now list.

Each declined top three want is logged. Enough of them lower the head coach's satisfaction, which raises the chance he enters the coaching portal. Overspending GMs lose booster trust and get fired. That tension is the point of the system, and none of it touches a game.

### How the user plays

* **As head coach** (default): you send the want list; the AI GM answers. You get a few "push" requests a year to force a deal through, at a cost in GM goodwill.
* **As GM**: the AI coach sends the list; you set offers and allocations. This is the current builder screen, made honest.
* **Both**: you do everything, as today.

### AI teams

Each AI GM gets a baseball style persona with drift by record. The persona sets the pool split (replacing the flat 50/30/20), how many targets to chase and how far to stretch. `auto_portal_offers` and recruiting budgets read the persona.

### Hiring, firing and careers

GMs get their own small market each offseason. Vacancies come from firing (overspend, booster collapse, a head coach demanding a change), contract ends and poaching. Matching can reuse the stable matching in `coaching_portal.py` (`run_coaching_match`, line 783) with a separate vacancy list. Reputation and a career log follow `coach_career.py` (`record_season`, `reputation`). Former coaches with high recruiting can move to GM. Status grows with lifetime value delivered, as in the baseball wallet.

### Strength and conditioning coach

There is a natural fit. In `dev_stock.py` the "physical" category (power, stamina, pass rush strength) is taught by the HC at 0.4, the DC at 0.4 and the line coaches at 0.8 (`PORTFOLIO`, line 96). Backs and coverage players get little physical teaching. An S&C coach with a portfolio of about physical 1.0 and movement 0.4, reaching every player, fills that hole. Because `OVERLAP` is 1.0, 0.25, 0.10, 0.05, he adds little for linemen and a lot for skill players. Unlike NIL this changes ratings, so it does reach the field. Treat it as its own feature with its own switch and its own calibration run in `scripts/dev_stock_replay.py`. It fits better in the coaching staff than with the GM.

### Retention, portal, roster balance, chemistry

* Retention deals feed the existing `retention_bonus` in `populate_portal`, capped (the portal already floors it at 0.3 of the base chance).
* Pay watch and playing time watch make flight risk visible before the portal opens.
* Roster balance: no player may take more than about 20 percent of the pool, and positions price differently so money does not all go to Vipers.
* Chemistry: `engine/chemistry.py` feeds `game_rhythm` in the game engine. So NIL must not write to chemistry attributes. Pay gaps can show as a locker room note only. If the owner later wants envy to matter, that is a separate switch.

### What the stats site shows

* Team page: a money panel (sources, committed, free, top deals) and a GM card on the staff page.
* Player page: current deal and years left, outside endorsement value.
* League: NIL leaders, biggest deals, booster trend by program.
* My Team: a front office desk with the want list and the GM's answer for each name, pay watch, portal watch.
* Recruit and portal pages: why the player chose a school, with the money share shown.

## 4. Keeping it from breaking the game

* **Switch, off by default**, like `dev_stock.ENABLED`. Off means today's code paths run unchanged.
* **No game sim effect**. NIL reads results, never writes ratings, chemistry, injuries or play calls.
* **Caps**: the money term in recruit and portal scores stays inside a fixed band; per player share caps; overspend capped at 10 percent and charged to next year.
* **Own rng streams** seeded from team, year and GM id, so the season's main rng does not move. Same rule `dev_stock.py` follows.
* **Save compatibility**: new fields default to empty and load with `.get`; an old save gets a generated GM and an empty ledger, the way `dev_stock` handles a player with no ledger.
* **Calibration plan**: a replay script running 20 to 30 dynasty seasons with the switch off and on, same seeds. Measure stars by prestige band, portal volume, title spread among the top 10 programs, top 25 turnover and recruiting class rank versus prestige. On should move these a little, not reshape them. Write targets before tuning.
* **Fixes to today's code** (market tier, retention wiring) change existing behavior, so they also sit behind the switch until the owner agrees.

## 5. Phased build plan

| Phase | Work | Rough size |
|---|---|---|
| 0 | Switch; fix market tier lookup; wire retention into the portal; NIL panels on the stats site | Small, 1 to 2 days |
| 1 | Money sources, multi year ledger, asking curve, league knobs, calibration script | Medium, about a week |
| 2 | GM card and ratings, AI personas, want list versus money, the three user modes | Large, 1 to 2 weeks |
| 3 | GM market, firing rules, careers and reputation | Medium, about a week |
| 4 | Player profile endorsements, pay watch, portal watch pages | Medium, about a week |
| 5 | Strength and conditioning coach in `dev_stock` (separate switch) | Medium, plus dev calibration |
| 6 | Pro bridge: college earnings shape WVL asking salary; Club president and GM share a rating model | Small to medium, after the pro economy matures |

Each phase gets an AAR in `docs/` and a README rules update when it ships.

## 6. Open questions for the owner

1. Should money ever reach the field (pay gap envy in chemistry), or stay off it for good?
2. Real dollars or an abstract unit like tennis scholarship equivalencies?
3. Is the GM hired and fired by an athletic director we never see, or by the head coach?
4. When you play as head coach, how much say should you have over the GM's money?
5. Should the S&C coach also lower injury rates, or only teach the physical category?
6. Is there a compliance side (penalties, tampering), or none?
7. Should college NIL earnings follow a player into the WVL, and should the pro President and the college GM become one shared card type?
8. Should DraftyQueenz donations come back as a booster source?
