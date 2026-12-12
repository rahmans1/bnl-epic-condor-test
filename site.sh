# Site layer: what differs between BNL SDCC (HTCondor) and Grex (UManitoba,
# SLURM). Sourced by the submit scripts, the job scripts and tools/status.sh.
#
#   EPIC_SITE      sdcc or grex [auto: condor_submit on PATH -> sdcc, else
#                  sbatch on PATH -> grex, else sdcc]
#   EPIC_BINDS     host paths mounted in the container
#                  [sdcc /gpfs02,/gpfs/mnt/gpfs02; grex /project]
#   Grex only (SLURM):
#   EPIC_SLURM_ACCOUNT    --account                  [def-wdconinc]
#   EPIC_SLURM_PARTITION  --partition                [skylake,genoa,largemem]
#   EPIC_CONTAINER_MODULE module that provides singularity [singularity]
#
# Provides:
#   SCHED                  condor or slurm
#   SCRATCH_DEFAULT        the job's local scratch directory
#   cexec IMAGE CMD...     run CMD in IMAGE (apptainer/singularity exec --cleanenv)
#   submit_chunks ...      write the batch file for chunks FIRST..LAST and submit it
if [ -z "${EPIC_SITE:-}" ]; then
  if command -v condor_submit >/dev/null 2>&1; then EPIC_SITE=sdcc
  elif command -v sbatch >/dev/null 2>&1; then EPIC_SITE=grex
  else EPIC_SITE=sdcc; fi
fi
case "${EPIC_SITE}" in
  sdcc) SCHED=condor; EPIC_BINDS=${EPIC_BINDS:-/gpfs02,/gpfs/mnt/gpfs02} ;;
  grex) SCHED=slurm;  EPIC_BINDS=${EPIC_BINDS:-/project}
        EPIC_SLURM_ACCOUNT=${EPIC_SLURM_ACCOUNT:-def-wdconinc}
        EPIC_SLURM_PARTITION=${EPIC_SLURM_PARTITION:-skylake,genoa,largemem} ;;
  *) echo "unknown EPIC_SITE ${EPIC_SITE} (sdcc or grex)"; exit 2 ;;
esac
SCRATCH_DEFAULT=${_CONDOR_SCRATCH_DIR:-${SLURM_TMPDIR:-${TMPDIR:-/tmp}}}

# The container runtime: apptainer (SDCC), else singularity. On Grex it comes
# from a module, which a batch job with a clean environment has not loaded.
if command -v apptainer >/dev/null 2>&1; then CRUNTIME=apptainer
else
  if ! command -v singularity >/dev/null 2>&1; then
    set +u
    if ! type module >/dev/null 2>&1; then
      for f in /etc/profile.d/z09-modules.sh /etc/profile.d/modules.sh /usr/share/lmod/lmod/init/bash; do
        [ -f "$f" ] && { source "$f"; break; }
      done
    fi
    module load "${EPIC_CONTAINER_MODULE:-singularity}" >/dev/null 2>&1
    set -u
  fi
  CRUNTIME=singularity
fi

cexec() {
  local image=$1; shift
  "${CRUNTIME}" exec --cleanenv -B "${EPIC_BINDS}${CEXEC_EXTRA_BINDS:+,${CEXEC_EXTRA_BINDS}}" "${image}" "$@"
}

