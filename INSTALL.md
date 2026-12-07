# AutoOSS: install and connect to your Nanonis

AutoOSS runs a small web server on a Windows PC and controls a Nanonis
controller through its TCP interface. You use it from a web browser.

## 1. Install (once)

1. Install [Miniconda](https://docs.conda.io/en/latest/miniconda.html) if you do not have Anaconda.
2. Copy the AutoOSS folder to the PC (the Nanonis PC, or a PC on the same network).
3. Double-click `install.bat` (or run it from the Anaconda Prompt). It creates
   the `autooss` environment; this downloads a few GB and takes a while.

## 2. Allow AutoOSS in Nanonis

In Nanonis, open **File > Settings > TCP Programming Interface**:

- note the **port** (usually 6501),
- if AutoOSS runs on another PC, make sure the Windows firewall on the Nanonis PC
  allows incoming connections on that port.

Note the **version**: the RT Engine number in **Help > Info**.

## 3. Start and connect

1. Double-click `start.bat`. The Dashboard opens at <http://localhost:8000>.
2. In **Nanonis connection**, enter:
   - **IP address**: `127.0.0.1` if Nanonis runs on this PC, otherwise the Nanonis PC's IP
   - **Port** and **Version** from step 2
   - **Nanonis folder**: the folder Nanonis writes its files to (AutoOSS reads from it)
   - **Results folder**: where AutoOSS saves your results, separate from the Nanonis files

   **Save folders** stores both folders at any time, also while connected.
3. Click **Connect**. The badge at the top right of every page turns green.

The settings are saved in `config.json` and filled in the next time.
Close the `start.bat` window to stop AutoOSS.

## Options (config.json)

| Setting | Meaning |
|---|---|
| `server.port` | Web page port (default 8000) |
| `server.host` | `127.0.0.1`: only this PC can open the page. `0.0.0.0`: other PCs on the network can too, and anyone who can reach it can control the instrument |
| `nanonis.auto_connect` | `true` to connect when AutoOSS starts |
| `nanonis.connect_timeout_s` | Seconds to wait before giving up on a connection |
| `data_directory` | Results folder: where AutoOSS saves your results (also set on the Dashboard) |
| `main_nanonis_directory` | The folder Nanonis writes its own files to; AutoOSS reads from it (e.g. move-search .dat files). Also set on the Dashboard ("Nanonis folder") |

Edit `config.json` only while AutoOSS is stopped.

## Problems

- **"actively refused"**: Nanonis is not running, the TCP interface is off, or the port is wrong.
- **"timed out"**: wrong IP, or a firewall blocks the port.
- **Connected, but routines fail at once**: check that the version matches Help > Info.
