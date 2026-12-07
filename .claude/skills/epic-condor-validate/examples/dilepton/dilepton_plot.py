#!/usr/bin/env python3
"""Merge the per-job histograms of dilepton_hist.py and draw the comparison plots.

  python3 dilepton_plot.py FULL_DIR OUT_DIR
FULL_DIR holds <sample>/parts/*.npz.  Helicity states of one beam setting are added.
"""
import sys, glob, os, json, numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm

full, out, mode = sys.argv[1], sys.argv[2], sys.argv[3]; os.makedirs(out, exist_ok=True)
BH = {"9x130": ["ab_9x130_ddvcs_ee_bhonly_hminus", "ab_9x130_ddvcs_ee_bhonly_hplus"],
          "9x275 high acceptance": ["ab_9x275_ddvcs_ee_bhonly_hminus_hiacc", "ab_9x275_ddvcs_ee_bhonly_hplus_hiacc"],
          "9x275 high divergence": ["ab_9x275_ddvcs_ee_bhonly_hminus_hidiv", "ab_9x275_ddvcs_ee_bhonly_hplus_hidiv"]}
UPS = {"9x130": ["exclusive-Upsilon%dS" % i for i in (1, 2, 3)],
       "9x275 high acceptance": ["exclusive-Upsilon%dS-hiacc" % i for i in (1, 2, 3)],
       "9x275 high divergence": ["exclusive-Upsilon%dS-hidiv" % i for i in (1, 2, 3)]}
GROUPS = BH if mode == "bh" else UPS
COL = {"9x130": "#0072B2", "9x275 high acceptance": "#D55E00", "9x275 high divergence": "#009E73"}
bins = {}
def load(sample):
    tot = {}; parts = sorted(glob.glob(f"{full}/{sample}/parts/*.npz"))
    for p in parts:
        z = np.load(p)
        for k in z.files:
            if k.startswith("bins_"): bins[k[5:]] = z[k]
            else: tot[k] = tot.get(k, 0) + z[k]
    return tot, len(parts)
S, nparts = {}, {}
for s in sum(BH.values(), []) + sum(UPS.values(), []): S[s], nparts[s] = load(s)
G = {}
for g, ss in GROUPS.items():
    G[g] = {}
    for s in ss:
        for k, v in S[s].items(): G[g][k] = G[g].get(k, 0) + v
G = {g: h for g, h in G.items() if "n_events" in h}

def ctr(b): return 0.5 * (b[1:] + b[:-1])
def step(ax, b, v, **kw): ax.stairs(v, bins[b], **kw)
def effplot(ax, h, key, b, label, color, ls="-", rebin=1):
    num, den = h[key + "_num"].astype(float), h[key + "_den"].astype(float); e = bins[b]
    if rebin > 1:
        m = len(num) // rebin * rebin
        num, den = num[:m].reshape(-1, rebin).sum(1), den[:m].reshape(-1, rebin).sum(1); e = e[:m + 1:rebin]
    g = den > 20
    r = np.where(g, num / np.maximum(den, 1), np.nan); err = np.where(g, np.sqrt(np.clip(r * (1 - r), 0, 1) / np.maximum(den, 1)), np.nan)
    ax.errorbar(ctr(e), r, err, fmt="o", ms=2.5, lw=0.8, color=color, ls=ls, label=label)
    ax.set_ylim(0, 1.05); ax.grid(alpha=0.3)
def save(fig, name):
    fig.tight_layout(); fig.savefig(f"{out}/{name}.png", dpi=130); plt.close(fig)
TAG = "ePIC simulation 26.12.0, " + ("DDVCS e$^+$e$^-$ BH only" if mode == "bh" else r"eSTARlight $\Upsilon$(1S+2S+3S) $\to$ e$^+$e$^-$")

# 1 generated kinematics
fig, axs = plt.subplots(2, 3, figsize=(15, 8.5))
for ax, (k, b, xl, logy) in zip(axs.flat, [("mc_lq2", "lq2", r"log$_{10}$ Q$^2$ [GeV$^2$]", True), ("mc_mll", "mll", r"M$_{ee}$ [GeV]", True),
        ("mc_t", "t", r"$-t$ [GeV$^2$]", True), ("mc_y", "y", "y", False), ("mc_lx", "lx", r"log$_{10}$ x$_B$", True), ("mc_W", "W", "W [GeV]", False)]):
    for g, h in G.items(): step(ax, b, h[k] / h["n_events"], color=COL[g], label=g)
    ax.set_xlabel(xl); ax.set_ylabel("fraction of events / bin"); ax.grid(alpha=0.3)
    if logy: ax.set_yscale("log")
