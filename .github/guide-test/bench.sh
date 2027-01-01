set -e
sudo apt install -y -qq git curl >/dev/null 2>&1; curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null 2>&1; export PATH=$HOME/.local/bin:$PATH
cd ~; git clone -q -b claude/project-thread-1z478u https://github.com/mosmith3asu/open-robolab.git; cd open-robolab
uv venv -q --seed --python 3.13 .venv; source .venv/bin/activate; pip install -q -e "software[vla]" 2>&1 | tail -1
lscpu | grep "Model name\|^CPU(s)\|Thread"; python -c "import torch,os; print('torch threads', torch.get_num_threads(), 'cpus', os.cpu_count())"
export DISPLAY=:5; Xvfb :5 -screen 0 1600x900x24 & sleep 2; openbox & sleep 1
timeout 200 python -m open_robolab.vla_demo --seconds 60 --no-browser > /tmp/o 2>&1; grep updates /tmp/o
run() { echo "== $1, threads $2"; OMP_NUM_THREADS=$2 timeout 200 python -m open_robolab.vla_demo "put the red block on the yellow square" --seconds 110 $3 > /tmp/o 2>&1 || true; grep "answers\|updates\|Done\|hasn't" /tmp/o || true; pkill chrome || true; sleep 2; }
if [ "$1" = alone ]; then X=--no-browser; fi
for t in 1 2 3 4; do run $1 $t $X; done
