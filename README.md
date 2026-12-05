# Generalist Gaming Agent

Two separate things live here. The decision bench is an unscored timing analog. `kaggle/submit.ipynb` is the notebook you can submit to the [Kaggle competition](https://www.kaggle.com/competitions/generalist-gaming-agent). Neither is a leaderboard score, and this repo does not contain the competition dataset.

## Decision bench

Unscored analog of the public clock. It is not a competition entry and not the 32 official games.

The game clock steps at 20 frames per second. A reply can change the keys only at the next decision point, every 4 frames (200 ms). Until that point the previous key sequence keeps running. The planner is on a slower clock: its reply is ready after a delay, then waits for the decision point. `skip` leaves the running sequence alone.

```bash
npm install
npm test
npm run dev
```

The dev server listens on `0.0.0.0:4731`.

Play the four original games yourself, or watch Latch and Snapshot. Latch reads the pixels, keeps the reflex sequence in mind, and aims at the frame when its reply will latch. Snapshot aims at the frame it already saw. At an 8-frame planner delay, Latch scores higher on every game in `npm test`.

The four games (Kiln Line, Beacon Drift, Slit Current, Cinder Orchard) are original pixel toys for the analog. They are not a submission.

## Submit

1. Open `kaggle/submit.ipynb` in the competition, or upload it as a new notebook.
2. Attach the competition dataset. Leave internet disabled.
3. Save & Run All. The last cell starts `GGAInferenceServer`.
4. Submit that version. One `Agent` plays all 32 games. A decision that throws becomes `skip`.

The dataset is Competition Data. Do not commit `gga/`, `assets/`, `kit/`, or `kaggle_evaluation/` to this repo.

`Agent.step` reads the brief and the current JPEG. It holds the keys the brief names, steered toward whatever is changing on screen, as a `sequence` with `duration_ms: 0` (hold until the next reply). The same hold returns `skip`, so the running keys are not cut off. It does not special-case any game.

No cloud model and no weight file. Startup is the dataset import plus writing `agent.py`, well under the 15 minute limit. Each decision is a pixel pass, well under 90 seconds. Nothing here is sized for a GTX 3060. The competition GPU is an RTX Pro 6000.

```bash
python3 -m unittest test_policy.py
```

Run that from `kaggle/`. The tests import `agent` and `policy` as the notebook does, from the same directory.
