# TEMPORARY. Runs as a normal user in an empty ubuntu:24.04. What a desktop already has was installed before.
set -ex
T=/guide-test
sudo apt install -y git curl
curl -LsSf https://astral.sh/uv/install.sh | sh
bash -lc 'command -v uv git'   # a new terminal finds them
cat > ~/steps.sh <<'S'
set -ex
cd ~; df -h ~ | tail -1
git clone https://github.com/mosmith3asu/open-robolab.git
cd open-robolab
git checkout -q claude/project-thread-1z478u  # the guide uses main, which gets this fix later
uv venv --seed --python 3.13 .venv
source .venv/bin/activate
pip install -e software 2>&1 | tail -2
du -sh .venv ~/.cache ~/.local
export DISPLAY=:5
Xvfb :5 -screen 0 1600x900x24 & sleep 2; openbox & sleep 1
mkdir -p ~/shots; R=0
/usr/bin/python3 /guide-test/operate.py teleoperation "python -m open_robolab.teleoperation" ~/shots || R=1
pkill chrome || true
pip install -e "software[vla]" 2>&1 | tail -1 | cut -c1-300
du -sh .venv ~/.cache ~/.local
/usr/bin/python3 /guide-test/operate.py vla_demo "python -m open_robolab.vla_demo" ~/shots || R=1
du -sh .venv ~/.cache ~/.local; df -h ~ | tail -1
python /guide-test/show.py ~/shots
exit $R
S
bash -l ~/steps.sh
