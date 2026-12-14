# Python Variable Explore
[![Open VSX](https://img.shields.io/open-vsx/v/sarah-salary/python-variable-explore)](https://open-vsx.org/extension/sarah-salary/python-variable-explore)
https://marketplace.visualstudio.com/items?itemName=sarah-salary.python-variable-explore

**Published on Open VSX Registry:**  
https://open-vsx.org/extension/sarah-salary/python-variable-explore
Inspect and edit live NumPy arrays and pandas DataFrames without adding imports to your scripts. Run a whole Python file, change one cell in the grid, then evaluate an expression against the edited data.

## Try it in a minute

1. Open a trusted folder in desktop VS Code 1.85+ with Python 3.9 or later. Install NumPy in your selected environment with `python -m pip install numpy`. Install pandas if you use DataFrames.
2. Open a Python file and run **PyWorkspace: Run Python File in Workspace** with Ctrl+Alt+Enter. Try this example.

```python
import numpy as np
A = np.arange(1, 21, dtype=float).reshape(4, 5)
B = A.T
wave = np.sin(np.linspace(0, 4 * np.pi, 96))
```

3. In the matrix sidebar double-click **A**. Double-click its first cell, replace 1 with 10 and press Enter. Press Esc to cancel an edit.
4. Choose **Command** in the sidebar and enter `A.sum()`. The output is 219. The transpose view B reflects the change too. Choose **Duplicate** to make an independent copy instead.
5. Press Alt+Enter to run a selection or the current line. Running the original assignment again replaces your edits.

## Workspace

- Search by name and click a column heading to sort. Choose **Columns** to show value, shape, dtype, bytes, minimum, maximum, mean and population standard deviation.
- Statistics ignore nonfinite values and use magnitude for complex data. Small numeric arrays up to 50,000 elements get automatic summaries. Choose **Statistics** to scan a larger array or numeric DataFrame columns. Large scans use additional memory. DataFrame sizes exclude deep object storage.
- Rename, duplicate, transpose to a new variable, or delete a variable. Rename changes the live namespace only. Double-click a row to open the editor.
- Use Row, Col and Go to jump to zero-based offsets. Layer selects the leading dimensions in C order. Pages contain up to 100 rows and 16 columns.
- Select a cell and paste plain tab-separated values, up to 10,000 cells. Copy page collects the visible page as tab-separated text. Undo reverses the most recent cell edit or paste across variables. Up to 50 edits are retained until Python execution or a namespace operation.
- Edit numeric, Boolean and fixed-width Unicode arrays, numeric and Boolean pandas columns and basic Python scalars. Other columns and truncated cell values are read-only.
- **Save** creates an NPZ archive of supported Boolean, numeric and Unicode NumPy arrays and Python scalars. It skips DataFrames, object arrays, modules and other unsupported values. Saving includes supported values even if filtered from view. **Load** preserves existing variables by adding numeric suffixes. Use trusted data only. Loading disables pickle and limits uncompressed archives to 1 GiB.

## Session and privacy

Code executes locally in the extension host environment with your privileges. Only run trusted code. The extension adds no telemetry. One interpreter is shared by scripts in a VS Code window. Terminal, debugger and notebook sessions are separate. The first run sets the working directory. Unsaved editor changes are included. Closing the window or stopping Python clears in-memory variables. Edits do not change source files.

The extension tries the Python extension's selected interpreter, then python3 (python on Windows). Use **PyWorkspace: Set Python Executable** to set an absolute path, then restart the session. Output appears in **Output → PyWorkspace** after execution, limited to the last 100,000 characters for captured stdout. Interactive stdin, live debugger inspection and embedded plotting are unsupported. Avoid writing directly to native stdout or changing process streams.

## Development

Open this folder in VS Code and press F5 to launch an Extension Development Host with the example folder. Run `npm test` with Node.js, Python, NumPy and pandas available. Tests exercise the Python worker and a simulated VS Code host. For a release, verify the publisher in package.json, install @vscode/vsce and run `npm run package`. Verify installation on a clean profile before publishing.

Copyright © 2026 Sarah Salary.
