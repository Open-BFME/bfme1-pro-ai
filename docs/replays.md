# What top players do that this AI does not

From 243 ranked 1v1 replays of top-40 ladder players on Patch 2.22 (486 player-games), against this AI's first
release. A replay holds orders, not positions or health, so "went to" means "was ordered to".

| # | Top players | This AI (first release) | Status |
|---|---|---|---|
| 1 | **Heal and refill at a Well.** 94% of Gondor and 95% of Rohan players have one by minute 10 (median 4:50). They send units to it 10-13 times per 10 minutes, and 9 of 10 units sent there had fought in the last 90 s. A Well heals 4% a second and replaces a battalion's dead | Never built a Well. Hurt teams walked home and stayed crippled | done: `well` |
| 2 | **Raid economy plots all game.** About 6 visits per 10 minutes to the enemy's side plots, 2-3 battalions each, the first around minute 1 (Fords of Isen). At any moment they have units ordered to about 3 separate places | One main army; plots were only taken when free | done: `raids`, 6 visits per 10 minutes in 1v1 |
| 3 | **Evil builds sentry towers.** 5-6 by minute 10 in 93-97% of games | 0-2 | open. Losers build more of them than winners |
| 4 | **Economy and quality before bodies.** Gondor has 7 economy buildings by minute 10 (mostly Forges), one Stable, and 27% have a Barracks; it queues about 20 soldiers in 10 minutes and spends 65% of its money on research, upgrades and heroes in minutes 5-10 | 4 economy buildings, two Barracks and two Archer Ranges, many more and cheaper units | open |
| 5 | **Units chosen by the enemy's faction.** Gondor: Rangers and Archers against Mordor. Isengard: Berserkers against Mordor, Pikemen against Gondor and Rohan. Mordor: a Haradrim Palace in 55% of games. Isengard: a Warg Pit in 58% | Reacts to what the enemy has built, not to who he is | open |

## In team games

| Top players (25 ranked 2v2 replays) | This AI (first release) | Status |
|---|---|---|
| Good players put a Well and one or two hero statues together on an outpost, mostly nearer the ally than themselves. Found in 10 of 51 player-games, usually after minute 5 | Never. Outposts were not used | done: `outpost`, with a signal so that a Mordor or Isengard ally leaves the outpost to them |
| Winners' pushes overlap an ally's push 57% of the time, losers' 31% | Allies launch together; help for an attacked ally often comes late or not at all | help now comes more often (`defend`); bases do not survive better yet |

Smaller ones: hero statues (22-29% of Good games by minute 15), Rohirrim archers (45% by minute 15), moving a plot
from one building to another 2-3 times a game (usually after minute 12).
