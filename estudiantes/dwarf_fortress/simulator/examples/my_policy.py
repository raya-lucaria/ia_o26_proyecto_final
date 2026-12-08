"""Drop-in policy example; execute with --policy examples.my_policy:MyPolicy.
No Dwarf Fortress installation required. No access to hidden engine state.
"""
class MyPolicy:
    def reset(self, observation, config):
        self.steps = 0

    def act(self, observation):
        self.steps += 1
        storage = observation["storage"]
        inventory = observation["inventory"]
        if storage["drink_units_accessible"] < 20 and storage["empty_available"]:
            if inventory["PLANT"]["available"]:
                return {"type": "BREW", "quantity": 1}
        if storage["empty_available"] < 2 and inventory["WOOD"]["available"]:
            return {"type": "MAKE_BARREL", "quantity": 1}
        return {"type": "WAIT"}

    def observe_transition(self, observation, action, reward, next_observation,
                           terminated, truncated, info):
        pass