axs[0, 0].legend(); fig.suptitle(TAG + ": generated kinematics")
save(fig, "01_generated_kinematics")

# 2 where the particles go
fig, axs = plt.subplots(len(G), 4, figsize=(19, 4.3 * len(G)), squeeze=False)
for row, (g, h) in zip(axs, G.items()):
    for ax, (k, ttl) in zip(row, [("mc_etap_scat", "scattered e$^-$"), ("mc_etap_lm", "pair e$^-$"), ("mc_etap_lp", "pair e$^+$")]):
        v = h[k].T; ax.pcolormesh(bins["eta"], bins["p"], np.where(v > 0, v, np.nan), norm=LogNorm())
        ax.set_xlabel(r"$\eta$ (generated)"); ax.set_ylabel("p [GeV]"); ax.set_title(f"{g}: {ttl}")
    ax = row[3]; v = h["mc_p_th_xl"].T; ax.pcolormesh(bins["th"], bins["xl"], np.where(v > 0, v, np.nan), norm=LogNorm())
    ax.set_xlabel("proton angle to beam [mrad]"); ax.set_ylabel(r"x$_L$ = p'/p$_{beam}$"); ax.set_title(f"{g}: scattered proton")
fig.suptitle(TAG + ": generated final-state particles")
save(fig, "02_generated_particles")

# 3 pair leptons
fig, axs = plt.subplots(2, 3, figsize=(16, 9))
for g, h in G.items():
    effplot(axs[0, 0], h, "eff_lm_eta", "eta", g + " e$^-$", COL[g]); effplot(axs[0, 0], h, "eff_lp_eta", "eta", g + " e$^+$", COL[g], ls=":")
    effplot(axs[0, 1], h, "eff_lm_p", "p", g + " e$^-$", COL[g], rebin=2); effplot(axs[0, 1], h, "eff_lp_p", "p", g + " e$^+$", COL[g], ls=":", rebin=2)
    effplot(axs[0, 2], h, "eff_pair_mll", "mll", g, COL[g], rebin=2)
    effplot(axs[1, 0], h, "pid_lm_p", "p", g + " e$^-$", COL[g], rebin=2); effplot(axs[1, 0], h, "pid_lp_p", "p", g + " e$^+$", COL[g], ls=":", rebin=2)
    effplot(axs[1, 1], h, "pid_lm_eta", "eta", g + " e$^-$", COL[g]); effplot(axs[1, 1], h, "pid_lp_eta", "eta", g + " e$^+$", COL[g], ls=":")
    step(axs[1, 2], "res", h["res_mll"] / max(h["res_mll"].sum(), 1), color=COL[g], label=g)
for ax, xl, yl in [(axs[0, 0], r"$\eta$ (generated)", "reconstructed fraction"), (axs[0, 1], "p [GeV] (generated)", "reconstructed fraction"),
                   (axs[0, 2], r"M$_{ee}$ [GeV] (generated)", "both pair leptons reconstructed"), (axs[1, 0], "p [GeV] (generated)", "identified as electron, of reconstructed"),
                   (axs[1, 1], r"$\eta$ (generated)", "identified as electron, of reconstructed"), (axs[1, 2], r"(M$_{ee}^{rec}$ - M$_{ee}^{MC}$) / M$_{ee}^{MC}$", "normalised")]:
    ax.set_xlabel(xl); ax.set_ylabel(yl)
axs[1, 2].set_xlim(-0.2, 0.2); axs[1, 2].grid(alpha=0.3)
axs[0, 0].legend(fontsize=7); axs[0, 2].legend(fontsize=8)
fig.suptitle(TAG + ": pair leptons, acceptance x efficiency, electron ID and mass resolution")
save(fig, "03_pair_leptons")

# 4 scattered electron
fig, axs = plt.subplots(1, 4, figsize=(20, 4.8))
for g, h in G.items():
    effplot(axs[0], h, "eff_scat_lq2", "lq2", g, COL[g]); effplot(axs[1], h, "eff_scat_E", "ee", g, COL[g]); effplot(axs[2], h, "eff_scat_eta", "eta", g, COL[g])
    step(axs[3], "res", h["res_scat_E"] / max(h["res_scat_E"].sum(), 1), color=COL[g], label=g)
