#!/bin/bash
# SLURM stand-in for HTCondor's retry_request_memory (site.sh, submit_chunks).
# Runs as a job that waits for one array (afterany) and then:
#   - resubmits its OUT_OF_MEMORY tasks with twice the memory, up to MEM_MAX;
#   - resubmits its PREEMPTED, NODE_FAIL and BOOT_FAIL tasks with the same memory;
#   - leaves FAILED (the payload's own exit code) and TIMEOUT tasks alone.
# Each resubmission gets its own follow-up job. A task stops after 4 starts,
# as the Condor jobs are held after 4 starts. Everything goes to
# OUT_DIR/slurm/retry.log, and resubmissions to OUT_DIR/slurm/jobs.
#
#   tools/slurm_retry.sh SBATCH JOBID BASE MEM MEM_MAX START
#
# It can also be run by hand on a login node for an array that has finished.
set -uo pipefail
SUB=${1:?sbatch file} JOBID=${2:?job id} BASE=${3:?base} MEM=${4:?mem} MEM_MAX=${5:?mem max} START=${6:?start}
# The submit's site settings, written into the sbatch file.
eval "$(grep '^export ' "${SUB}")"
HERE=$(dirname "$(realpath "$0")")
source "$(dirname "${HERE}")/site.sh"
OUT=$(dirname "$(dirname "${SUB}")")
LOG=${OUT}/slurm/retry.log
say() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) ${JOBID}: $*" | tee -a "${LOG}"; }

# sacct can lag the end of the array by a few seconds.
sleep "${RETRY_WAIT:-30}"
STATES=$(sacct -n -P -X -j "${JOBID}" -o JobID,State 2>/dev/null)
[ -n "${STATES}" ] || { say "sacct has no record of the array; nothing done"; exit 1; }
oom=() lost=() other=()
while IFS='|' read -r id state; do
  idx=${id##*_}
  [[ "${idx}" =~ ^[0-9]+$ ]] || continue
  case "${state%% *}" in
    COMPLETED) ;;
    OUT_OF_MEMORY) oom+=("${idx}") ;;
    PREEMPTED|NODE_FAIL|BOOT_FAIL) lost+=("${idx}") ;;
    *) other+=("$((BASE + idx)):${state%% *}") ;;
  esac
done <<<"${STATES}"
[ "${#other[@]}" = 0 ] || say "not retried (chunk:state): ${other[*]}"

resubmit() {
  local mem=$1 why=$2; shift 2
  local list; list=$(IFS=,; echo "$*")
  local chunks=(); for i in "$@"; do chunks+=("$((BASE + i))"); done
  if [ "${START}" -ge 4 ]; then
    say "${why}: chunks ${chunks[*]} not retried: 4 starts used"; return
  fi
  local jid
  jid=$(sbatch --parsable --array="${list}" --mem="${mem}M" "${SUB}" "${BASE}") || { say "resubmission failed"; return; }
  jid=${jid%%;*}
  echo "${jid} base=${BASE} array=${list} mem=${mem} start=$((START + 1)) $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "${OUT}/slurm/jobs"
  say "${why}: chunks ${chunks[*]} resubmitted as ${jid} with ${mem} MB (start $((START + 1)))"
  slurm_follow "${SUB}" "${jid}" "${BASE}" "${mem}" "${MEM_MAX}" "$((START + 1))"
}
if [ "${#oom[@]}" -gt 0 ]; then
  if [ "${MEM}" -ge "${MEM_MAX}" ]; then
    say "out of memory at the cap ${MEM_MAX} MB: chunks $(for i in "${oom[@]}"; do printf '%s ' $((BASE + i)); done)not retried; resubmit with a higher -R or fewer events per chunk"
  else
    NEW=$((MEM * 2)); [ "${NEW}" -gt "${MEM_MAX}" ] && NEW=${MEM_MAX}
    resubmit "${NEW}" "out of memory at ${MEM} MB" "${oom[@]}"
  fi
fi
[ "${#lost[@]}" = 0 ] || resubmit "${MEM}" "preempted or node failure" "${lost[@]}"
[ "${#oom[@]}${#lost[@]}" != 00 ] || say "nothing to retry"
exit 0
