#!/usr/bin/env python3
"""Histogram EICrecon RECO files of the DDVCS e+e- Bethe-Heitler samples.

e p -> e' p' e+ e-.  Fills generated kinematics, acceptance and efficiency of
each final-state particle, and resolutions of the pair mass and of t.

  python3 dilepton_hist.py OUT.npz RECO.root [RECO.root ...]     (-j N for N processes)
"""
import sys, numpy as np, uproot, awkward as ak
from concurrent.futures import ProcessPoolExecutor

ME, MP = 0.000511, 0.938272
B = dict(
    lq2=np.linspace(-9, 2, 111), mll=np.linspace(7, 15, 161), mf=np.linspace(8.5, 11.5, 301), yv=np.linspace(-4, 4, 81), ptp=np.linspace(0, 3, 61), t=np.linspace(0, 2, 101), tz=np.linspace(0, 0.5, 51),
    y=np.linspace(0, 1, 51), lx=np.linspace(-6, 0, 61), W=np.linspace(0, 110, 111),
    eta=np.linspace(-5, 5, 101), p=np.linspace(0, 30, 121), lp=np.linspace(-1, 1.5, 51),
    th=np.linspace(0, 25, 101), xl=np.linspace(0.7, 1.02, 81), ee=np.linspace(0, 18, 73),
    res=np.linspace(-0.5, 0.5, 201), rest=np.linspace(-2, 2, 201), mm2=np.linspace(-20, 20, 201),
    mx=np.linspace(-10, 10, 201), pt=np.linspace(0, 2, 101), n=np.arange(-0.5, 8.5, 1),
)


def dot(a, b): return a[:, 0] * b[:, 0] - (a[:, 1:] * b[:, 1:]).sum(1)
def p3(a): return np.linalg.norm(a[:, 1:], axis=1)
def eta(a):
    with np.errstate(all="ignore"): return np.arctanh(a[:, 3] / p3(a))


