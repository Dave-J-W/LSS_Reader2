# Three lanes, one session each

**Date:** 2026-12-03. **Who:** the owner, asked by main man. **How known:** the owner's answers in a menu.

The owner: "I want to keep assigned lanes to 3, including you." Of main man's three proposals the owner took
the third (core / window / fitting): "I'll take your number 3, but I'll note that all three lanes have private
data access. Also gidder can be more general purpose." On sessions per lane: "Exactly one session per lane".

| Lane | Session | What |
|---|---|---|
| `lane:main-man` | main man | orchestration, reviews, merges, privacy audit; core reduction and export; the PILATUS package (#394: #388–#393 from the Detectors session); CI and tests; releases; owner questions (questor's #284, #285, #308) |
| `lane:gui` | GUI manager | the window, workflows, drawing speed (#415), the manual (#310, from Manual writing), #379's window side |
| `lane:local-data` | gidder | fitting (MCA and XRF line fits, fitbench), GID (#315, #401), escape gate (#396), private-data studies, speed (#410–#414, #416), and general-purpose work |

**Later the same day** (owner): "Perf session won't be assigned work but I will have them jump in and take
unclaimed tasks, how does that sound? If you become questor then put more perf stuff on gidder"; "The detector
guy is in the middle of some PRs but I'll let them know to stop after they wrap up". So:
- the perf session is a floater with no lane: it takes only tasks that are not `claimed`, claims each before
  starting, and comes in by pull request (AGENTS.md "Sessions and coordination");
- the speed issues (#410–#414, #416) moved from main man to gidder (`lane:local-data`);
- the Detectors session finishes what it has in hand, then hands over on #394.

Retired with their labels: questor, Manual writing, tools man (the perf label too, its session now a floater); the Detectors session handed its PILATUS
work to main man after #387. All ten unlabelled tasks were placed in a lane on 2026-12-03. Main man still stays
off MCA/XRF line-fit methods (owner, 2026-12-02).
