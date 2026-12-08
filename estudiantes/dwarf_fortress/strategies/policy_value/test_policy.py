import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "simulator"))
from dwarf_sim.config import make_config
from dwarf_sim.portable import PortableSimulator
from policy import ACTIONS, FEATURES, PolicyValuePolicy, build_model, encode, mask


class StudentTests(unittest.TestCase):
    def test_encoder_missing_and_mask(self):
        env = PortableSimulator(make_config("scarce_drinks", years=0.1))
        obs, _ = env.reset(seed=5)
        xs = encode(obs)
        self.assertEqual(len(xs), len(FEATURES))
        self.assertEqual(len(mask(obs)), len(ACTIONS))
        obs["inventory"]["by_type"] = None
        self.assertEqual(encode(obs)[-2], 1)
        self.assertEqual(mask(obs), [True, False, False, False, False])

    def test_model_save_load_and_execution(self):
        import torch
        torch.manual_seed(4)
        env = PortableSimulator(make_config("container_shortage", years=0.05))
        obs, _ = env.reset(seed=5)
        model = build_model(16)
        x = torch.tensor([encode(obs)])
        before = model(x)[0].detach().clone()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "model.pt"
            torch.save({"model": model.state_dict(), "features": FEATURES,
                        "actions": ACTIONS, "hidden": 16}, path)
            student = PolicyValuePolicy(path)
            self.assertTrue(torch.equal(before, student.model(x)[0]))
            action = student.act(obs)
            self.assertIn(action, ACTIONS)
            env.step(action)

    def test_finite_backward(self):
        import torch
        model = build_model(16)
        logits, value = model(torch.zeros((2, len(FEATURES))))
        loss = -torch.log_softmax(logits, dim=-1)[:, 0].mean() + (value - 0.5).square().mean()
        loss.backward()
        self.assertTrue(torch.isfinite(loss))


if __name__ == "__main__": unittest.main()
