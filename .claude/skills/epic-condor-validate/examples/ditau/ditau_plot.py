#!/usr/bin/env python3
"""Merge the per-job histograms of ditau_hist.py and draw the plots.

  python3 ditau_plot.py PARTS_DIR OUT_DIR
PARTS_DIR holds <sample>/parts/*.npz.  The three Upsilon states of one beam setting are added.
"""
import sys, glob, os, json, numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm

full, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
GROUPS = {"9x130": ["exclusive-Upsilon%dS-Ditau" % i for i in (1, 2, 3)],
          "9x275 high acceptance": ["exclusive-Upsilon%dS-hiacc-Ditau" % i for i in (1, 2, 3)],
          "9x275 high divergence": ["exclusive-Upsilon%dS-hidiv-Ditau" % i for i in (1, 2, 3)]}
COL = {"9x130": "#0072B2", "9x275 high acceptance": "#D55E00", "9x275 high divergence": "#009E73"}
T = ["e", r"$\mu$", "1 hadron", "3 hadrons", "other"]
TAG = r"ePIC simulation 26.12.0, eSTARlight $\Upsilon$(1S+2S+3S) $\to$ $\tau^+\tau^-$"
bins = {}; nparts = {}
def load(sample):
    tot = {}; parts = sorted(glob.glob(f"{full}/{sample}/parts/*.npz")); nparts[sample] = len(parts)
    for p in parts:
        z = np.load(p)
        for k in z.files:
            if k.startswith("bins_"): bins[k[5:]] = z[k]
            else: tot[k] = tot.get(k, 0) + z[k]
    return tot
G = {}
for g, ss in GROUPS.items():
    G[g] = {}
    for s in ss:
        for k, v in load(s).items(): G[g][k] = G[g].get(k, 0) + v
G = {g: h for g, h in G.items() if "n_events" in h}
ALL = {}
for h in G.values():
    for k, v in h.items(): ALL[k] = ALL.get(k, 0) + v

def ctr(b): return 0.5 * (b[1:] + b[:-1])
def effplot(ax, h, key, b, label, color, ls="-", rebin=1, fmt="o"):
    num, den = h[key + "_num"].astype(float), h[key + "_den"].astype(float); e = bins[b]
    if rebin > 1:
        m = len(num) // rebin * rebin
        num, den = num[:m].reshape(-1, rebin).sum(1), den[:m].reshape(-1, rebin).sum(1); e = e[:m + 1:rebin]
    ok = den > 20
    r = np.where(ok, num / np.maximum(den, 1), np.nan); err = np.where(ok, np.sqrt(np.clip(r * (1 - r), 0, 1) / np.maximum(den, 1)), np.nan)
    ax.errorbar(ctr(e), r, err, fmt=fmt, ms=2.5, lw=0.8, color=color, ls=ls, label=label); ax.set_ylim(0, 1.05); ax.grid(alpha=0.3)
def save(fig, name):
    fig.tight_layout(); fig.savefig(f"{out}/{name}.png", dpi=130); plt.close(fig)
def matrix(ax, m, title, fmt, vmax):
    im = ax.imshow(m, vmin=0, vmax=vmax, cmap="viridis")
    for i in range(5):
        for j in range(5):
            if np.isfinite(m[i, j]): ax.text(j, i, fmt % m[i, j], ha="center", va="center", color="white" if m[i, j] < 0.6 * vmax else "black", fontsize=9)
    ax.set_xticks(range(5)); ax.set_xticklabels(T, rotation=30, ha="right"); ax.set_yticks(range(5)); ax.set_yticklabels(T)
    ax.set_xlabel(r"$\tau^+$ decay"); ax.set_ylabel(r"$\tau^-$ decay"); ax.set_title(title)

# 1 decay topologies
fig, axs = plt.subplots(1, 1 + len(G), figsize=(5.6 * (1 + len(G)), 5.2))
gen = ALL["topo_gen"].reshape(5, 5).astype(float)
matrix(axs[0], 100 * gen / gen.sum(), "generated: % of events", "%.1f", 25)
summary = {"parts": nparts, "decay_fraction_per_tau": {t: round(float(gen[i].sum() + gen[:, i].sum()) / 2 / gen.sum(), 4) for i, t in enumerate(["e", "mu", "h", "3h", "other"])}, "settings": {}}
for ax, (g, h) in zip(axs[1:], G.items()):
    ge = h["topo_gen"].reshape(5, 5).astype(float); re = h["topo_rec"].reshape(5, 5).astype(float)
    matrix(ax, np.where(ge > 200, 100 * re / np.maximum(ge, 1), np.nan), f"{g}: % fully reconstructed", "%.0f", 100)
fig.suptitle(TAG + ": decay topologies; fully reconstructed = every charged decay product matched"); save(fig, "01_topologies")

# 2 charged prongs
KIND = [("e", "electrons"), ("mu", "muons"), ("h", "hadrons")]
fig, axs = plt.subplots(3, 3, figsize=(16, 13))
for j, (kc, kn) in enumerate(KIND):
    for g, h in G.items():
        effplot(axs[0, j], h, f"eff_{kc}_eta", "eta", g, COL[g]); effplot(axs[1, j], h, f"eff_{kc}_p", "p", g, COL[g], rebin=2)
        effplot(axs[2, j], h, f"pid_{kc}_p", "p", g, COL[g], rebin=2)
    axs[0, j].set_title(f"{kn} from one-prong and three-prong decays"); axs[0, j].set_xlabel(r"$\eta$ (generated)"); axs[0, j].set_ylabel("reconstructed fraction")
    axs[1, j].set_xlabel("p [GeV] (generated)"); axs[1, j].set_ylabel("reconstructed fraction")
    axs[2, j].set_xlabel("p [GeV] (generated)"); axs[2, j].set_ylabel("given the right particle type, of reconstructed")
