# Decision bench

Unscored timing analog for the public [Generalist Gaming Agent](https://www.kaggle.com/competitions/generalist-gaming-agent) clock. It is not a competition entry, not a leaderboard score, and not the 32 official games.

The game clock steps at 20 frames per second. A reply can change the keys only at the next decision point, every 4 frames (200 ms). Until that point the previous key sequence keeps running. The planner is on a slower clock: its reply is ready after a delay, then waits for the decision point. `skip` leaves the running sequence alone.

## Run

```bash
npm install
npm test
npm run dev
```

The dev server listens on `0.0.0.0:4731`.

Play the four original games yourself, or watch Latch and Snapshot. Latch reads the pixels, keeps the reflex sequence in mind, and aims at the frame when its reply will latch. Snapshot aims at the frame it already saw. At an 8-frame planner delay, Latch scores higher on every game in `npm test`.

## What this is not

The scored path is a Kaggle notebook that writes `/kaggle/working/agent.py` (`Agent.step`) and ends by running `GGAInferenceServer`. Internet is disabled there. One agent instance plays all 32 official games. Startup, including a localhost model server, must fit in 15 minutes. Each decision must return within 90 seconds. This repository does none of that.

Left out on purpose:

- No Kaggle notebook, `agent.py`, or inference server. Local runs are unscored.
- No competition data and no official sample games. Those files are competition data and are not redistributed here.
- No labels of the official games, including the four sample games on the public leaderboard.
- No cloud model call. The pixel policies run locally on the CPU.
- Nothing here is sized for a GTX 3060. The competition GPU is an RTX Pro 6000.

The four games (Kiln Line, Beacon Drift, Slit Current, Cinder Orchard) are original pixel toys for the analog. They are not a submission.
