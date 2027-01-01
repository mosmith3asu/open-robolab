set -e
sudo apt install -y -qq git curl >/dev/null 2>&1; curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null 2>&1; export PATH=$HOME/.local/bin:$PATH
cd ~; git clone -q -b claude/project-thread-1z478u https://github.com/mosmith3asu/open-robolab.git; cd open-robolab
uv venv -q --seed --python 3.13 .venv; source .venv/bin/activate; pip install -q -e "software[vla]" 2>&1 | tail -1
lscpu | grep "Model name\|^CPU(s)\|Thread"; python -c "import torch,os; print('torch threads', torch.get_num_threads(), 'cpus', os.cpu_count())"
export DISPLAY=:5; Xvfb :5 -screen 0 1600x900x24 & sleep 2; openbox & sleep 1
python -m open_robolab.vla_demo --seconds 60 --no-browser 2>&1 | grep "updates"   # downloads the model
run() { echo "== $1, threads $2"; OMP_NUM_THREADS=$2 python -m open_robolab.vla_demo "put the red block on the yellow square" --seconds 110 $3 2>&1 | grep "answers\|updates\|Done\|hasn't" || true; pkill chrome || true; sleep 2; }
run browser 1; run browser 2; run browser 3; run browser 4
run alone 1 --no-browser; run alone 2 --no-browser; run alone 3 --no-browser; run alone 4 --no-browser
