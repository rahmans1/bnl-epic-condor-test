# Worked example: exclusive Upsilon to tau pairs

`e p -> e' p' Upsilon`, `Upsilon -> tau+ tau-`, at three beam settings. The
taus decay before the detector, so the analysis starts from classifying each
tau by its charged decay products instead of picking fixed final-state
particles.

- `ditau_hist.py OUT.npz RECO.root ...` classifies each tau (e, mu, one hadron, three hadrons) by walking its daughters in the truth record, then fills the decay topologies, acceptance times efficiency and identification of the charged decay products, the mass, pT and acoplanarity of the two prongs in one-prong events, and the far-forward proton and scattered electron.
- `ditau_plot.py PARTS_DIR OUT_DIR` adds the per-job histograms of each sample and draws the figures. The sample names in `GROUPS` near the top are those of the runs it was written for; replace them with your own.

A check that comes free with this process: the generated decay fractions per
tau should match the known branching ratios (about 18% e, 17% mu, 50% one
hadron, 15% three hadrons).
