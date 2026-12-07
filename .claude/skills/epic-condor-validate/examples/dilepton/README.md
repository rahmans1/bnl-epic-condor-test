# Worked example: exclusive e+e- pairs

`e p -> e' p' e+ e-`: Bethe-Heitler pair samples and exclusive Upsilon
photoproduction decaying to e+e-, at three beam settings.

- `dilepton_hist.py OUT.npz RECO.root ...` fills the histograms for a group of files: generated kinematics, acceptance times efficiency of each lepton, the pair and the far-forward proton, electron identification, mass and t resolution (t from the Roman Pots, the B0 and the pair alone), exclusivity variables and topology yields.
- `dilepton_plot.py PARTS_DIR OUT_DIR bh|ups` adds the per-job histograms of each sample and draws the figures. The sample names in `BH` and `UPS` near the top are those of the runs it was written for; replace them with your own.

Use them as a starting point for another process: keep the helpers, change
the particle selection and the fills.
