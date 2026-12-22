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
2. Attach the competition dataset and the public Gemma checkpoint. Leave internet disabled. Use the GPU accelerator.
3. Save & Run All. The interactive run writes a placeholder `submission.parquet`. That file is not the score.
4. After that version finishes, submit that version. The competition reruns the notebook. The last cell calls `GGAInferenceServer().run()` with no condition. One `Agent` plays all 32 games. A decision that throws becomes `skip`.

Attach the checkpoint as a Kaggle model or dataset whose files include `model.safetensors`. The directory name must contain both `gemma-4-31b` and `w4a16`. The public weights are [google/gemma-4-31b-it-qat-w4a16-ct](https://huggingface.co/google/gemma-4-31b-it-qat-w4a16-ct) (Apache 2.0, about 22 GB). A public Kaggle copy is `thomasplocher/gemma-4-31b-w4a16-ct-mirror`. Do not commit the weights. The notebook finds them under `/kaggle/input` and loads them with internet off.

The competition dataset is Competition Data. Do not commit `gga/`, `assets/`, `kit/`, `kaggle_evaluation/`, or the model weights. The notebook installs `compressed-tensors` from `kit/wheels` with `--no-index`.

`Agent.__init__` returns immediately and loads Gemma 4 31B IT QAT W4A16 on a background thread, dequantized to bfloat16, on CUDA. The inference server can start listening without waiting for that load. If Gemma is slow, missing, or fails, `step` uses the brief-and-pixel policy and the server still serves. A load exception is caught and does not stop the server. Once the coach is ready, a background thread reads the latest frame and the brief and returns one JSON action. `step` never waits for that generate. Fresh advice becomes a `sequence` with `duration_ms` 0, or a click or move. Later decisions return `skip` while that hold is current. The next fresh reply replaces the hold. Advice more than four seconds old is dropped and does not replace a current hold. Advice from the previous game is dropped and the brief-and-pixel actor re-issues the keys it wants. Actor holding is cleared when a coach hold takes over and when it ends, so the actor does not skip on a stale hold after the coach releases the keys. The coach does not name games.

The scored design is the competition RTX Pro 6000. Dequantized 31B weights need far more than 12 GB, so a GPU under 40 GB does not load Gemma. A missing checkpoint also keeps the brief-and-pixel policy. A local GTX 3060 run is an experiment, not the scored path.

The earlier NitroGen adapter is still in `kaggle/nitrogen/`. The scored notebook does not load it.

```bash
python3 -m unittest test_policy.py
```

Run that from `kaggle/`. The tests import `agent` and `policy` as the notebook does, from the same directory.
