

import itertools
import json
import math
import warnings
from pathlib import Path

import numpy as np
from sklearn.model_selection import GridSearchCV
from sklearn.calibration import CalibratedClassifierCV
from scipy.stats import loguniform

# ============================================================
# Variable space for decision making
# ============================================================

variable1={'mvoltage': [0, 1, 2, 3, 4, 5], 'pcurrent': [0, 1, 2, 3, 4, 5]}
variable2={'C': loguniform(1e0, 1e3),
 'gamma': loguniform(1e-4, 1e-3),
 'kernel': ['rbf'],
 'class_weight':['balanced', None]} 


# ============================================================
# Decision maker
# ============================================================




class DecisionMaker:
    def __init__(self, variable):
        self.variable = variable
        self.variable_value_list = list(variable.values())
        self.reset()

    def reset(self):
        """Clear the current candidate and restart the grid from the beginning."""
        self.current = None
        self._grid_iter = None

    def forward(self, method):
        """Advance to the next candidate, store it in self.current and return it."""
        generators = {'random': self.random_generator,
                      'grid': self.grid_generator,
                      'bayesian': self.bayesian_generator,
                      'rl': self.rl_generator}
        if method not in generators:
            raise ValueError(f"Unknown decision-making method: {method}")
        self.current = generators[method]()
        return self.current

    def random_generator(self):
        """
        Draw a random candidate: sample distributions (e.g. loguniform), pick from lists.
        """
        return {key: value.rvs() if hasattr(value, 'rvs') else value[np.random.randint(len(value))]
                for key, value in self.variable.items()}
    def grid_generator(self):
        """
        Return the next grid combination as a dict, or None once the grid is exhausted.
        """
        if self._grid_iter is None:
            keys = list(self.variable)
            self._grid_iter = (dict(zip(keys, combo))
                               for combo in itertools.product(*self.variable.values()))
        return next(self._grid_iter, None)

    def bayesian_generator(self):
        """
        Generate candidates using Bayesian optimization.
        """
        if not self.variable:
            raise ValueError("No candidates provided for decision making.")
        # Placeholder for Bayesian optimization logic
        # This would typically involve using a library like scikit-optimize or GPyOpt
        # to perform the optimization based on the provided variable space.
        return "Bayesian optimization not implemented yet."

    def rl_generator(self):
        """
        Generate candidates using Reinforcement Learning.
        """
        if not self.variable:
            raise ValueError("No candidates provided for decision making.")
        # Placeholder for Reinforcement Learning logic
        # This would typically involve defining an environment and using an RL algorithm
        # to learn the best actions based on the provided variable space.
        return "Reinforcement Learning not implemented yet."
