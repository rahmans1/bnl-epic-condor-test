#!/usr/bin/env python3
"""Show what one EICrecon RECO file holds, before deciding what to plot.

  python3 peek_reco.py RECO.root [N_EVENTS]        (inside the eic_xl container)

Prints the number of events, the generator-level final states with how often
each occurs, the first events' generator particles, the range of a few
generated quantities, and for the collections an analysis usually reads, the
fraction of events in which each is filled.
"""
import sys, collections, numpy as np, uproot, awkward as ak

path = sys.argv[1]; nev = int(sys.argv[2]) if len(sys.argv) > 2 else 500
t = uproot.open(path)["events"]
keys = set(t.keys(recursive=False))
print("events", t.num_entries)
# One column at a time: arrays() does not take the dotted names in an RNTuple file.
a = {b: t[b].array(entry_stop=nev) for b in ["MCParticles.PDG", "MCParticles.generatorStatus", "MCParticles.mass"] + ["MCParticles.momentum." + c for c in "xyz"]}
pdg, st = a["MCParticles.PDG"], a["MCParticles.generatorStatus"]
c = collections.Counter(tuple(sorted(int(p) for p in ev)) for ev in pdg[st == 1].tolist())
print("\ngenerator-level final states (status 1), most common first:")
for k, v in c.most_common(10): print(f"  {v:5d}  {k}")
print("\nfirst two events, generator particles (index, PDG, status, px, py, pz):")
for e in range(min(2, len(pdg))):
    for i in range(len(pdg[e])):
        if st[e][i] != 0:
            print("  ", e, i, int(pdg[e][i]), int(st[e][i]), *(round(float(a["MCParticles.momentum." + x][e][i]), 3) for x in "xyz"))
g = st == 1
px, py, pz = (a["MCParticles.momentum." + x][g] for x in "xyz")
p = np.sqrt(px**2 + py**2 + pz**2); eta = np.arctanh(pz / p)
for name, v in (("momentum [GeV]", p), ("eta", eta)):
    f = ak.to_numpy(ak.flatten(v)); f = f[np.isfinite(f)]
    print(f"\nfinal-state {name}: " + "  ".join(f"{q}%={np.percentile(f, q):.3g}" for q in (0, 1, 50, 99, 100)))
want = [k for k in sorted(keys) if not k.startswith("_") and any(s in k for s in (
    "ReconstructedChargedParticles", "ReconstructedNeutralParticles", "ReconstructedParticles", "ScatteredElectrons", "InclusiveKinematics",
    "ForwardRomanPotRec", "ForwardOffMRec", "B0TrackerCKFTrackParameters", "ReconstructedB0", "ReconstructedHcalFarForwardZDC",
    "TaggerTrackerReconstructedParticles", "ReconstructedJets", "Clusters", "CentralTrackVertices")) and "Association" not in k and "Link" not in k and "Truth" not in k]
print("\nfraction of events with at least one entry:")
for k in want:
    # Member names come with the collection prefix in a TTree file and without it in an RNTuple file.
    b = [x if x.startswith(k + ".") else k + "." + x for x in t[k].keys() if not x.endswith("]")][:1]
    if not b: continue
    try: n = ak.num(t[b[0]].array(entry_stop=nev))
    except Exception: continue
    print(f"  {float(ak.mean(n > 0)):5.2f}  {k}")