for ax, xl, yl in [(axs[0], r"log$_{10}$ Q$^2$ [GeV$^2$] (generated)", "scattered e$^-$ reconstructed"), (axs[1], "E' [GeV] (generated)", "scattered e$^-$ reconstructed"),
                   (axs[2], r"$\eta$ (generated)", "scattered e$^-$ reconstructed"), (axs[3], "(E'$^{rec}$ - E'$^{MC}$) / E'$^{MC}$", "normalised")]:
    ax.set_xlabel(xl); ax.set_ylabel(yl)
axs[0].legend(fontsize=8); axs[3].grid(alpha=0.3)
fig.suptitle(TAG + ": scattered electron (central detector and low-Q$^2$ tagger)")
save(fig, "04_scattered_electron")

# 5 proton acceptance
fig, axs = plt.subplots(2, len(G), figsize=(6 * len(G), 9), squeeze=False)
for j, (g, h) in enumerate(G.items()):
    ax = axs[0, j]
    effplot(ax, h, "eff_p_t", "t", "Roman Pots or B0", "black"); effplot(ax, h, "eff_rp_t", "t", "Roman Pots", "#0072B2"); effplot(ax, h, "eff_b0_t", "t", "B0 only", "#D55E00")
    ax.set_xlabel(r"$-t$ [GeV$^2$] (generated)"); ax.set_ylabel("proton reconstructed"); ax.set_title(g); ax.legend(fontsize=8)
    ax = axs[1, j]
    den = h["mc_p_th_xl"]; num = h["acc_p_th_xl_rp"] + h["acc_p_th_xl_b0"]
    r = np.where(den > 10, num / np.maximum(den, 1), np.nan).T
    m = ax.pcolormesh(bins["th"], bins["xl"], r, vmin=0, vmax=1); fig.colorbar(m, ax=ax, label="proton reconstructed")
    ax.set_xlabel("proton angle to beam [mrad]"); ax.set_ylabel(r"x$_L$"); ax.set_title(g)
fig.suptitle(TAG + ": far-forward proton acceptance")
save(fig, "05_proton_acceptance")

# 6 t reconstruction
fig, axs = plt.subplots(2, len(G), figsize=(6 * len(G), 9), squeeze=False)
for j, (g, h) in enumerate(G.items()):
    ax = axs[0, j]
    step(ax, "t", h["mc_t"], color="gray", label="generated", fill=True, alpha=0.3)
    step(ax, "t", h["rec_t_rp"], color="#0072B2", label="reconstructed, Roman Pots"); step(ax, "t", h["rec_t_b0"], color="#D55E00", label="reconstructed, B0")
    step(ax, "t", h["rec_t_pair"], color="#009E73", label=r"reconstructed, pair only (Q$^2$ < 0.01)")
    ax.set_yscale("log"); ax.set_xlabel(r"$-t$ [GeV$^2$]"); ax.set_ylabel("events / bin"); ax.set_title(g); ax.legend(fontsize=8); ax.grid(alpha=0.3)
    ax = axs[1, j]
    for k, c, l in [("res_t_rp", "#0072B2", "Roman Pots"), ("res_t_b0", "#D55E00", "B0"), ("res_t_pair", "#009E73", r"pair only (Q$^2$ < 0.01)")]:
        step(ax, "rest", h[k] / max(h[k].sum(), 1), color=c, label=l)
    ax.set_xlabel(r"($t^{rec}$ - $t^{MC}$) / $t^{MC}$"); ax.set_ylabel("normalised"); ax.legend(fontsize=8); ax.grid(alpha=0.3)
fig.suptitle(TAG + r": $|t|$ reconstruction by method")
save(fig, "06_t_reconstruction")

# 7 t and mass response
fig, axs = plt.subplots(len(G), 4, figsize=(19, 4.3 * len(G)), squeeze=False)
for row, (g, h) in zip(axs, G.items()):
    for ax, (k, bx, ttl, xl, yl) in zip(row, [("t_rec_mc_rp", "t", "Roman Pots", r"$-t$ generated", r"$-t$ reconstructed"), ("t_rec_mc_b0", "t", "B0", r"$-t$ generated", r"$-t$ reconstructed"),
            ("t_rec_mc_pair", "t", "pair only", r"$-t$ generated", r"$-t$ reconstructed"), ("mll_rec_mc", "mll", "pair mass", r"M$_{ee}$ generated [GeV]", r"M$_{ee}$ reconstructed [GeV]")]):
        v = h[k].T; ax.pcolormesh(bins[bx], bins[bx], np.where(v > 0, v, np.nan), norm=LogNorm()); ax.plot(bins[bx][[0, -1]], bins[bx][[0, -1]], "k--", lw=0.6)
        ax.set_xlabel(xl); ax.set_ylabel(yl); ax.set_title(f"{g}: {ttl}")
