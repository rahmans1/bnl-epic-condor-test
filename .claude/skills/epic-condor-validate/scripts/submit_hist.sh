#!/bin/bash
# Histogram RECO files on Condor: one job per group of files, each writing one .npz.
#
#   submit_hist.sh -a ANALYSIS_DIR -s HIST_SCRIPT [-n FILES_PER_JOB] [-C IMAGE] [-d] NAME=RECO_DIR [NAME=RECO_DIR ...]
#
# HIST_SCRIPT is called inside the container as  python3 HIST_SCRIPT OUT.npz RECO.root [RECO.root ...].
# For each NAME every *.edm4eic.root and *.edm4eic.rnt.root under RECO_DIR is taken. Results: ANALYSIS_DIR/NAME/parts/*.npz.
# The script is copied to ANALYSIS_DIR/code, so editing the original does not change jobs in the queue.
# -d writes the lists and the submit file without submitting. ANALYSIS_DIR must be on GPFS.
set -euo pipefail
N=20; IMG=/cvmfs/singularity.opensciencegrid.org/eicweb/eic_xl:nightly; DRY=0; A=; S=
while getopts "a:s:n:C:d" o; do case $o in a) A=$OPTARG;; s) S=$OPTARG;; n) N=$OPTARG;; C) IMG=$OPTARG;; d) DRY=1;; *) exit 2;; esac; done
shift $((OPTIND - 1))
[ -n "$A" ] && [ -n "$S" ] && [ $# -gt 0 ] || { sed -n 2,10p "$0"; exit 2; }
[ -e "$IMG" ] || { echo "no such image: $IMG"; exit 1; }
mkdir -p "$A/code" "$A/condor"; A=$(realpath "$A"); cp "$S" "$A/code/hist.py"
cat > "$A/code/hist_job.sh" <<JOB
#!/bin/bash
exec apptainer exec --cleanenv -B /gpfs02,/gpfs/mnt/gpfs02 $IMG bash -c "cd $A/code && python3 hist.py $A/\$1/parts/\$2.npz \\\$(cat $A/\$1/lists/\$2)"
JOB
chmod +x "$A/code/hist_job.sh"
SUB=$A/condor/hist.sub
cat > "$SUB" <<HDR
universe         = vanilla
executable       = $A/code/hist_job.sh
arguments        = \$(sample) \$(list)
accounting_group = group_eic
request_memory   = 3000 MB
request_cpus     = 1
getenv           = False
output           = $A/condor/\$(sample).\$(list).out
error            = $A/condor/\$(sample).\$(list).err
log              = $A/condor/hist.log
batch_name       = hist-$(basename "$A")
queue sample,list from (
HDR
for pair in "$@"; do
  name=${pair%%=*}; dir=${pair#*=}
  mkdir -p "$A/$name/lists" "$A/$name/parts"; find "$A/$name/lists" -type f -delete
  find "$(realpath "$dir")" \( -name '*.edm4eic.root' -o -name '*.edm4eic.rnt.root' \) | sort > "$A/$name/all.txt"
  [ -s "$A/$name/all.txt" ] || { echo "no RECO files under $dir"; exit 1; }
  split -l "$N" -d -a 3 "$A/$name/all.txt" "$A/$name/lists/l"
  for l in "$A/$name/lists"/*; do echo "$name, $(basename "$l")" >> "$SUB"; done
  echo "$name: $(wc -l < "$A/$name/all.txt") files, $(ls "$A/$name/lists" | wc -l) jobs"
done
echo ")" >> "$SUB"
if [ $DRY = 1 ]; then echo "dry run: $SUB"; else condor_submit "$SUB" | tail -1; fi
