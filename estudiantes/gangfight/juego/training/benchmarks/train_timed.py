"""Stop ML-Agents at a safe step boundary after a wall-clock learning budget."""
import json
import os
from pathlib import Path
import time

from mlagents.trainers.learn import main
from mlagents.trainers.trainer_controller import TrainerController
from mlagents.torch_utils import torch

torch.set_num_threads(int(os.environ.get('GF_TORCH_THREADS', '1')))
budget = float(os.environ['GF_TRAIN_SECONDS'])
if budget <= 0:
    raise ValueError('GF_TRAIN_SECONDS must be positive')
original_advance = TrainerController.advance
started = None
measurement = dict(requested_learning_seconds=budget)
initial_dir = os.environ.get('GF_INITIAL_CHECKPOINT_DIR')
save_seconds = float(os.environ.get('GF_CHECKPOINT_SECONDS', '0'))
next_save = save_seconds
initial_saved = set()
checkpoint_log = os.environ.get('GF_CHECKPOINT_LOG')
stop_at_step = int(os.environ.get('GF_STOP_AT_STEP', '0'))


def record_checkpoint(kind, elapsed, steps):
    if checkpoint_log:
        with Path(checkpoint_log).open('a') as stream:
            stream.write(json.dumps(dict(kind=kind, elapsed_seconds=elapsed, steps=steps)) + '\n')


def timed_advance(self, env_manager):
    global started, next_save
    now = time.perf_counter()
    if started is None:
        started = now
        measurement['started_unix_seconds'] = time.time()
    elapsed = now - started
    steps = {name: int(trainer.get_step) for name, trainer in self.trainers.items()}
    step_budget_reached = stop_at_step > 0 and steps and min(steps.values()) >= stop_at_step
    if elapsed >= budget or step_budget_reached:
        reason = 'step_budget' if step_budget_reached else 'wall_clock_budget'
        measurement.update(learning_seconds=elapsed, steps=steps, stop_reason=reason)
        record_checkpoint('final', elapsed, measurement['steps'])
        raise KeyboardInterrupt
    result = original_advance(self, env_manager)
    for name, trainer in self.trainers.items():
        if initial_dir and name not in initial_saved and trainer.policy is not None:
            folder = Path(initial_dir)
            folder.mkdir(parents=True, exist_ok=True)
            torch.save(dict(Policy=trainer.policy.actor.state_dict(), global_step=trainer.policy.global_step.state_dict()), folder / (name + '.pt'))
            initial_saved.add(name)
            record_checkpoint('initial', time.perf_counter() - started, {name: int(trainer.get_step)})
    if save_seconds > 0 and elapsed >= next_save:
        self._save_models()
        record_checkpoint('periodic', time.perf_counter() - started, {name: int(trainer.get_step) for name, trainer in self.trainers.items()})
        next_save += save_seconds
    if self.train_model and self.trainers and not any(trainer.should_still_train for trainer in self.trainers.values()):
        elapsed = time.perf_counter() - started
        steps = {name: int(trainer.get_step) for name, trainer in self.trainers.items()}
        measurement.update(learning_seconds=elapsed, steps=steps, stop_reason='max_steps')
        record_checkpoint('final', elapsed, steps)
    return result


if __name__ == '__main__':
    TrainerController.advance = timed_advance
    process_started = time.perf_counter()
    try:
        main()
    finally:
        measurement['total_seconds_including_export'] = time.perf_counter() - process_started
        Path(os.environ['GF_TIMING_FILE']).write_text(json.dumps(measurement, indent=2))
