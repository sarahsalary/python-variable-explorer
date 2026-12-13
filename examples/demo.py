import numpy as np

A = np.arange(1, 21, dtype=float).reshape(4, 5)
B = A.T
wave = np.sin(np.linspace(0, 4 * np.pi, 96))
cube = np.arange(4 * 120 * 20).reshape(4, 120, 20)
temperature = 22.5

try:
    import pandas as pd
except ImportError:
    pass
else:
    readings = pd.DataFrame({"time": np.arange(96), "signal": wave})
