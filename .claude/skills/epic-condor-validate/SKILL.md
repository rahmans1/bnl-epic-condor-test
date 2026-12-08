---
name: epic-condor-validate
description: Make validation-style plots from the RECO output of a finished local Condor run of this repo (out/<run>/...), and optionally a status deck. Use when someone asks to "validate", "check the physics of", "make plots for", "analyse", "do a first analysis of" or "make slides about" a sample they ran here, asks what plots would be useful for it, or asks how a run went (jobs, memory, CPU, size). It takes stock of the run, looks at what the files hold, finds what others have plotted for similar samples (online, or from an example deck the user gives), agrees a plot list, histograms every file on Condor, draws the plots, checks them, and reports findings with their caveats. It is not for submitting simulation jobs (use epic-condor-run) and it does not judge physics correctness beyond what the plots show.
---

# Validation plots for a local Condor run

A run of this repo leaves RECO files under `out/<run>/.../RECO/` and nobody
has looked inside them yet. This skill gets from there to a set of plots that
say whether the sample is usable: where the particles go, how often each is
reconstructed, how well, and what that means for the measurement the sample
is for. Work in the order below. Each step feeds the next, and the two
places people lose time are plotting before looking at the truth record
(step 2) and reporting plots nobody opened (step 7).

Run from the repo root on an SDCC submit node. The scripts are in this
skill's `scripts/`. Complete worked examples are in `examples/`, one
directory per physics process:

| Example | Process | Use it as the model when |
|---|---|---|
| `examples/dilepton/` | Exclusive e+e- pairs: Bethe-Heitler continuum and Upsilon to e+e- | The final state is a fixed set of particles you can pick from the truth record |
| `examples/ditau/` | Upsilon to tau pairs | Particles decay before the detector and events must first be sorted by decay topology |

Keep it that way: a new process gets its own directory with its own
histogram script, plot script and README. Do not add another process's
fills to an existing example, even when the helpers are the same.

## 1. Take stock of the run

```
python3 <skill>/scripts/run_summary.py out/<run> [--json summary.json]
```

One row per sample: jobs submitted, finished, exit code 0, failed, evicted,
held; RECO files and size; peak memory (median and highest); CPU per job and
in total; release and beams from `run.env`. It reads the Condor logs, so it
needs no container.

- **Jobs "not done":** check `condor_q` before calling them missing. A job that has been running for hours with almost no CPU time is stuck. Say so, and ask before removing or resubmitting it.
- **Events:** the event count is jobs times the configured events per job. Say "as configured" unless you counted entries in the files.
- **`run.env`:** read one per sample. It names the input file, the release and the beams. Directory names can disagree with it (a path that says 10x130 for a run configured at 9x130): `run.env` is what ran.

If the user only asked how the run went, this table is the answer; stop here.

## 2. Look inside one file per kind of sample

```
printf '%s\n' "python3 <skill>/scripts/peek_reco.py <one RECO file> 500" | <eic-shell or apptainer exec the run's image>
```

It prints the generator-level final states and how often each occurs, the
first events' particles with their indices and status codes, the range of
generated momentum and eta, and how often each reconstructed collection is
filled. Do this for each distinct kind of sample (each process, each decay
channel), not for every sample.

Read it for four things:

- **What the process is.** The final state tells you (three leptons and a proton, a meson and a baryon, a single gun particle). Sample names can mislead.
- **Which particle is which.** Find a rule that picks each final-state particle from the truth record (PDG, status, order). Check it on several events: the scattered electron and a decay electron have the same PDG and status.
- **The real ranges.** Generated mass, Q2, t, momentum. Histogram ranges guessed from the sample name are often wrong: an empty plot usually means the quantity lies outside the bins.
- **Which detectors see the sample.** Collections filled in 0% of events will give empty plots; ones filled in 30-50% (Roman Pots, the low-Q2 tagger) are where acceptance questions are.

## 3. Find what a useful plot looks like for this sample

The plots should be the ones the people who will use the sample expect.
Find a reference before choosing them:

