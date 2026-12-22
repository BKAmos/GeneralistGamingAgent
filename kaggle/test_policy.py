import ast
import json
import pathlib
import time
import unittest

from agent import Agent, plan
from coach import Coach, parse_reply
from gamepad import BUTTON_ACTION_TOKENS, STEP_MS, chunk_to_choice
from nitrogen_runtime import Player
from policy import Memory, decide


ROOT = pathlib.Path(__file__).resolve().parent


def first(controls, description="Collect things.", salient=(20, 50), width=200, height=100, elapsed=5.0):
    return decide(controls, description, width, height, elapsed, salient, Memory())


class PolicyTest(unittest.TestCase):
    def test_brief_steers_toward_the_salient_pixel(self):
        left = first("Move with the arrow keys.", salient=(10, 50))
        right = first("Move with the arrow keys.", salient=(180, 50))
        self.assertEqual(left.tool, "sequence")
        self.assertIn("ArrowLeft", left.params["steps"][0]["keys"])
        self.assertIn("ArrowRight", right.params["steps"][0]["keys"])

    def test_same_hold_returns_skip(self):
        memory = Memory()
        kwargs = dict(
            controls="Move with the arrow keys.",
            description="Collect things.",
            width=200,
            height=100,
            salient=(10, 50),
            memory=memory,
        )
        first_choice = decide(elapsed_s=5, **kwargs)
        second = decide(elapsed_s=5.2, **kwargs)
        self.assertEqual(first_choice.tool, "sequence")
        self.assertEqual(second.tool, "skip")

    def test_a_new_game_does_not_keep_the_old_hold(self):
        memory = Memory()
        kwargs = dict(
            controls="Move with the arrow keys.",
            description="Collect things.",
            width=200,
            height=100,
            salient=(10, 50),
            memory=memory,
        )
        decide(elapsed_s=30, **kwargs)
        again = decide(elapsed_s=0.4, **kwargs)
        self.assertEqual(again.tool, "sequence")

    def test_descriptions_do_not_change_the_action(self):
        one = first("Arrow keys.", description="Collect the amber tiles.")
        two = first("Arrow keys.", description="Deliver the parcels.")
        self.assertEqual(one.tool, two.tool)
        self.assertEqual(one.params, two.params)

    def test_press_enter_only_when_the_brief_says_to_start_that_way(self):
        opening = first("Press Enter to start, then use the arrows.", elapsed=0.2, salient=(10, 50))
        self.assertEqual(opening.tool, "press_key")
        self.assertEqual(opening.params, {"key": "Enter"})

    def test_mouse_brief_clicks_the_salient_pixel(self):
        choice = first("Click the mouse.", salient=(12, 40), width=100, height=80)
        self.assertEqual(choice.tool, "click")
        self.assertEqual(choice.params, {"x": 12, "y": 40})

    def test_missing_observation_becomes_skip(self):
        choice = plan(object(), Memory(), tools=None)
        self.assertEqual(choice.tool, "skip")

    def test_sequence_falls_back_when_that_tool_is_absent(self):
        class Obs:
            info = {"controls": "Arrow keys.", "description": "Go.", "width": 200, "height": 100}
            elapsed_s = 0.2
            image = None

        choice = plan(Obs(), Memory(), tools=["press_key", "skip"])
        self.assertEqual(choice.tool, "press_key")
        self.assertEqual(choice.params["key"], "ArrowLeft")

    def test_notebook_embeds_the_same_sources_and_starts_the_server(self):
        notebook = json.loads((ROOT / "submit.ipynb").read_text())
        sources = ["".join(cell["source"]) for cell in notebook["cells"]]
        written = []
        for tree in (ast.parse(source) for source in sources if "write_text" in source):
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and getattr(node.func, "attr", None) == "write_text":
                    arg = node.args[0]
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        written.append(arg.value)
        for path in _shipped_files():
            self.assertIn(path.read_text(), written, path.name)
        code = "\n".join(source for source in sources if "GGAInferenceServer" in source or "write_text" in source)
        self.assertIn("GGAInferenceServer().run()", code)
        self.assertNotIn("run_local_gateway", code)
        self.assertNotIn("huggingface.co", code)
        self.assertIn("--no-index", code)
        self.assertIn("compressed-tensors", code)
        last = ast.parse(sources[-1])
        self.assertTrue(
            any(
                isinstance(stmt, ast.Expr)
                and isinstance(stmt.value, ast.Call)
                and getattr(stmt.value.func, "attr", None) == "run"
                for stmt in last.body
            )
        )
        self.assertFalse(any(isinstance(stmt, ast.If) for stmt in last.body))

    def test_sources_do_not_name_the_sample_games(self):
        banned = ("asteroid_capitalist", "blarglike", "cavebots", "off_line", "Asteroid Capitalist", "Off Line")
        names = ("policy.py", "agent.py", "gamepad.py", "nitrogen_runtime.py", "coach.py")
        text = "\n".join((ROOT / name).read_text() for name in names)
        for name in banned:
            self.assertNotIn(name, text)

    def test_stick_maps_onto_the_brief_arrows(self):
        right = chunk_to_choice(_row(), [[0.8, 0.0]], [[0.0, 0.0]], "Move with the arrow keys.", "Go.", 200, 100)
        up = chunk_to_choice(_row(), [[0.0, 0.8]], [[0.0, 0.0]], "Move with the arrow keys.", "Go.", 200, 100)
        self.assertEqual(right.params["steps"][0]["keys"], ["ArrowRight"])
        self.assertEqual(up.params["steps"][0]["keys"], ["ArrowUp"])

    def test_face_button_uses_the_brief_and_menu_buttons_do_not(self):
        south = _row()
        south[0][BUTTON_ACTION_TOKENS.index("SOUTH")] = 1
        pressed = chunk_to_choice(south, [[0.0, 0.0]], [[0.0, 0.0]], "Press Space.", "Go.", 200, 100)
        self.assertEqual(pressed.params["steps"][0]["keys"], ["Space"])
        start = _row()
        start[0][BUTTON_ACTION_TOKENS.index("START")] = 1
        menu = chunk_to_choice(start, [[0.0, 0.0]], [[0.0, 0.0]], "Press Space.", "Go.", 200, 100)
        self.assertEqual(menu.params["steps"][0]["keys"], [])

    def test_repeated_frames_become_one_held_step(self):
        choice = chunk_to_choice(_row(3), [[0.8, 0.0]] * 3, [[0.0, 0.0]] * 3, "Arrow keys.", "Go.", 200, 100)
        self.assertEqual(len(choice.params["steps"]), 1)
        self.assertEqual(choice.params["steps"][0]["duration_ms"], STEP_MS * 3)

    def test_a_running_chunk_returns_skip(self):
        class Session:
            def __init__(self):
                self.calls = 0

            def reset(self):
                pass

            def predict(self, frame):
                self.calls += 1
                return {"buttons": _row(), "j_left": [[0.8, 0.0]], "j_right": [[0.0, 0.0]]}

        player = Player(Session())
        memory = Memory()
        first = player.choose(_jpeg_obs(1.0), memory, None)
        second = player.choose(_jpeg_obs(1.1), memory, None)
        self.assertEqual(first.tool, "sequence")
        self.assertEqual(second.tool, "skip")
        self.assertEqual(player.session.calls, 1)

    def test_missing_checkpoint_keeps_the_pixel_policy(self):
        agent = Agent()
        self.assertIsNone(agent.coach)

    def test_init_does_not_wait_for_a_slow_coach(self):
        import coach

        def slow():
            time.sleep(2)
            return None

        original = coach.load_coach
        coach.load_coach = slow
        try:
            started = time.monotonic()
            agent = Agent()
            self.assertLess(time.monotonic() - started, 0.3)
            self.assertIsNone(agent.coach)
            choice = agent._choice(_jpeg_obs(1.0), None)
            self.assertIn(choice.tool, {"sequence", "press_key", "click", "skip"})
        finally:
            coach.load_coach = original

    def test_a_coach_load_failure_still_serves_the_pixel_policy(self):
        import coach

        def boom():
            raise RuntimeError("gemma failed")

        original = coach.load_coach
        coach.load_coach = boom
        try:
            agent = Agent()
            time.sleep(0.2)
            choice = agent._choice(_jpeg_obs(1.0), None)
            self.assertIsNone(agent.coach)
            self.assertIn(choice.tool, {"sequence", "press_key", "click", "skip"})
        finally:
            coach.load_coach = original

    def test_coach_coordinates_scale_from_the_999_grid(self):
        choice = parse_reply('{"tool":"click","params":{"x":999,"y":0}}', 200, 100)
        self.assertEqual(choice.params, {"x": 199, "y": 0})

    def test_fresh_coach_advice_is_held_then_skip_until_the_next_reply(self):
        calls = {"n": 0}

        def generate(job):
            calls["n"] += 1
            if calls["n"] == 1:
                return '{"tool":"sequence","params":{"steps":[{"keys":["ArrowLeft"],"buttons":[],"duration_ms":0}]}}'
            time.sleep(10)
            return '{"tool":"skip"}'

        coach = Coach(generate)
        first = coach.choose(_jpeg_obs(1.0), None)
        self.assertIsNone(first)
        advice = None
        applied_at = None
        for _ in range(50):
            time.sleep(0.02)
            applied_at = 1.2
            advice = coach.choose(_jpeg_obs(applied_at), None)
            if advice is not None and advice.tool == "sequence":
                break
        self.assertIsNotNone(advice)
        self.assertEqual(advice.tool, "sequence")
        self.assertEqual(advice.params["steps"][0]["keys"], ["ArrowLeft"])
        self.assertEqual(advice.params["steps"][0]["duration_ms"], 0)
        held = coach.choose(_jpeg_obs(applied_at + 0.2), None)
        self.assertEqual(held.tool, "skip")
        still_held = coach.choose(_jpeg_obs(applied_at + 1.25), None)
        self.assertEqual(still_held.tool, "skip")
        later = coach.choose(_jpeg_obs(applied_at + 2.0), None)
        self.assertEqual(later.tool, "skip")
        past_four = coach.choose(_jpeg_obs(applied_at + 4.2), None)
        self.assertEqual(past_four.tool, "skip")
        self.assertTrue(coach.holding)

    def test_next_fresh_coach_reply_replaces_the_hold(self):
        calls = {"n": 0}

        def generate(job):
            calls["n"] += 1
            if calls["n"] == 1:
                return '{"tool":"sequence","params":{"steps":[{"keys":["ArrowLeft"],"buttons":[],"duration_ms":0}]}}'
            if calls["n"] == 2:
                return '{"tool":"sequence","params":{"steps":[{"keys":["ArrowRight"],"buttons":[],"duration_ms":0}]}}'
            time.sleep(10)
            return '{"tool":"skip"}'

        coach = Coach(generate)
        coach.choose(_jpeg_obs(1.0), None)
        first = None
        for _ in range(50):
            time.sleep(0.02)
            first = coach.choose(_jpeg_obs(1.2), None)
            if first is not None and first.tool == "sequence":
                break
        self.assertEqual(first.params["steps"][0]["keys"], ["ArrowLeft"])
        held = coach.choose(_jpeg_obs(1.4), None)
        self.assertEqual(held.tool, "skip")
        replaced = None
        for _ in range(50):
            time.sleep(0.02)
            replaced = coach.choose(_jpeg_obs(1.6), None)
            if replaced is not None and replaced.tool == "sequence":
                break
        self.assertEqual(replaced.tool, "sequence")
        self.assertEqual(replaced.params["steps"][0]["keys"], ["ArrowRight"])
        self.assertEqual(replaced.params["steps"][0]["duration_ms"], 0)
        held_again = coach.choose(_jpeg_obs(1.8), None)
        self.assertEqual(held_again.tool, "skip")

    def test_actor_yields_while_the_coach_hold_is_current(self):
        calls = {"n": 0}

        def generate(job):
            calls["n"] += 1
            if calls["n"] == 1:
                return '{"tool":"press_key","params":{"key":"ArrowLeft"}}'
            time.sleep(10)
            return '{"tool":"skip"}'

        agent = Agent()
        agent.coach = Coach(generate)
        first = agent._choice(_jpeg_obs(1.0), None)
        self.assertIn(first.tool, {"sequence", "press_key", "click", "skip"})
        applied = None
        applied_at = 1.2
        for _ in range(50):
            time.sleep(0.02)
            applied = agent._choice(_jpeg_obs(applied_at), None)
            if applied.tool == "sequence" and applied.params["steps"][0]["keys"] == ["ArrowLeft"]:
                break
        self.assertEqual(applied.tool, "sequence")
        self.assertEqual(applied.params["steps"][0]["duration_ms"], 0)
        yielded = agent._choice(_jpeg_obs(applied_at + 0.2), None)
        self.assertEqual(yielded.tool, "skip")
        still_held = agent._choice(_jpeg_obs(applied_at + 1.25), None)
        self.assertEqual(still_held.tool, "skip")
        past_four = agent._choice(_jpeg_obs(applied_at + 4.2), None)
        self.assertEqual(past_four.tool, "skip")
        self.assertTrue(agent.coach.holding)

    def test_actor_keeps_yielding_after_four_seconds(self):
        calls = {"n": 0}

        def generate(job):
            calls["n"] += 1
            if calls["n"] == 1:
                return '{"tool":"sequence","params":{"steps":[{"keys":["ArrowRight"],"buttons":[],"duration_ms":0}]}}'
            time.sleep(10)
            return '{"tool":"skip"}'

        agent = Agent()
        time.sleep(0.2)
        agent.coach = None
        held = agent._choice(_left_blob_obs(0.4, 0), None)
        self.assertEqual(held.tool, "sequence")
        self.assertEqual(held.params["steps"][0]["keys"], ["ArrowLeft"])
        self.assertEqual(held.params["steps"][0]["duration_ms"], 0)
        skipped = agent._choice(_left_blob_obs(0.6, 1), None)
        self.assertEqual(skipped.tool, "skip")
        self.assertEqual(agent.memory.holding, ("ArrowLeft",))

        agent.coach = Coach(generate)
        applied = None
        applied_at = 1.2
        for step in range(50):
            time.sleep(0.02)
            applied = agent._choice(_left_blob_obs(applied_at, 2 + step), None)
            if (
                applied.tool == "sequence"
                and applied.params["steps"][0]["keys"] == ["ArrowRight"]
                and applied.params["steps"][0]["duration_ms"] == 0
            ):
                break
        self.assertEqual(applied.tool, "sequence")
        self.assertEqual(applied.params["steps"][0]["duration_ms"], 0)
        self.assertIsNone(agent.memory.holding)
        yielded = agent._choice(_left_blob_obs(applied_at + 0.2, 60), None)
        self.assertEqual(yielded.tool, "skip")
        still_held = agent._choice(_left_blob_obs(applied_at + 1.25, 61), None)
        self.assertEqual(still_held.tool, "skip")
        past_four = agent._choice(_left_blob_obs(applied_at + 4.2, 61), None)
        self.assertTrue(agent.coach.holding)
        self.assertEqual(past_four.tool, "skip")
        later = agent._choice(_left_blob_obs(applied_at + 8.0, 62), None)
        self.assertEqual(later.tool, "skip")
        self.assertTrue(agent.coach.holding)

    def test_actor_reissues_keys_when_the_coach_releases(self):
        calls = {"n": 0}

        def generate(job):
            calls["n"] += 1
            if calls["n"] == 1:
                return '{"tool":"sequence","params":{"steps":[{"keys":["ArrowRight"],"buttons":[],"duration_ms":0}]}}'
            time.sleep(10)
            return '{"tool":"skip"}'

        agent = Agent()
        time.sleep(0.2)
        agent.coach = None
        held = agent._choice(_left_blob_obs(0.4, 0), None)
        self.assertEqual(held.tool, "sequence")
        self.assertEqual(held.params["steps"][0]["keys"], ["ArrowLeft"])
        skipped = agent._choice(_left_blob_obs(0.6, 1), None)
        self.assertEqual(skipped.tool, "skip")
        self.assertEqual(agent.memory.holding, ("ArrowLeft",))

        agent.coach = Coach(generate)
        applied = None
        applied_at = 1.2
        for step in range(50):
            time.sleep(0.02)
            applied = agent._choice(_left_blob_obs(applied_at, 2 + step), None)
            if (
                applied.tool == "sequence"
                and applied.params["steps"][0]["keys"] == ["ArrowRight"]
                and applied.params["steps"][0]["duration_ms"] == 0
            ):
                break
        self.assertEqual(applied.tool, "sequence")
        self.assertIsNone(agent.memory.holding)
        yielded = agent._choice(_left_blob_obs(applied_at + 0.2, 60), None)
        self.assertEqual(yielded.tool, "skip")

        restarted = agent._choice(_left_blob_obs(0.2, 61), None)
        self.assertFalse(agent.coach.holding)
        self.assertEqual(restarted.tool, "sequence")
        self.assertEqual(restarted.params["steps"][0]["keys"], ["ArrowLeft"])
        self.assertEqual(restarted.params["steps"][0]["duration_ms"], 0)
        held_again = agent._choice(_left_blob_obs(0.4, 62), None)
        self.assertEqual(held_again.tool, "skip")

    def test_stale_coach_advice_is_dropped(self):
        def generate(job):
            time.sleep(0.05)
            return '{"tool":"press_key","params":{"key":"Space"}}'

        coach = Coach(generate)
        coach.choose(_jpeg_obs(1.0), None)
        time.sleep(0.2)
        late = coach.choose(_jpeg_obs(8.0), None)
        self.assertIsNone(late)
        self.assertFalse(coach.holding)

    def test_stale_later_reply_does_not_end_the_hold(self):
        calls = {"n": 0}

        def generate(job):
            calls["n"] += 1
            if calls["n"] == 1:
                return '{"tool":"sequence","params":{"steps":[{"keys":["ArrowLeft"],"buttons":[],"duration_ms":0}]}}'
            time.sleep(0.05)
            return '{"tool":"sequence","params":{"steps":[{"keys":["ArrowRight"],"buttons":[],"duration_ms":0}]}}'

        coach = Coach(generate)
        coach.choose(_jpeg_obs(1.0), None)
        applied = None
        for _ in range(50):
            time.sleep(0.02)
            applied = coach.choose(_jpeg_obs(1.2), None)
            if applied is not None and applied.tool == "sequence":
                break
        self.assertEqual(applied.params["steps"][0]["keys"], ["ArrowLeft"])
        held = coach.choose(_jpeg_obs(1.4), None)
        self.assertEqual(held.tool, "skip")
        time.sleep(0.2)
        late = coach.choose(_jpeg_obs(8.0), None)
        self.assertEqual(late.tool, "skip")
        self.assertTrue(coach.holding)

    def test_a_new_game_drops_coach_advice(self):
        calls = {"n": 0}

        def generate(job):
            calls["n"] += 1
            if calls["n"] == 1:
                return '{"tool":"sequence","params":{"steps":[{"keys":["ArrowRight"],"buttons":[],"duration_ms":0}]}}'
            time.sleep(10)
            return '{"tool":"skip"}'

        coach = Coach(generate)
        coach.choose(_jpeg_obs(4.0), None)
        applied = None
        for _ in range(50):
            time.sleep(0.02)
            applied = coach.choose(_jpeg_obs(4.2), None)
            if applied is not None and applied.tool == "sequence":
                break
        self.assertEqual(applied.tool, "sequence")
        self.assertEqual(applied.params["steps"][0]["duration_ms"], 0)
        held = coach.choose(_jpeg_obs(4.4), None)
        self.assertEqual(held.tool, "skip")
        restarted = coach.choose(_jpeg_obs(0.2), None)
        self.assertIsNone(restarted)
        self.assertFalse(coach.holding)

    def test_actor_does_not_wait_for_the_coach(self):
        def generate(job):
            time.sleep(1)
            return '{"tool":"skip"}'

        coach = Coach(generate)
        started = time.monotonic()
        choice = coach.choose(_jpeg_obs(1.0), None)
        self.assertIsNone(choice)
        self.assertLess(time.monotonic() - started, 0.3)


def _shipped_files():
    return [ROOT / name for name in ("policy.py", "agent.py", "coach.py")]


def _row(n=1):
    return [[0.0] * len(BUTTON_ACTION_TOKENS) for _ in range(n)]


def _jpeg_obs(elapsed):
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), (10, 20, 30)).save(buffer, format="JPEG")

    class Obs:
        info = {"controls": "Arrow keys.", "description": "Go.", "width": 200, "height": 100}
        image = buffer.getvalue()
        elapsed_s = elapsed

    return Obs()


def _left_blob_obs(elapsed, frame_index):
    import io

    from PIL import Image, ImageDraw

    image = Image.new("RGB", (200, 100), (8, 8, 8))
    draw = ImageDraw.Draw(image)
    x = 10 if frame_index % 2 == 0 else 40
    draw.rectangle([x, 40, x + 30, 70], fill=(255, 255, 0))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=95)

    class Obs:
        info = {
            "controls": "Move with the arrow keys.",
            "description": "Collect things.",
            "width": 200,
            "height": 100,
        }
        image = buffer.getvalue()
        elapsed_s = elapsed

    return Obs()


if __name__ == "__main__":
    unittest.main()
