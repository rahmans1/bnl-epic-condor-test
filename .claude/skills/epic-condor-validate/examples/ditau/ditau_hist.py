#!/usr/bin/env python3
"""Histogram EICrecon RECO files of exclusive Upsilon -> tau+ tau- photoproduction.

e p -> e' p' Upsilon, Upsilon -> tau tau.  Each tau is classified by its charged
decay products (e, mu, one hadron, three hadrons).  Fills the decay topologies,
acceptance times efficiency and identification of the charged prongs, the
visible mass and acoplanarity of the two prongs in one-prong events, and the
far-forward proton and scattered electron.

  python3 ditau_hist.py OUT.npz RECO.root [RECO.root ...]     (-j N for N processes)
"""
import sys, numpy as np, uproot, awkward as ak
from concurrent.futures import ProcessPoolExecutor

ME, MP = 0.000511, 0.938272
TYPES = ["e", "mu", "h", "3h", "other"]          # code 0..4 of one tau decay
B = dict(
    eta=np.linspace(-5, 5, 101), p=np.linspace(0, 30, 121), t=np.linspace(0, 2, 101), lq2=np.linspace(-9, 2, 111),
    mvis=np.linspace(0, 11, 111), res=np.linspace(-0.5, 0.5, 201), rest=np.linspace(-2, 2, 201),
    aco=np.linspace(0, 1, 101), ptp=np.linspace(0, 6, 121), mtt=np.linspace(9, 11, 201), topo=np.arange(-0.5, 25.5, 1),
    frac=np.linspace(0, 1, 51),
)
CHARGED = {11: 0, 13: 1, 211: 2, 321: 2}


def dot(a, b): return a[:, 0] * b[:, 0] - (a[:, 1:] * b[:, 1:]).sum(1)
def p3(a): return np.linalg.norm(a[:, 1:], axis=1)
def eta(a):
    with np.errstate(all="ignore"): return np.arctanh(a[:, 3] / p3(a))


def classify(pdg, st, db, de, dix):
    """Per event: decay code and charged-prong indices of the tau- and the tau+."""
    out = []
    for e in range(len(pdg)):
        P, S, b0, e0, D = pdg[e], st[e], db[e], de[e], dix[e]
        res = {}
        for sign, key in ((15, "m"), (-15, "p")):
            it = [i for i in range(len(P)) if P[i] == sign and S[i] == 2]
            prongs = []
            stack = list(D[b0[it[0]]:e0[it[0]]]) if it else []
            while stack:
                j = stack.pop()
                if S[j] == 1:
                    if abs(P[j]) in CHARGED: prongs.append(j)
                elif S[j] == 2: stack.extend(D[b0[j]:e0[j]])
            kinds = [CHARGED[abs(P[j])] for j in prongs]
            if len(prongs) == 1: code = kinds[0]
            elif len(prongs) == 3 and all(k == 2 for k in kinds): code = 3
            else: code = 4
            res[key] = (code, prongs, it[0] if it else -1)
        out.append(res)
    return out


