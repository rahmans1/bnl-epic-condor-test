# Output format of the npsim (FULL) and eicrecon (RECO) files. Sourced by the
# payloads (bgmix_payload.sh, gun/gun_payload.sh) after run.env.
#
# OUTPUT_FORMAT (run.env, written by the submit scripts): rntuple or ttree.
# A run directory written before the choice existed has none and stays TTree,
# so its remaining chunks match the ones it already has. The file names are
# the same in both formats.
#
#   NPSIM_FORMAT_ARGS      extra npsim arguments
#   EICRECON_FORMAT_ARGS   extra eicrecon arguments
#   check_output_format FILE   exit 0 only if FILE's events are in OUTPUT_FORMAT
OUTPUT_FORMAT=${OUTPUT_FORMAT:-ttree}
case "${OUTPUT_FORMAT}" in
  rntuple)
    NPSIM_FORMAT_ARGS=(--outputConfig.useRNTuple true)
    EICRECON_FORMAT_ARGS=(-Ppodio:output_backend=rntuple)
    ;;
  ttree)
    NPSIM_FORMAT_ARGS=()
    EICRECON_FORMAT_ARGS=()
    ;;
  *) echo "ERROR: unknown OUTPUT_FORMAT ${OUTPUT_FORMAT} (rntuple or ttree)"; exit 2 ;;
esac

# eicrecon ignores a parameter it does not know, so a release without the
# RNTuple backend would write a TTree file under the same name: the file is
# checked instead of trusted.
check_output_format() {
  python3 - "$1" "${OUTPUT_FORMAT}" <<'PY'
import sys
import ROOT
path, want = sys.argv[1], sys.argv[2]
f = ROOT.TFile.Open(path)
key = f.GetKey("events") if f and not f.IsZombie() else None
if not key:
    sys.exit(f"{path}: no events object")
got = "rntuple" if "RNTuple" in key.GetClassName() else "ttree"
if got != want:
    sys.exit(f"{path}: events are stored as {key.GetClassName()}, not {want}")
PY
}
