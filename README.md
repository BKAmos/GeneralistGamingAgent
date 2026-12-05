# Generalist Gaming Agent

Scored entry shape for the [Kaggle competition](https://www.kaggle.com/competitions/generalist-gaming-agent). This is a notebook you submit on Kaggle. It is not a leaderboard score by itself, and it does not contain the competition dataset.

## Submit

1. Open `kaggle/submit.ipynb` in the competition, or upload it as a new notebook.
2. Attach the competition dataset. Leave internet disabled.
3. Save & Run All. The last cell starts `GGAInferenceServer`.
4. Submit that version. One `Agent` plays all 32 games. A decision that throws becomes `skip`.

The dataset is Competition Data. Do not commit `gga/`, `assets/`, `kit/`, or `kaggle_evaluation/` to this repo.

## What the agent does

`Agent.step` reads the brief and the current JPEG. It holds the keys the brief names, steered toward whatever is changing on screen, as a `sequence` with `duration_ms: 0` (hold until the next reply). The same hold returns `skip`, so the running keys are not cut off. It does not special-case any game.

No cloud model and no weight file. Startup is the dataset import plus writing `agent.py`, well under the 15 minute limit. Each decision is a pixel pass, well under 90 seconds.

```bash
python3 -m unittest kaggle/test_policy.py
```