fig.suptitle(TAG + ": reconstructed against generated")
save(fig, "07_response")

# 8 exclusivity
fig, axs = plt.subplots(1, 4, figsize=(20, 4.8))
for g, h in G.items():
    for ax, k, b in [(axs[0], "mx2_3lep", "mx"), (axs[1], "mm2_all", "mx"), (axs[2], "mpt_all", "pt"), (axs[3], "empz_3lep", "ee")]:
        step(ax, b, h[k] / max(h[k].sum(), 1), color=COL[g], label=g)
for ax, xl in [(axs[0], r"M$_X^2$ of e p $\to$ e' e$^+$e$^-$ X [GeV$^2$]  (expect M$_p^2$ = 0.88)"), (axs[1], r"missing mass$^2$, all four particles [GeV$^2$]"),
               (axs[2], r"missing p$_T$, all four particles [GeV]"), (axs[3], r"$\Sigma$(E - p$_z$) of the three leptons [GeV]  (expect 18)")]:
    ax.set_xlabel(xl); ax.set_ylabel("normalised"); ax.grid(alpha=0.3)
axs[0].legend(fontsize=8)
fig.suptitle(TAG + ": exclusivity variables")
save(fig, "08_exclusivity")

# 9 topology yields
labels = [("n_lm", "pair e$^-$"), ("n_lp", "pair e$^+$"), ("n_pair", "both pair leptons"), ("n_scat", "scattered e$^-$"), ("n_3lep", "all three leptons"),
          ("n_rp", "proton in Roman Pots"), ("n_b0", "proton in B0 only"), ("n_pair_p", "pair + proton"), ("n_all", "all four particles")]
fig, ax = plt.subplots(figsize=(11, 5.5)); w = 0.8 / max(len(G), 1); table = {}
for i, (g, h) in enumerate(G.items()):
    f = [float(h[k]) / float(h["n_truth_ok"]) for k, _ in labels]; table[g] = {"events": int(h["n_events"]), **{k: round(v, 4) for (k, _), v in zip(labels, f)}}
    bars = ax.bar(np.arange(len(labels)) + i * w, f, w, color=COL[g], label=g)
    for b_, v in zip(bars, f): ax.text(b_.get_x() + b_.get_width() / 2, v + 0.01, f"{100*v:.0f}", ha="center", fontsize=7)
ax.set_xticks(np.arange(len(labels)) + w * (len(G) - 1) / 2); ax.set_xticklabels([l for _, l in labels], rotation=25, ha="right")
ax.set_ylabel("fraction of generated events reconstructed"); ax.set_ylim(0, 1.05); ax.legend(); ax.grid(axis="y", alpha=0.3); ax.set_title(TAG + ": reconstructed topologies (labels in %)")
save(fig, "09_topologies")

# pair acceptance against rapidity and transverse momentum
fig, axs = plt.subplots(1, 3, figsize=(16, 4.8))
for g, h in G.items():
    effplot(axs[0], h, "eff_pair_y", "yv", g, COL[g]); effplot(axs[1], h, "eff_pairp_y", "yv", g, COL[g]); effplot(axs[2], h, "eff_pair_pt", "ptp", g, COL[g])
for ax, xl, yl in [(axs[0], "pair rapidity (generated)", "both pair leptons reconstructed"), (axs[1], "pair rapidity (generated)", "pair and proton reconstructed"),
                   (axs[2], r"pair p$_T$ [GeV] (generated)", "both pair leptons reconstructed")]:
    ax.set_xlabel(xl); ax.set_ylabel(yl)
axs[0].legend(fontsize=8); fig.suptitle(TAG + ": pair acceptance")
save(fig, "11_pair_acceptance")

