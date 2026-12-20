# GleamWall backtrader tutorials

Website: https://gleamwall.com/

Code for the GleamWall backtrader video series. One folder per episode. Folders are named `<episode number>-<topic>`
(the episode 3 folder was previously called `bt3`).

| Episode | Topic | Folder |
|---|---|---|
| 3 | Multi-asset rebalancing: SPY / QQQ / TLT / GLD, timer trap, out-of-sample and walk-forward tests | [`03-multi-asset-rebalancing/`](03-multi-asset-rebalancing) |

The code is for education only and is not investment advice.

## Setup

```bash
pip install -r requirements.txt
export GLEAMWALL_API_KEY=your_key_here     # Windows PowerShell: $env:GLEAMWALL_API_KEY="your_key_here"
```

Never commit your key. The scripts only read it from the environment variable.
Found a bug in the API or the code? Please open an issue.

## License

Code: MIT (see `LICENSE`). Videos and data are not covered by this license.
