import ast
import json
import pathlib
import unittest

from agent import plan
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
        self.assertIn((ROOT / "policy.py").read_text(), written)
        self.assertIn((ROOT / "agent.py").read_text(), written)
        joined = "\n".join(sources)
        self.assertIn("GGAInferenceServer().run()", joined)
        self.assertNotIn("run_local_gateway", joined)

    def test_sources_do_not_name_the_sample_games(self):
        banned = ("asteroid_capitalist", "blarglike", "cavebots", "off_line", "Asteroid Capitalist", "Off Line")
        text = "\n".join((ROOT / name).read_text() for name in ("policy.py", "agent.py"))
        for name in banned:
            self.assertNotIn(name, text)


if __name__ == "__main__":
    unittest.main()