1. **Search online** when a web search tool is available: the process and "ePIC" or "EIC", plus words such as acceptance, resolution, reconstruction, the generator name, the detector that matters. Working-group talks on indico.bnl.gov and arXiv papers are the usual sources. Note which quantities they plot, with what cuts, and any numbers they quote (a mass width, an acceptance) that your plots can be compared with.
2. **Ask the user for an example deck or talk** when the search finds nothing close, when there is no search tool, or when the user mentions a group whose plots they want to match. One question, naming what you found and what you still lack. If they give a PDF, read its text and look at its figures.
3. **If neither gives anything,** use the general list in step 4 and say that the plot choice is yours.

Keep the sources. They go in the report, and a number from a reference is
the best check a first plot can have.

Samples are often related: one may be the background or the continuum for
another (a Bethe-Heitler pair sample under a vector-meson peak). If the run
or a sibling run holds both, analyse them together and overlay them.

## 4. Agree the plot list

Start from this list, drop what does not apply, add what the reference
shows, and tell the user the list in a few lines before the long step. Carry
on unless they object: the list is cheap to change later.

| Group | Plots |
|---|---|
| Generated | The process variables (Q2, x, y, W, t, masses), one line per beam setting; where each final-state particle goes (eta against momentum; angle against momentum fraction for a far-forward particle) |
| Acceptance times efficiency | For each final-state particle: fraction with a matched reconstructed particle, against generated eta, momentum and the process variable it limits. For combinations (both decay particles, decay pair plus proton, everything): against the process variables |
| Identification | Of the reconstructed particles, the fraction given the right PDG, against momentum and eta |
| Resolution | Reconstructed minus generated over generated, for momentum, energy, mass, t; and reconstructed against generated in 2D to see biases |
| Method comparison | When a quantity can be built several ways (t from the proton in the Roman Pots, in the B0, or from the central particles alone), all of them on one plot with the generated spectrum, and their resolutions together |
| Exclusivity | For exclusive processes: missing mass, missing pT, sum of E - pz |
| Yields | One bar chart: fraction of generated events in which each particle and each useful combination is reconstructed |
| Comparisons | The same plots across beam energies, beam settings, releases, or with and without background, whichever the run varies. Samples that should be identical (two helicity states of an unpolarised quantity) as a ratio, which is a free consistency check |
| Signal shape | For a peak: the reconstructed mass, overall and in the windows the reference uses (rapidity, pT), with the width quoted |

## 5. Write the histogram script and test it on one file

One Python script that takes `OUT.npz RECO.root [RECO.root ...]`, fills
numpy histograms for every file, adds them and saves them with their bin
edges. Start from the example closest to the process (`examples/dilepton/dilepton_hist.py`
or `examples/ditau/ditau_hist.py`): the helpers (`pick`, `take`, `vec`,
`match`, `eff`, `h1`, `h2`) carry over, and only the particle selection and
the list of fills change. Write the new script in the analysis directory,
not inside an example. Keep it to uproot, awkward and
numpy, which every eic_xl image has.

Read each column on its own (`t["MCParticles.PDG"].array()`), as the
examples do: that works for RNTuple and TTree files alike, while
`t.arrays([...])` returns nothing for the dotted names in an RNTuple file.

Things that go wrong, all met in practice:

- **Matching:** match a generated particle to a reconstructed one through `_ReconstructedChargedParticleAssociations_sim.index` and `_rec.index`. Low-Q2 tagger electrons are already in `ReconstructedChargedParticles`; Roman Pot and B0 protons are not.
- **Frames:** `MCParticles` are in the lab frame with the crossing angle. Use `ForwardRomanPotRecLabFrameParticles`, not `ForwardRomanPotRecParticles`, when combining with them.
- **B0:** read `B0TrackerCKFTrackParameters` (theta, phi, qOverP). A positive B0 track is not always the proton: require a momentum near the beam's, or decay positrons are counted as protons.
- **Decays in the truth record:** for particles that decay before the detector (taus, heavy flavour), sort events by decay topology first, walking `daughters_begin`/`daughters_end` and `_MCParticles_daughters.index` through intermediate status-2 particles. The generated decay fractions should match the known branching ratios; check that before anything else.
- **Identification:** compare the reconstructed PDG with the generated one per particle type. A type that is never assigned (muons, in the releases tried) shows as a flat zero: report it as "not identified in this release", not as an analysis failure.
- **Efficiency:** fill numerator and denominator separately and divide when plotting, so that jobs add correctly.
- **Derived quantities without a detected particle:** when a particle is often lost (the scattered electron at very low Q2, the proton outside the Roman Pots), look for the standard way to do without it (for a quasi-real photon, t from the central pair with the beam-proton mass constraint) and plot it beside the direct method. Fill the same method from generated particles too: it separates the method's own bias from detector resolution.