# submit_chunks EXEC OUT_DIR STEM BATCH FIRST LAST MEM MEM_MAX TIME DRY
#   Condor: OUT_DIR/condor/STEM.FIRST-LAST.sub, one job per chunk, with
#     retry_request_memory (x2 per OOM up to MEM_MAX) and a hold after 4 starts.
#   SLURM: OUT_DIR/slurm/STEM.FIRST-LAST.sbatch, submitted as job arrays of
#     at most 2000 tasks (Grex MaxArraySize); task i runs chunk BASE + i, where
#     BASE is the script's argument. Each array gets a follow-up job
#     (tools/slurm_retry.sh) that resubmits its OOM tasks with twice the
#     memory (up to MEM_MAX) and its preempted or node-failed tasks as they
#     were, for up to 4 starts. Submissions are logged in OUT_DIR/slurm/jobs.
#   TIME is the SLURM wall-time limit (Condor has none).
submit_chunks() {
  local exe=$1 out=$2 stem=$3 batch=$4 first=$5 last=$6 mem=$7 memmax=$8 time=$9 dry=${10}
  if [ "${SCHED}" = condor ]; then
    mkdir -p "${out}/condor"
    SUB=${out}/condor/${stem}.${first}-${last}.sub
    cat > "${SUB}" <<EOF
universe         = vanilla
executable       = ${exe}
arguments        = \$(chunk) ${out}
accounting_group = group_eic
request_memory   = ${mem} MB
# Memory escalation: a job killed for exceeding its memory goes back to the
# queue with twice the request, up to ${memmax} MB (HTCondor
# retry_request_memory; SDCC enforces hard cgroup limits). After 4 starts a
# job is held instead of looping.
retry_request_memory = min({RequestMemory * 2, ${memmax}})
periodic_hold    = (NumJobStarts >= 4) && (JobStatus == 1)
periodic_hold_reason = "held after 4 starts: memory retries up to ${memmax} MB exhausted, or repeated eviction"
request_cpus     = 1
request_disk     = 20 GB
getenv           = False
output           = ${out}/condor/\$(chunk).out
error            = ${out}/condor/\$(chunk).err
log              = ${out}/condor/${stem}.log
batch_name       = ${batch}
queue chunk from seq ${first} ${last} |
EOF
    echo "sub      ${SUB}"
    if [ "${dry}" = 1 ]; then echo "dry run: not submitted"; else condor_submit "${SUB}"; fi
    return
  fi

  mkdir -p "${out}/slurm"
  SUB=${out}/slurm/${stem}.${first}-${last}.sbatch
  cat > "${SUB}" <<EOF
#!/bin/bash
# Written by submit_chunks (site.sh): chunks ${first}-${last} of ${out}.
# Submitted as arrays: sbatch --array=0-<n-1> --mem=<MB> ${SUB##*/} <BASE>;
# task i runs chunk BASE + i. --mem on the command line overrides the default.
#SBATCH --job-name=${batch}
#SBATCH --account=${EPIC_SLURM_ACCOUNT}
#SBATCH --partition=${EPIC_SLURM_PARTITION}
#SBATCH --time=${time}
#SBATCH --mem=${mem}M
#SBATCH --cpus-per-task=1
#SBATCH --ntasks=1
#SBATCH --export=NONE
#SBATCH --output=${out}/slurm/%A_%a.sched.out
# The site settings of the submit, since the job starts with a clean
# environment (tools/slurm_retry.sh reads these lines too).
export EPIC_SITE=${EPIC_SITE}
export EPIC_BINDS='${EPIC_BINDS}'
export EPIC_SLURM_ACCOUNT='${EPIC_SLURM_ACCOUNT}'
export EPIC_SLURM_PARTITION='${EPIC_SLURM_PARTITION}'
export EPIC_CONTAINER_MODULE='${EPIC_CONTAINER_MODULE:-singularity}'
export PATH=$(dirname "$(command -v sbatch)"):\${PATH:-/usr/bin:/bin}
BASE=\${1:?base chunk}
CHUNK=\$((BASE + SLURM_ARRAY_TASK_ID))
exec >"${out}/slurm/\${CHUNK}.out" 2>"${out}/slurm/\${CHUNK}.err"
echo "slurm job \${SLURM_ARRAY_JOB_ID}_\${SLURM_ARRAY_TASK_ID} chunk \${CHUNK} mem \${SLURM_MEM_PER_NODE:-?} MB restart \${SLURM_RESTART_COUNT:-0}"
exec "${exe}" "\${CHUNK}" "${out}"
EOF
  echo "sbatch   ${SUB}"
  echo "slurm    account ${EPIC_SLURM_ACCOUNT}, partitions ${EPIC_SLURM_PARTITION}, ${mem} MB (OOM retries x2 up to ${memmax} MB), wall ${time}"
  if [ "${dry}" = 1 ]; then echo "dry run: not submitted"; return; fi
  local base n jid
  [ "${first}" -le "${last}" ] || { echo "no chunks to submit"; return 1; }
  for ((base = first; base <= last; base += 2000)); do
    n=$(( last - base + 1 )); [ "${n}" -gt 2000 ] && n=2000
    jid=$(sbatch --parsable --array=0-$((n - 1)) --mem="${mem}M" "${SUB}" "${base}") || return 1
    jid=${jid%%;*}
    echo "${jid} base=${base} array=0-$((n - 1)) mem=${mem} start=1 $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "${out}/slurm/jobs"
    echo "submitted job array ${jid}: chunks ${base}-$((base + n - 1))"
    slurm_follow "${SUB}" "${jid}" "${base}" "${mem}" "${memmax}" 1
  done
}

# slurm_follow SBATCH JOBID BASE MEM MEM_MAX START: the retry job for one array.
slurm_follow() {
  local top; top=$(dirname "$(realpath "${BASH_SOURCE[0]}")")
  local out; out=$(dirname "$(dirname "$1")")
  sbatch --parsable --quiet --job-name=retry.$2 --account="${EPIC_SLURM_ACCOUNT}" \
    --partition="${EPIC_SLURM_PARTITION}" --time=00:15:00 --mem=1G --cpus-per-task=1 \
    --dependency=afterany:"$2" --kill-on-invalid-dep=yes --export=NONE \
    --output="${out}/slurm/retry.%j.out" \
    "${top}/tools/slurm_retry.sh" "$@" >/dev/null || echo "WARNING: could not submit the retry job for $2"
}