def one(path):
    h = {}
    def add(k, v): h[k] = h.get(k, 0) + v
    def h1(k, x, b):
        x = np.asarray(x, float); add(k, np.histogram(x[np.isfinite(x)], B[b])[0])
    def h2(k, x, y, bx, by):
        x, y = np.asarray(x, float), np.asarray(y, float); g = np.isfinite(x) & np.isfinite(y)
        add(k, np.histogram2d(x[g], y[g], [B[bx], B[by]])[0])
    def eff(k, x, mask, b):
        h1(k + "_den", x, b); h1(k + "_num", np.asarray(x)[mask], b)

    t = uproot.open(path)["events"]
    n = t.num_entries
    # One column at a time: arrays() does not take the dotted names in an RNTuple file.
    a = {b: t[b].array() for b in ["MCParticles.PDG", "MCParticles.generatorStatus", "MCParticles.mass",
                               "MCParticles.momentum.x", "MCParticles.momentum.y", "MCParticles.momentum.z",
                               "MCParticles.daughters_begin", "MCParticles.daughters_end", "_MCParticles_daughters.index",
                               "ReconstructedChargedParticles.momentum.x", "ReconstructedChargedParticles.momentum.y",
                               "ReconstructedChargedParticles.momentum.z", "ReconstructedChargedParticles.PDG",
                               "_ReconstructedChargedParticleAssociations_rec.index", "_ReconstructedChargedParticleAssociations_sim.index",
                               "ForwardRomanPotRecLabFrameParticles.momentum.x", "ForwardRomanPotRecLabFrameParticles.momentum.y",
                               "ForwardRomanPotRecLabFrameParticles.momentum.z",
                               "B0TrackerCKFTrackParameters.theta", "B0TrackerCKFTrackParameters.phi", "B0TrackerCKFTrackParameters.qOverP"]}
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
    rec, sim = a["_ReconstructedChargedParticleAssociations_rec.index"], a["_ReconstructedChargedParticleAssociations_sim.index"]
    def match(i):
        return ak.to_numpy(ak.fill_none(ak.firsts(rec[sim == ak.Array(i)]), -1))
    RC = "ReconstructedChargedParticles"

    cl = classify(pdg.tolist(), st.tolist(), a["MCParticles.daughters_begin"].tolist(), a["MCParticles.daughters_end"].tolist(),
                  a["_MCParticles_daughters.index"].tolist())
    cm = np.array([c["m"][0] for c in cl]); cp = np.array([c["p"][0] for c in cl])
    itm = np.array([c["m"][2] for c in cl]); itp = np.array([c["p"][2] for c in cl])
    add("n_events", n); add("n_truth_ok", int(((itm >= 0) & (itp >= 0)).sum()))
    # every charged prong, flat over events: event number, generated index, kind (0 e, 1 mu, 2 hadron)
    ev = np.array([e for e, c in enumerate(cl) for k in "mp" for _ in c[k][1]], int)
    gi = np.array([j for c in cl for k in "mp" for j in c[k][1]], int)
    allmatched = np.ones(n, bool)
    # per-prong match, done one "slot" at a time so the per-event helpers can be reused
    slots = max([len(c["m"][1]) + len(c["p"][1]) for c in cl] + [1])
    per = np.full((n, slots), -1); 
    for e, c in enumerate(cl):
        pr = c["m"][1] + c["p"][1]; per[e, :len(pr)] = pr
    for s_ in range(slots):
        i = per[:, s_]; has = i >= 0
        if not has.any(): continue
        r = match(i); v = vec("MCParticles", i); kind = np.array([CHARGED.get(abs(int(x)), -1) if np.isfinite(x) else -1 for x in take(pdg, i)])
        rp_ = np.abs(take(a[RC + ".PDG"], r)); m = has & (r >= 0)
        allmatched &= ~has | (r >= 0)
        rv = vec(RC, r, 0.0)
        for kc, nm, good in ((0, "e", (11,)), (1, "mu", (13,)), (2, "h", (211, 321))):
            g = has & (kind == kc)
            h2("mc_etap_" + nm, eta(v)[g], p3(v)[g], "eta", "p")
            eff("eff_" + nm + "_eta", eta(v)[g], (r >= 0)[g], "eta"); eff("eff_" + nm + "_p", p3(v)[g], (r >= 0)[g], "p")
            gm = g & m
            eff("pid_" + nm + "_p", p3(v)[gm], np.isin(rp_[gm], good), "p"); eff("pid_" + nm + "_eta", eta(v)[gm], np.isin(rp_[gm], good), "eta")
            h2("res_p_eta_" + nm, eta(v)[gm], ((p3(rv) - p3(v)) / p3(v))[gm], "eta", "res")

    # beams, scattered electron, proton
    ibe, ibp = pick((pdg == 11) & (st == 4)), pick((pdg == 2212) & (st == 4))
    ie, ip = pick((pdg == 11) & (st == 1) & (idx < 5)), pick((pdg == 2212) & (st == 1))
    k, P, k1, P1 = vec("MCParticles", ibe), vec("MCParticles", ibp), vec("MCParticles", ie), vec("MCParticles", ip)
    q = k - k1; Q2 = -dot(q, q); mt = -dot(P - P1, P - P1)
    with np.errstate(all="ignore"): lq2 = np.log10(Q2)
    tm, tp = vec("MCParticles", itm), vec("MCParticles", itp)
    h1("mc_mtt", np.sqrt(np.abs(dot(tm + tp, tm + tp))), "mtt"); h1("mc_t", mt, "t"); h1("mc_lq2", lq2, "lq2")
    has_e = match(ie) >= 0
    def first(name): return ak.to_numpy(ak.fill_none(ak.firsts(a[name]), np.nan)).astype(float)
    rx, ry, rz = (first("ForwardRomanPotRecLabFrameParticles.momentum." + c) for c in "xyz")
    P_rp = np.stack([np.sqrt(rx**2 + ry**2 + rz**2 + MP**2), rx, ry, rz], axis=1); has_rp = np.isfinite(rz)
    qop = a["B0TrackerCKFTrackParameters.qOverP"]; pos = qop > 0
    bq = ak.to_numpy(ak.fill_none(ak.firsts(qop[pos]), np.nan)).astype(float)
    with np.errstate(all="ignore"): bp = 1 / bq
    has_b0 = np.isfinite(bq) & (bp > 0.4 * p3(P)) & ~has_rp
    has_p = has_rp | has_b0
    eff("eff_scat_lq2", lq2, has_e, "lq2")
    eff("eff_rp_t", mt, has_rp, "t"); eff("eff_b0_t", mt, has_b0, "t"); eff("eff_p_t", mt, has_p, "t")
    tr = -dot(P - P_rp, P - P_rp); h1("res_t_rp", ((tr - mt) / mt)[has_rp], "rest"); h1("rec_t_rp", tr[has_rp], "t")

    # decay topologies: code of tau- times 5 plus code of tau+
    topo = cm * 5 + cp
    h1("topo_gen", topo, "topo"); h1("topo_rec", topo[allmatched], "topo"); h1("topo_rec_p", topo[allmatched & has_p], "topo")
    h1("topo_rec_p_e", topo[allmatched & has_p & has_e], "topo")

    # one-prong on both sides: the two charged prongs
    one1 = (cm < 3) & (cp < 3)
    i1 = np.array([c["m"][1][0] if o else -1 for c, o in zip(cl, one1)]); i2 = np.array([c["p"][1][0] if o else -1 for c, o in zip(cl, one1)])
    v1, v2 = vec("MCParticles", i1), vec("MCParticles", i2); r1, r2 = match(i1), match(i2)
    w1, w2 = vec(RC, r1, 0.0), vec(RC, r2, 0.0); both = one1 & (r1 >= 0) & (r2 >= 0)
    def pairvars(x, y):
        s = x + y; m = np.sqrt(np.abs(dot(s, s))); pt = np.hypot(s[:, 1], s[:, 2])
        dphi = np.abs(np.arctan2(x[:, 2], x[:, 1]) - np.arctan2(y[:, 2], y[:, 1])); dphi = np.where(dphi > np.pi, 2 * np.pi - dphi, dphi)
        return m, pt, 1 - dphi / np.pi
    gm_, gpt, gaco = pairvars(v1, v2); rm_, rpt, raco = pairvars(w1, w2)
    h1("mc_mvis", gm_[one1], "mvis"); h1("mc_ptvis", gpt[one1], "ptp"); h1("mc_aco", gaco[one1], "aco")
    h1("rec_mvis", rm_[both], "mvis"); h1("rec_ptvis", rpt[both], "ptp"); h1("rec_aco", raco[both], "aco")
    h1("res_mvis", ((rm_ - gm_) / gm_)[both], "res"); h2("mvis_rec_mc", gm_[both], rm_[both], "mvis", "mvis")
    eff("eff_pair_mvis", gm_[one1], both[one1], "mvis")
    # fraction of the tau pair's energy carried by the two prongs
    h1("mc_visfrac", ((v1[:, 0] + v2[:, 0]) / (tm[:, 0] + tp[:, 0]))[one1], "frac")
    add("n_1x1", int(one1.sum())); add("n_1x1_rec", int(both.sum())); add("n_1x1_rec_p", int((both & has_p).sum()))
    add("n_rp", int(has_rp.sum())); add("n_b0", int(has_b0.sum())); add("n_scat", int(has_e.sum())); add("n_allprongs", int(allmatched.sum()))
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
    print(out, {k_: int(v) for k_, v in tot.items() if k_.startswith("n_") and np.ndim(v) == 0})


if __name__ == "__main__":
    main()
