# LVM2 Lab

An educational, browser-based simulator for learning Linux Logical Volume Manager (LVM2) concepts and commands. The app models PV → VG → LV operations in memory and includes a command playground, flag explorer, storage visualizer, source explorer and guided labs.

## Launch the hosted app

After deployment, add your Streamlit app URL here.

## Run locally

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

## Deploy on Streamlit Community Cloud

1. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/) with GitHub.
2. Select this repository (`SidGoyal15555/lvm2_lab`), branch `main`, and file `app.py`.
3. Click **Deploy**. No secrets are required for this simulator.

## Deploy the project landing page with GitHub Pages

The static landing page is in `docs/`. In the repository settings, open **Pages**, select **Deploy from a branch**, choose `main` and `/docs`, then save.

## Safety and scope

**This is a simulator, not the real LVM2 utility.** Commands are parsed and applied to an in-memory model in the Streamlit session. The app does not invoke `pvcreate`, `vgcreate`, `lvcreate`, `sudo`, or other system commands; it does not access or modify block devices, filesystems or host storage. It implements a teaching-oriented subset of command behavior.

For real systems, verify command syntax and option availability against the installed LVM2 version and its man pages.

Upstream LVM2 source: https://github.com/lvmteam/lvm2
