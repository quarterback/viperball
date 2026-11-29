# AAR: faces built in code

## What was asked
Faces came from fixed PixelLab pools (500 player faces, a coach pool, a referee pool). Players repeated across teams and never wore their team's colors. Ron prototyped a generator on the design canvas; only its pictures were in hand. The job was to rebuild that style as code, give every player, coach and official a face that never changes for the same id, put players and coaches in their team's colors, and make the faces page describe the real thing.

## What changed
- **`stats_site/face_gen.py` is new.** It draws a 32 by 32 face in layers: hair behind the head, the head, hair on top, brows, eyes, nose, mouth, then the shirt, and a dark outline around it all. Parts: 13 skin tones, 9 hair colors, 3 head shapes, 4 kinds of eyes, 4 of brows, 5 mouths, and a face that looks left or right.
  - Players (women): 12 hairstyles (crop, long, braids, locs, bob, ponytail, bun, puffs, afro, cornrows, fringe, high ponytail), a headband in white or a team color or none, and eye black. The jersey is the first school color, with a collar and shoulder stripes in the second.
  - Coaches (women or men, from the coach card): a team polo or quarter zip, a headset, cap or visor or both, glasses, beards for men, and hair that grays with the card's age in five steps.
  - Officials: the striped shirt and the black cap. The card has no gender, so the first name decides it when the name lists know it; years on the job stand in for age.
- **Counts before team colors:** 5,391,360 player faces, 319,213,440 coach faces, 5,428,800 official faces. The faces page prints these from the code.
- **Same id, same face.** Every choice comes from a SHA 256 stream over the id. Only the colors come from the team, so a transfer keeps her face and changes her jersey.
- **No look alikes on a roster.** `roster_salts` walks a roster in id order. When a player would share skin, hair color, hairstyle and headband with a teammate, she draws again. The first one keeps her own face, so a transfer changes a face only on a clash.
- **Colors.** `_COLOR_HEX` in `router.py` gained the ten names the pro, WVL and other team files use (Claret, Copper, Forest Green, Ice Blue, Light Blue, Sand, Slate, Steel Gray, Teal, Turquoise). All 333 team files in every league now resolve. National teams get a kit pair from a new table in `face_gen.py`. Any other name, such as a high school, gets a fixed pair picked from the name.
- **Serving.** `/stats/face/{p|c|r}/{id}.png` draws the face and returns a PNG of about half a kilobyte. The URL carries the colors, the reroll and a version number, so it is cached for a year as immutable; the server keeps the last 8,192 in memory. PNG rather than inline SVG so every existing `<img src>` keeps working with no template changes.
- **Helpers.** `_face_url_for(id, team, roster)`, `_coach_face_url_for(id, gender, team, age)` and `_ref_face_url_for(id, first_name, years)` return the new URLs. Every caller passes its team: roster, player page, box score leaders and tape (through `_face_map`), coaches on the team page, coach page, game preview, referees, pro and international player pages, alumni and recruits.
- **Faces page.** Rebuilt from real faces: six teams of twelve players with clearly different colors, twelve head coaches and six officials, from the running season, or from the team files when none runs. The PixelLab "Grow the player pool" form is gone.

## Not done
- The pool PNG files in `static/faces`, `static/coach_faces` and `static/referees` are left for Ron to delete. No page shows them now. The `/sprites` admin page still counts them and still has its generate buttons, and `api/main.py` still has the pool endpoints; both go when the files go.
- `engine/face_generator.py`, `coach_face_generator.py` and `referee_generator.py` are no longer used by the site.

## Checked
- `tests/test_face_gen.py` is new: same id gives the same picture, team colors are on the jersey and only the shirt changes on a transfer, officials wear stripes, a 45 player roster has 45 different looks, hair grays with age, every team file resolves, and the route and helpers return cached PNGs.
- Screenshots on a 16 team league: the faces page, the Indiana roster, a player page, a coach page, a game page and the officials list.
