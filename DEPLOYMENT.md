# Deployment guide

## 1. Push this project to GitHub

Extract the ZIP so that `app.py`, `requirements.txt`, `README.md`, `.streamlit/`, and `docs/` are at the repository root. Then run from that extracted folder:

```bash
git init
git branch -M main
git remote add origin https://github.com/SidGoyal15555/lvm2_lab.git
git add .
git commit -m "Add LVM2 interactive lab and Pages site"
git push -u origin main
```

If the repository already has commits, clone it first and copy these project files into the cloned folder instead of running `git init`:

```bash
git clone https://github.com/SidGoyal15555/lvm2_lab.git
cd lvm2_lab
# Copy the extracted project contents into this folder, then:
git add .
git commit -m "Add LVM2 interactive lab and Pages site"
git push origin main
```

## 2. Deploy Streamlit

1. Sign in at https://share.streamlit.io/ using the GitHub account that owns `SidGoyal15555/lvm2_lab`.
2. Choose **Create app** / **Deploy an app**.
3. Select repository `SidGoyal15555/lvm2_lab`, branch `main`, and main file path `app.py`.
4. Deploy. The app URL is assigned by Streamlit after deployment.

## 3. Connect the landing page to Streamlit

In `docs/index.html`, replace both occurrences of `https://YOUR-APP-NAME.streamlit.app` with the actual Streamlit app URL. Commit and push that change.

## 4. Enable GitHub Pages

1. Open the repository's **Settings → Pages**.
2. Under **Build and deployment**, choose **Deploy from a branch**.
3. Choose branch `main` and folder `/docs`, then save.
4. Wait for the Pages deployment to complete. The expected site address is `https://sidgoyal15555.github.io/lvm2_lab/`.

The landing page and Streamlit app are hosted separately: GitHub Pages serves the static site; Streamlit Cloud runs the Python app.
