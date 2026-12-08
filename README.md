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
2. Attach the competition dataset and the public NitroGen checkpoint. The checkpoint file is `ng.pt` from [nvidia/NitroGen](https://huggingface.co/nvidia/NitroGen) (about 1.9 GB). Leave internet disabled. Use the GPU accelerator.
3. Save & Run All. The last cell starts `GGAInferenceServer`.
4. Submit that version. One `Agent` plays all 32 games. A decision that throws becomes `skip`.

The competition dataset is Competition Data. Do not commit `gga/`, `assets/`, `kit/`, `kaggle_evaluation/`, or `ng.pt`.

When `ng.pt` is on the machine and CUDA is available, `Agent.step` runs the public 493M NitroGen checkpoint on the current JPEG. NitroGen predicts 18 gamepad frames (300 ms). Those frames become one `sequence`, and the next decisions return `skip` until that chunk has played. It does not name games. The vision tower is built from a vendored config, so startup does not download weights. Loading the checkpoint is a few seconds plus the disk read, inside the 15 minute limit. A decision is one flow-matching pass (16 steps), inside the 90 second limit.

The checkpoint is fp32 and about 2 GB. It fits the competition RTX Pro 6000, and it also fits a 12 GB card, so the scored path is the full checkpoint. There is no smaller scored model. A machine without CUDA keeps the brief-and-pixel policy. Set `NITROGEN_ALLOW_CPU=1` only for a local CPU experiment; that run is not the leaderboard.

NitroGen's code in `kaggle/nitrogen/` and its weights stay under the NVIDIA non-commercial research license (`kaggle/nitrogen/LICENSE`). This repository does not relicense them. Using them to chase a prize may be outside that grant. The adapter around them is the rest of `kaggle/`.

If the checkpoint, CUDA, or the vision stack is missing, `step` falls back to the brief and a coarse read of the screen. That fallback holds the keys the brief names as a `sequence`, and returns `skip` while the same hold should keep running.

```bash
python3 -m unittest test_policy.py
```

Run that from `kaggle/`. The tests import `agent` and `policy` as the notebook does, from the same directory.