if mode == "bh": fig, axs = plt.subplots(1, len(GROUPS), figsize=(6 * len(GROUPS), 4.5), squeeze=False)
for ax, (g, ss) in (zip(axs[0], GROUPS.items()) if mode == "bh" else []):
    if not all("n_events" in S[s] for s in ss): continue
    a_, b_ = S[ss[0]], S[ss[1]]
    for k, bn, l, c in [("mc_t", "t", r"$-t$ generated", "#0072B2"), ("rec_t_rp", "t", r"$-t$ Roman Pots", "#D55E00")]:
        x, y_ = a_[k] / a_["n_events"], b_[k] / b_["n_events"]
        with np.errstate(all="ignore"): r = y_ / x; e = r * np.sqrt(1 / np.maximum(a_[k], 1) + 1 / np.maximum(b_[k], 1))
        ax.errorbar(ctr(bins[bn]), r, e, fmt="o", ms=2.5, lw=0.8, color=c, label=l)
    ax.axhline(1, color="k", lw=0.6); ax.set_ylim(0.7, 1.3); ax.set_xlabel(r"$-t$ [GeV$^2$]"); ax.set_ylabel("h+ / h-"); ax.set_title(g); ax.legend(fontsize=8); ax.grid(alpha=0.3)
if mode == "bh":
    fig.suptitle(TAG + ": ratio of the two helicity samples"); save(fig, "10_helicity_ratio")

widths = {}
if mode == "ups":
    # mass peaks of the three states, with the Bethe-Heitler continuum shape, in rapidity windows
    b = bins["mf"]; c = ctr(b); SC = {1: "#0072B2", 2: "#D55E00", 3: "#009E73"}
    def sigma(v):  # core width from the full width at half maximum
        v = v.astype(float); i = int(np.argmax(v)); half = v[i] / 2
        lo = i
        while lo > 0 and v[lo] > half: lo -= 1
        hi = i
        while hi < len(v) - 1 and v[hi] > half: hi += 1
        return (c[hi] - c[lo]) / 2.355, c[i]
    WIN = [("rec_mf", "all rapidities"), ("rec_mf_y0", "|y| < 1"), ("rec_mf_y1", "1 < |y| < 2"), ("rec_mf_y2", "2 < |y| < 4")]
    fig, axs = plt.subplots(len(UPS), 4, figsize=(20, 4.4 * len(UPS)), squeeze=False)
    for row, (g, ss) in zip(axs, UPS.items()):
        widths[g] = {}
        for ax, (k, ttl) in zip(row, WIN):
            for st_, s_ in zip((1, 2, 3), ss):
                if k not in S[s_]: continue
                v = S[s_][k]; sg, pk = sigma(v); widths[g].setdefault(ttl, {})["%dS" % st_] = round(1e3 * sg, 1)
                ax.stairs(v / max(v.max(), 1), b, color=SC[st_], label=r"$\Upsilon$(%dS): $\sigma$ = %.0f MeV" % (st_, 1e3 * sg))
            bh = sum(S[x][k] for x in BH[g] if k in S[x])
            if np.ndim(bh): ax.stairs(bh / max(bh.max(), 1) * 0.5, b, color="gray", fill=True, alpha=0.3, label="BH continuum (shape only)")
            ax.set_xlim(8.8, 10.8); ax.set_xlabel(r"M$_{ee}$ reconstructed [GeV]"); ax.set_ylabel("peak normalised to 1"); ax.set_title(f"{g}: {ttl}"); ax.legend(fontsize=7); ax.grid(alpha=0.3)
    fig.suptitle(TAG + r": reconstructed mass by rapidity window; $\sigma$ from the full width at half maximum, each state normalised separately")
    save(fig, "12_upsilon_mass")
    # the three peaks together with equal weights, to show how well they separate
    fig, axs = plt.subplots(1, len(UPS), figsize=(6.2 * len(UPS), 4.6), squeeze=False)
    for ax, (g, ss) in zip(axs[0], UPS.items()):
        tot = 0
        for st_, s_, w in zip((1, 2, 3), ss, (1.0, 1.0, 1.0)):
            if "rec_mf" in S[s_]: tot = tot + w * S[s_]["rec_mf"] / S[s_]["n_events"]
        if np.ndim(tot): ax.stairs(tot / tot.max(), b, color="black")
        ax.set_xlim(8.8, 10.8); ax.set_xlabel(r"M$_{ee}$ reconstructed [GeV]"); ax.set_ylabel("arbitrary"); ax.set_title(g); ax.grid(alpha=0.3)
    fig.suptitle(TAG + ": three states overlaid with equal weights (not cross sections)")
    save(fig, "13_upsilon_separation")

json.dump({"parts": nparts, "topologies": table, "mass_sigma_MeV": widths}, open(f"{out}/summary.json", "w"), indent=1)
print(json.dumps({"parts": nparts, "topologies": table, "mass_sigma_MeV": widths}, indent=1))