axs[0, 0].legend(fontsize=8); fig.suptitle(TAG + ": charged decay products, acceptance x efficiency and identification"); save(fig, "02_prongs")

# 3 where the prongs go
fig, axs = plt.subplots(1, 3, figsize=(16, 4.6))
for ax, (kc, kn) in zip(axs, KIND):
    v = ALL["mc_etap_" + kc].T; ax.pcolormesh(bins["eta"], bins["p"], np.where(v > 0, v, np.nan), norm=LogNorm())
    ax.set_xlabel(r"$\eta$ (generated)"); ax.set_ylabel("p [GeV]"); ax.set_title(kn)
fig.suptitle(TAG + ": generated charged decay products, all beam settings"); save(fig, "03_prong_kinematics")

# 4 the two prongs of one-prong events
fig, axs = plt.subplots(2, 3, figsize=(16, 9))
for g, h in G.items():
    for ax, (km, kr, b) in zip(axs[0], [("mc_mvis", "rec_mvis", "mvis"), ("mc_ptvis", "rec_ptvis", "ptp"), ("mc_aco", "rec_aco", "aco")]):
        ax.stairs(h[km] / h["n_1x1"], bins[b], color=COL[g], ls=":", label=g + " generated"); ax.stairs(h[kr] / h["n_1x1"], bins[b], color=COL[g], label=g + " reconstructed")
    effplot(axs[1, 0], h, "eff_pair_mvis", "mvis", g, COL[g], rebin=2)
    axs[1, 1].stairs(h["res_mvis"] / max(h["res_mvis"].sum(), 1), bins["res"], color=COL[g], label=g)
    axs[1, 2].stairs(h["mc_visfrac"] / max(h["mc_visfrac"].sum(), 1), bins["frac"], color=COL[g], label=g)
for ax, xl, yl in [(axs[0, 0], "mass of the two charged prongs [GeV]", "fraction of one-prong events / bin"), (axs[0, 1], r"p$_T$ of the two prongs together [GeV]", "fraction of one-prong events / bin"),
                   (axs[0, 2], r"acoplanarity 1 - |$\Delta\phi$|/$\pi$", "fraction of one-prong events / bin"), (axs[1, 0], "generated mass of the two prongs [GeV]", "both prongs reconstructed"),
                   (axs[1, 1], "(mass rec - mass MC) / mass MC, two prongs", "normalised"), (axs[1, 2], r"energy of the two prongs / energy of the $\tau$ pair (generated)", "normalised")]:
    ax.set_xlabel(xl); ax.set_ylabel(yl); ax.grid(alpha=0.3)
axs[0, 2].set_yscale("log"); axs[1, 1].set_xlim(-0.1, 0.1); axs[0, 0].legend(fontsize=7)
fig.suptitle(TAG + ": events with one charged prong per tau"); save(fig, "04_two_prongs")

# 5 proton and scattered electron
fig, axs = plt.subplots(1, 3, figsize=(16, 4.8))
for g, h in G.items():
    effplot(axs[0], h, "eff_p_t", "t", g, COL[g]); effplot(axs[1], h, "eff_scat_lq2", "lq2", g, COL[g])
    axs[2].stairs(h["res_t_rp"] / max(h["res_t_rp"].sum(), 1), bins["rest"], color=COL[g], label=g)
for ax, xl, yl in [(axs[0], r"$-t$ [GeV$^2$] (generated)", "proton reconstructed (Roman Pots or B0)"), (axs[1], r"log$_{10}$ Q$^2$ [GeV$^2$] (generated)", "scattered electron reconstructed"),
                   (axs[2], r"($t^{rec}$ - $t^{MC}$) / $t^{MC}$, Roman Pots", "normalised")]:
    ax.set_xlabel(xl); ax.set_ylabel(yl); ax.grid(alpha=0.3)
axs[0].legend(fontsize=8); fig.suptitle(TAG + ": far-forward proton and scattered electron"); save(fig, "05_proton_electron")

# 6 yields
labels = [("n_allprongs", "every charged prong"), ("n_1x1", "one prong per tau (generated)"), ("n_1x1_rec", "one prong per tau, both reconstructed"),
          ("n_rp", "proton in Roman Pots"), ("n_b0", "proton in B0 only"), ("n_scat", "scattered electron"), ("n_1x1_rec_p", "two prongs + proton")]
fig, ax = plt.subplots(figsize=(11, 5.5)); w = 0.8 / max(len(G), 1)
for i, (g, h) in enumerate(G.items()):
    f = [float(h[k]) / float(h["n_events"]) for k, _ in labels]; summary["settings"][g] = {"events": int(h["n_events"]), **{k: round(v, 4) for (k, _), v in zip(labels, f)}}
    bars = ax.bar(np.arange(len(labels)) + i * w, f, w, color=COL[g], label=g)
    for b_, v in zip(bars, f): ax.text(b_.get_x() + b_.get_width() / 2, v + 0.01, f"{100*v:.0f}", ha="center", fontsize=7)
ax.set_xticks(np.arange(len(labels)) + w * (len(G) - 1) / 2); ax.set_xticklabels([l for _, l in labels], rotation=25, ha="right")
ax.set_ylabel("fraction of generated events"); ax.set_ylim(0, 1.05); ax.legend(); ax.grid(axis="y", alpha=0.3); ax.set_title(TAG + ": yields (labels in %)")
save(fig, "06_yields")
json.dump(summary, open(f"{out}/summary.json", "w"), indent=1); print(json.dumps(summary, indent=1))