Test on one file inside the run's image and print the totals:

```
printf '%s\n' "cd <analysis dir> && python3 hist.py test/one.npz <one RECO file>" | <container>
```

Check that the counts make sense against step 2 (every event has its truth
particles; the matched fractions agree with how often the collections were
filled) and that no histogram that should be filled is empty. A file of
1,000 events takes about 10 s.

## 6. Histogram everything on Condor, then draw

The submit node has few cores; the full set goes to Condor.

```
<skill>/scripts/submit_hist.sh -a <analysis dir> -s hist.py -C <the run's CONTAINER> \
    <name>=<dir holding that sample's RECO files> [<name>=<dir> ...]
```

`-d` writes the lists and the submit file without submitting; do that first
and show the job count. The analysis directory must be on GPFS and outside
`out/` (a sibling of the repo, or where the user says). The script is copied
into the analysis directory, so later edits do not change queued jobs; to
change the histograms, remove the jobs, delete `<name>/parts/`, and submit
again. 20 files per job (the default) is a few minutes per job. Wait for the
queue to empty with one background wait, not by polling. Then check that the
number of `.npz` parts equals the number of jobs and that the `.err` files
are quiet.

Draw with one script that adds the parts of each sample and writes PNGs:
the examples' `*_plot.py` are the models. Their sample groups near the top
are the examples' own; replace them. Keep figure and panel titles short
enough not to run into each other, and put the long explanation in the
figure's main title. Conventions worth keeping: one
colour per beam setting throughout; error bars on efficiencies and bins with
too few events left empty; log axes for steeply falling spectra; a title on
every figure that names the release and the sample; a `summary.json` with
the yields and any quoted widths, so numbers in the report come from a file
and not from reading a plot.

## 7. Open every plot before reporting

Read each PNG. For each, ask whether it shows what its title says:

- **Empty or flat:** wrong range, wrong branch, or a method with no resolution. Fix the first two; report the third as a finding ("the missing mass of the leptons alone has no usable resolution").
- **Too good or too odd:** an efficiency of exactly 0 or 1, a second population, a resolution with spikes from a handful of events. Find the cause before describing it. Say when a curve rests on few events.
- **Against the reference:** compare any number the reference quotes. Agreement is worth one line; a disagreement is the most useful thing in the report.
- **Against each other:** samples that should agree do; samples that differ differ where the physics says (acceptance moving with beam energy).

Fix and rerun as needed. Rerunning the histogram jobs is cheap.

## 8. Report

Lead with what the plots show, as findings a physicist can act on, most
important first. Then the caveats, plainly:

- how any quoted width or efficiency was obtained (full width at half maximum, not a fit);
- what is normalised by shape only, because the cross sections were not applied;
- which samples or channels were not analysed;
- what was assumed about the sample (what a label in its name means) and not confirmed;
- anything that looks like a reconstruction problem, flagged as worth raising and not as established.

Give the sources from step 3 and the paths of the scripts, histograms and
plots.

**A deck, when asked:** two parts. Status slides from step 1 (what ran, the
headline numbers, a per-sample table, resources, where the output is), then
one slide per plot group with the figure and a two-line caption stating the
finding, the slide title being the finding itself. Use whatever slide tool
the session offers; upload the PNGs as they are.

## Leave the run alone

This skill reads a run. It does not delete RECO files, edit the repo's job
scripts, or remove or resubmit simulation jobs; those are epic-condor-run's,
and need the user's word. Its own outputs (the analysis directory) it may
rewrite freely.