def one(path):
    h = {}
    def add(k, v): h[k] = h.get(k, 0) + v
    def h1(k, x, b, w=None):
        x = np.asarray(x); add(k, np.histogram(x[np.isfinite(x)], B[b])[0])
    def h2(k, x, y, bx, by):
        x, y = np.asarray(x), np.asarray(y); g = np.isfinite(x) & np.isfinite(y)
        add(k, np.histogram2d(x[g], y[g], [B[bx], B[by]])[0])
    def eff(k, x, mask, b):
        h1(k + "_den", x, b); h1(k + "_num", np.asarray(x)[mask], b)

    t = uproot.open(path)["events"]
    n = t.num_entries
    # One column at a time: arrays() does not take the dotted names in an RNTuple file.
    a = {b: t[b].array() for b in ["MCParticles.PDG", "MCParticles.generatorStatus", "MCParticles.mass",
                               "MCParticles.momentum.x", "MCParticles.momentum.y", "MCParticles.momentum.z",
                               "ReconstructedChargedParticles.momentum.x", "ReconstructedChargedParticles.momentum.y",
                               "ReconstructedChargedParticles.momentum.z", "ReconstructedChargedParticles.PDG",
                               "ReconstructedChargedParticles.charge",
                               "_ReconstructedChargedParticleAssociations_rec.index", "_ReconstructedChargedParticleAssociations_sim.index",
                               "ForwardRomanPotRecLabFrameParticles.momentum.x", "ForwardRomanPotRecLabFrameParticles.momentum.y",
                               "ForwardRomanPotRecLabFrameParticles.momentum.z",
                               "B0TrackerCKFTrackParameters.theta", "B0TrackerCKFTrackParameters.phi", "B0TrackerCKFTrackParameters.qOverP",
                               "TaggerTrackerReconstructedParticles.momentum.z"]}
    pdg, st = a["MCParticles.PDG"], a["MCParticles.generatorStatus"]
    idx = ak.local_index(pdg)
    def pick(mask, k=0):
        return ak.to_numpy(ak.fill_none(ak.pad_none(idx[mask], k + 1, clip=True)[:, k], -1))
    def take(arr, i):  # arr[event][i[event]], nan where i < 0
        cnt = ak.to_numpy(ak.num(arr)); off = np.concatenate([[0], np.cumsum(cnt)[:-1]])
        flat = ak.to_numpy(ak.flatten(arr)).astype(float); g = (i >= 0) & (i < cnt)
        out = np.full(len(i), np.nan); out[g] = flat[(off + i)[g]]
        return out
    def vec(pre, i, mass=None):
        x, y, z = (take(a[pre + ".momentum." + c], i) for c in "xyz")
        m = take(a[pre + ".mass"], i) if mass is None else mass
        return np.stack([np.sqrt(x * x + y * y + z * z + m * m), x, y, z], axis=1)

    ibe, ibp = pick((pdg == 11) & (st == 4)), pick((pdg == 2212) & (st == 4))
    ie, il = pick((pdg == 11) & (st == 1), 0), pick((pdg == 11) & (st == 1), 1)
    ia, ip = pick((pdg == -11) & (st == 1)), pick((pdg == 2212) & (st == 1))
    ok = (ibe >= 0) & (ibp >= 0) & (ie >= 0) & (il >= 0) & (ia >= 0) & (ip >= 0)
    add("n_events", n); add("n_truth_ok", int(ok.sum()))
    k, P = vec("MCParticles", ibe), vec("MCParticles", ibp)
    k1, P1 = vec("MCParticles", ie), vec("MCParticles", ip)
    lm, lp = vec("MCParticles", il), vec("MCParticles", ia)
    q, pair = k - k1, lm + lp
    Q2 = -dot(q, q); y = dot(P, q) / dot(P, k); xB = Q2 / (2 * dot(P, q)); W = np.sqrt(np.abs(dot(P + q, P + q)))
    mt = -dot(P - P1, P - P1); mll = np.sqrt(np.abs(dot(pair, pair)))
    cth = (P1[:, 1:] * P[:, 1:]).sum(1) / p3(P1) / p3(P); thp = 1e3 * np.arccos(np.clip(cth, -1, 1)); xl = p3(P1) / p3(P)
    with np.errstate(all="ignore"): lq2 = np.log10(Q2); lx = np.log10(xB)

    h1("mc_lq2", lq2, "lq2"); h1("mc_mll", mll, "mll"); h1("mc_t", mt, "t"); h1("mc_y", y, "y")
    h1("mc_lx", lx, "lx"); h1("mc_W", W, "W")
    with np.errstate(all="ignore"): yp = 0.5 * np.log((pair[:, 0] + pair[:, 3]) / (pair[:, 0] - pair[:, 3]))
    ptpair = np.hypot(pair[:, 1], pair[:, 2])
    h1("mc_ypair", yp, "yv"); h1("mc_ptpair", ptpair, "ptp"); h1("mc_mf", mll, "mf")
    h2("mc_lq2_mll", lq2, mll, "lq2", "mll"); h2("mc_t_mll", mt, mll, "t", "mll")
    for nm, v in (("scat", k1), ("lm", lm), ("lp", lp)):
        h2("mc_etap_" + nm, eta(v), p3(v), "eta", "p")
    h2("mc_p_th_xl", thp, xl, "th", "xl")

    # reconstructed particle matched to each generated one
    rec, sim = a["_ReconstructedChargedParticleAssociations_rec.index"], a["_ReconstructedChargedParticleAssociations_sim.index"]
    def match(i):
        return ak.to_numpy(ak.fill_none(ak.firsts(rec[sim == ak.Array(i)]), -1))
    re_, rl, ra, rp = match(ie), match(il), match(ia), match(ip)
    RC = "ReconstructedChargedParticles"
    r_e, r_l, r_a, r_p = vec(RC, re_, ME), vec(RC, rl, ME), vec(RC, ra, ME), vec(RC, rp, MP)
    has_e, has_l, has_a, has_pc = re_ >= 0, rl >= 0, ra >= 0, rp >= 0
    tag = ak.to_numpy(ak.num(a["TaggerTrackerReconstructedParticles.momentum.z"]) > 0)

    # far-forward proton
    def first(name):
        return ak.to_numpy(ak.fill_none(ak.firsts(a[name]), np.nan)).astype(float)
    rx, ry, rz = (first("ForwardRomanPotRecLabFrameParticles.momentum." + c) for c in "xyz")
    P_rp = np.stack([np.sqrt(rx**2 + ry**2 + rz**2 + MP**2), rx, ry, rz], axis=1); has_rp = np.isfinite(rz)
    qop = a["B0TrackerCKFTrackParameters.qOverP"]; pos = qop > 0
    bq = ak.to_numpy(ak.fill_none(ak.firsts(qop[pos]), np.nan)).astype(float)
    bth = ak.to_numpy(ak.fill_none(ak.firsts(a["B0TrackerCKFTrackParameters.theta"][pos]), np.nan)).astype(float)
    bph = ak.to_numpy(ak.fill_none(ak.firsts(a["B0TrackerCKFTrackParameters.phi"][pos]), np.nan)).astype(float)
    with np.errstate(all="ignore"): bp = 1 / bq
    P_b0 = np.stack([np.sqrt(bp**2 + MP**2), bp * np.sin(bth) * np.cos(bph), bp * np.sin(bth) * np.sin(bph), bp * np.cos(bth)], axis=1)
    has_b0 = np.isfinite(bq) & (bp > 0.4 * p3(P))   # a positive B0 track near beam momentum; slower ones are pair positrons
    has_p = has_rp | has_b0
    P_rec = np.where(has_rp[:, None], P_rp, P_b0)

    add("n_scat", int((ok & has_e).sum())); add("n_scat_tagger_event", int((ok & tag).sum()))
    add("n_lm", int((ok & has_l).sum())); add("n_lp", int((ok & has_a).sum()))
    add("n_pair", int((ok & has_l & has_a).sum())); add("n_3lep", int((ok & has_l & has_a & has_e).sum()))
    add("n_rp", int((ok & has_rp).sum())); add("n_b0", int((ok & has_b0 & ~has_rp).sum())); add("n_p_central", int((ok & has_pc).sum()))
    add("n_pair_p", int((ok & has_l & has_a & has_p).sum())); add("n_all", int((ok & has_l & has_a & has_e & has_p).sum()))

    # acceptance x efficiency
    eff("eff_lm_eta", eta(lm), has_l, "eta"); eff("eff_lp_eta", eta(lp), has_a, "eta")
    eff("eff_lm_p", p3(lm), has_l, "p"); eff("eff_lp_p", p3(lp), has_a, "p")
    eff("eff_pair_mll", mll, has_l & has_a, "mll"); eff("eff_pair_t", mt, has_l & has_a, "t")
    eff("eff_pair_y", yp, has_l & has_a, "yv"); eff("eff_pair_pt", ptpair, has_l & has_a, "ptp")
    eff("eff_pairp_y", yp, has_l & has_a & has_p, "yv")
    eff("eff_scat_lq2", lq2, has_e, "lq2"); eff("eff_scat_E", k1[:, 0], has_e, "ee"); eff("eff_scat_eta", eta(k1), has_e, "eta")
    eff("eff_rp_t", mt, has_rp, "t"); eff("eff_b0_t", mt, has_b0 & ~has_rp, "t"); eff("eff_p_t", mt, has_p, "t")
    eff("eff_rp_xl", xl, has_rp, "xl"); eff("eff_b0_xl", xl, has_b0 & ~has_rp, "xl")
    eff("eff_rp_th", thp, has_rp, "th"); eff("eff_b0_th", thp, has_b0 & ~has_rp, "th")
    eff("eff_pairp_t", mt, has_l & has_a & has_p, "t"); eff("eff_pairp_mll", mll, has_l & has_a & has_p, "mll")
    eff("eff_all_t", mt, has_l & has_a & has_p & has_e, "t"); eff("eff_all_mll", mll, has_l & has_a & has_p & has_e, "mll")
    eff("eff_all_lq2", lq2, has_l & has_a & has_p & has_e, "lq2")
    h2("acc_p_th_xl_rp", thp[has_rp], xl[has_rp], "th", "xl"); h2("acc_p_th_xl_b0", thp[has_b0 & ~has_rp], xl[has_b0 & ~has_rp], "th", "xl")

    # electron identification of the matched pair leptons
    rpdg = a[RC + ".PDG"]
    for nm, ri, v in (("lm", rl, lm), ("lp", ra, lp)):
        g = ri >= 0; isel = np.abs(take(rpdg, ri)) == 11
        eff("pid_" + nm + "_p", p3(v)[g], isel[g], "p"); eff("pid_" + nm + "_eta", eta(v)[g], isel[g], "eta")

    # resolutions
    both = has_l & has_a
    rpair = r_l + r_a; rmll = np.sqrt(np.abs(dot(rpair, rpair)))
    h2("mll_rec_mc", mll[both], rmll[both], "mll", "mll"); h1("res_mll", ((rmll - mll) / mll)[both], "res")
    h2("res_mll_vs_mll", mll[both], ((rmll - mll) / mll)[both], "mll", "res")
    h2("res_mll_vs_y", yp[both], ((rmll - mll) / mll)[both], "yv", "res")
    h1("rec_mf", rmll[both], "mf"); h1("rec_mll", rmll[both], "mll")
    for nm, lo, hi in (("y0", 0, 1), ("y1", 1, 2), ("y2", 2, 4)):
        w_ = both & (np.abs(yp) >= lo) & (np.abs(yp) < hi)
        h1("rec_mf_" + nm, rmll[w_], "mf"); h1("mc_mf_" + nm, mll[(np.abs(yp) >= lo) & (np.abs(yp) < hi)], "mf")
    # t from the pair alone, taking the scattered electron along the beam (quasi-real photon):
    # q = nu (1, khat); the proton staying on shell fixes nu, then t = M^2 - 2 nu (E - khat.p) of the pair
    kh = k[:, 1:] / p3(k)[:, None]; k4 = np.concatenate([np.ones((len(k), 1)), kh], axis=1)
    def t_pair(pr):
        emp = pr[:, 0] - (kh * pr[:, 1:]).sum(1); m2 = dot(pr, pr)
        nu = (2 * dot(P, pr) - m2) / (2 * dot(P, k4) - 2 * emp)
        return -(m2 - 2 * nu * emp)
    tp = t_pair(rpair); lowq = both & (Q2 < 0.01)
    h1("rec_t_pair", tp[lowq], "t"); h2("t_rec_mc_pair", mt[lowq], tp[lowq], "t", "t"); h1("res_t_pair", ((tp - mt) / mt)[lowq], "rest")
    h1("mc_t_sel_pair", mt[lowq], "t"); h1("mc_t_lowq", mt[Q2 < 0.01], "t")
    h1("res_t_pair_truth", ((t_pair(pair) - mt) / mt)[Q2 < 0.01], "rest")
    for nm, g, r, v in (("lm", has_l, r_l, lm), ("lp", has_a, r_a, lp)):
        h2("res_p_eta_" + nm, eta(v)[g], ((p3(r) - p3(v)) / p3(v))[g], "eta", "res")
    h1("res_scat_E", ((r_e[:, 0] - k1[:, 0]) / k1[:, 0])[has_e], "res")
    h2("res_scat_E_vs_E", k1[has_e, 0], ((r_e[:, 0] - k1[:, 0]) / k1[:, 0])[has_e], "ee", "res")
    for nm, g, Pr in (("rp", has_rp, P_rp), ("b0", has_b0 & ~has_rp, P_b0)):
        tr = -dot(P - Pr, P - Pr)
        h1("rec_t_" + nm, tr[g], "t"); h2("t_rec_mc_" + nm, mt[g], tr[g], "t", "t")
        h1("res_t_" + nm, ((tr - mt) / mt)[g], "rest"); h2("res_t_vs_t_" + nm, mt[g], ((tr - mt) / mt)[g], "t", "rest")
        h1("res_pp_" + nm, ((p3(Pr) - p3(P1)) / p3(P1))[g], "res")
        h1("res_ppt_" + nm, (np.hypot(Pr[:, 1] - P1[:, 1], Pr[:, 2] - P1[:, 2]))[g], "pt")
    # t without the proton: from the scattered electron and the pair, t = (k - k' - l+ - l-)^2
    g3 = both & has_e
    t3 = -dot(k - r_e - rpair, k - r_e - rpair)
    h1("rec_t_leptons", t3[g3], "t"); h2("t_rec_mc_leptons", mt[g3], t3[g3], "t", "t"); h1("res_t_leptons", ((t3 - mt) / mt)[g3], "rest")
    h1("mc_t_sel_rp", mt[has_rp], "t"); h1("mc_t_sel_b0", mt[has_b0 & ~has_rp], "t"); h1("mc_t_sel_leptons", mt[g3], "t")

    # exclusivity
    miss3 = k + P - r_e - rpair
    h1("mx2_3lep", dot(miss3, miss3)[g3], "mx")       # should peak at Mp^2
    gall = g3 & has_p
    miss = miss3 - P_rec
    h1("mm2_all", dot(miss, miss)[gall], "mx"); h1("mpt_all", np.hypot(miss[:, 1], miss[:, 2])[gall], "pt")
    empz = (r_e[:, 0] - r_e[:, 3]) + (rpair[:, 0] - rpair[:, 3])
    h1("empz_3lep", empz[g3], "ee")
    h1("n_charged", ak.to_numpy(ak.num(a[RC + ".charge"])), "n")
    return h


def main():
    args = sys.argv[1:]; nj = 1
    if args[0] == "-j": nj = int(args[1]); args = args[2:]
    out, files = args[0], args[1:]
    tot = {}
    it = ProcessPoolExecutor(nj).map(one, files) if nj > 1 else map(one, files)
    for h in it:
        for k_, v in h.items(): tot[k_] = tot.get(k_, 0) + v
    np.savez_compressed(out, **{k_: np.asarray(v) for k_, v in tot.items()}, **{"bins_" + k_: v for k_, v in B.items()})
    print(out, "events", tot["n_events"], {k_: int(v) for k_, v in tot.items() if k_.startswith("n_") and np.ndim(v) == 0})


if __name__ == "__main__":
    main()
