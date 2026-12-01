"""Exact discrete tail likelihood, discrete KS and CSN semiparametric bootstrap."""
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize, minimize_scalar
from scipy.special import zeta, log_ndtr


def fit(values: np.ndarray) -> dict:
    """Search all distinct positive cutoffs with at least two distinct tail values."""
    x, counts = np.unique(values[values > 0], return_counts=True)
    n = counts[::-1].cumsum()[::-1]
    logsum = (counts * np.log(x))[::-1].cumsum()[::-1]
    best = None
    for i, cutoff in enumerate(x[:-1]):
        k = int(cutoff)
        avg = logsum[i] / n[i]
        # Scale the normalizer for extreme exponents where zeta alone underflows.
        def cost(a: float) -> float:
            z = zeta(a,k)
            if z > 1e-250:
                return np.log(z) + a * avg
            grid = np.arange(k, k + max(50, int(80*k/a)) + 1)
            return np.log(np.exp(-a * np.log(grid/k)).sum()) + a*(avg-np.log(k))
        high = max(4., 2 + 2/(avg-np.log(k)))
        opt = minimize_scalar(cost, bounds=(1+1e-9,high), method="bounded",
                              options={"xatol":1e-8})
        if not opt.success:
            raise ArithmeticError(opt.message)
        a = opt.x
        obs = x[i:]
        emp = n[i:] / n[i]
        # Both sides of each empirical jump capture gaps in integer support.
        if zeta(a,k) > 1e-250:
            before = zeta(a,obs) / zeta(a,k)
            after = zeta(a,obs+1) / zeta(a,k)
        else:
            end = max(k+50, k+int(80*k/a)+1)
            grid = np.arange(k,end+1)
            mass = np.exp(-a*np.log(grid/k))
            surv = np.r_[mass[::-1].cumsum()[::-1]/mass.sum(),0.]
            before = surv[np.minimum(obs-k,len(mass))]
            after = surv[np.minimum(obs+1-k,len(mass))]
        ks = max(abs(emp-before).max(), abs(emp-counts[i:]/n[i]-after).max())
        if best is None or ks < best["ks"]:
            best = dict(k_min=k,gamma=float(a),ks=float(ks),tail_n=int(n[i]))
    if best is None:
        raise ValueError("A discrete tail needs at least two distinct positive values")
    return best


def simulate_tail(rng: np.random.Generator, size: int, k: int, gamma: float) -> np.ndarray:
    """Sample the exact integer law by rejection from a rounded continuous Pareto."""
    chunks = []
    while size:
        proposal = np.floor((k-.5)*(1+rng.pareto(gamma-1,size))+.5)
        # Integral of x^-gamma over the rounding bin bounds its midpoint mass.
        lo = proposal-.5
        logratio = (np.log(gamma-1) - np.log(proposal)
                    + (gamma-1)*np.log(lo/proposal)
                    - np.log(-np.expm1((1-gamma)*np.log1p(1/lo))))
        chosen = proposal[np.log(rng.random(size)) < logratio].astype(np.int64)
        chunks.append(chosen)
        size -= len(chosen)
    return np.concatenate(chunks) if chunks else np.empty(0,dtype=int)


def compare(tail: np.ndarray, k: int, a: float) -> dict:
    """Compare conditional log likelihoods on identical integer support."""
    x,c = np.unique(tail,return_counts=True)
    ll_pl = float(c @ (-a*np.log(x)-np.log(zeta(a,k))))
    p = 1/(1+np.mean(tail-k))
    ll_exp = float(c @ (np.log(p)+(x-k)*np.log1p(-p)))
    lo, hi = np.log(x-.5), np.log(x+.5)
    def nll(theta: np.ndarray) -> float:
        mu, logsigma = theta
        sd = np.exp(logsigma)
        low = log_ndtr((mu-lo)/sd)
        upper = log_ndtr((mu-hi)/sd)
        with np.errstate(divide="ignore",invalid="ignore"):
            terms = low + np.log(-np.expm1(upper-low)) - log_ndtr((mu-np.log(k-.5))/sd)
        return -float(c @ terms) if np.isfinite(terms).all() else 1e100
    opts = [minimize(nll,start,method="Nelder-Mead",options={"maxiter":3000})
            for start in ((np.log(k),0.),(np.log(k)-3,1.))]
    sol = min(opts,key=lambda t:t.fun)
    return dict(pl_loglik=ll_pl,exp_loglik=ll_exp,lognormal_loglik=-sol.fun,
                geometric_p=p,lognormal_mu=sol.x[0],lognormal_sigma=np.exp(sol.x[1]),
                lognormal_converged=bool(sol.success),delta_aic_exp_minus_pl=2*(ll_pl-ll_exp),
                delta_aic_lognormal_minus_pl=2+2*(ll_pl+sol.fun))


def bootstrap(values: np.ndarray, reps: int, seed: int, cache: Path) -> dict:
    """Refit cutoff and exponent on each full synthetic sample, including the empirical body."""
    values = np.sort(values)
    key = hashlib.sha256(values.tobytes()+Path(__file__).read_bytes()+f"{reps},{seed}".encode()).hexdigest()
    file = cache / (key+".json")
    if file.exists():
        return json.loads(file.read_text())
    rng = np.random.default_rng(seed)
    observed = fit(values)
    k,a,count = (observed[s] for s in ("k_min","gamma","tail_n"))
    body = values[values<k]
    distances = []
    for _ in range(reps):
        n = rng.binomial(len(values),count/len(values))
        sample = np.r_[rng.choice(body,len(values)-n), simulate_tail(rng,n,k,a)]
        distances.append(fit(sample)["ks"])
    exceed = int(np.sum(np.array(distances)>=observed["ks"]))
    p = exceed/reps
    result = dict(**observed,tail_pct=100*count/len(values),reps=reps,seed=seed,
                  exceedances=exceed,p_boot=p,mc_se=np.sqrt(p*(1-p)/reps),
                  **compare(values[values>=k],k,a))
    cache.mkdir(parents=True,exist_ok=True)
    tmp = file.with_suffix(".tmp")
    tmp.write_text(json.dumps(result))
    tmp.replace(file)
    return result

