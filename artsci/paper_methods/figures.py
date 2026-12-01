"""Publication figures for the full projection, LCC and group networks."""
import random
from pathlib import Path

import igraph as ig
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.colors import LogNorm
import networkx as nx
import numpy as np
import pandas as pd
from scipy.special import zeta

from .metrics import DEGREES

BLUE, ORANGE = "#176981","#ca6337"
plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,
                     "svg.fonttype":"none","figure.constrained_layout.use":True})


def save(fig: plt.Figure, folder: Path, name: str, dpi: int = 240) -> None:
    """Export a high-resolution PNG and a scalable, searchable SVG."""
    fig.savefig(folder/(name+".png"),dpi=dpi)
    fig.savefig(folder/(name+".svg"))
    plt.close(fig)


def layout(g: nx.DiGraph, seed: int) -> np.ndarray:
    """Compute a deterministic grid-accelerated force layout, used only for drawing."""
    nodes = list(g)
    if len(nodes)==1:
        return np.zeros((1,2))
    ix = {n:i for i,n in enumerate(nodes)}
    graph = ig.Graph(n=len(nodes),edges=[(ix[u],ix[v]) for u,v in g.edges],directed=False)
    ig.set_random_number_generator(random.Random(seed))
    start = np.random.default_rng(seed).normal(size=(len(nodes),2))
    xy = np.asarray(graph.layout_fruchterman_reingold(seed=start.tolist(),niter=300,grid="auto").coords)
    return (xy-xy.mean(axis=0))/max(np.ptp(xy,axis=0).max(),1e-12)


def draw(ax, g: nx.DiGraph, xy: np.ndarray, sizes=4, color=BLUE, **kwargs):
    """Draw all edges as fine segments and all vertices at their assigned positions."""
    ix = {n:i for i,n in enumerate(g)}
    segs = np.array([[xy[ix[u]],xy[ix[v]]] for u,v in g.edges])
    if len(segs):
        ax.add_collection(LineCollection(segs,colors="#35515b",alpha=.15,linewidths=.27))
    art = ax.scatter(*xy.T,s=sizes,c=color,linewidths=0,**kwargs)
    ax.set_aspect("equal")
    ax.axis("off")
    return art


def networks(g: nx.DiGraph, lcc: nx.DiGraph, f: pd.DataFrame, out: Path, seed: int) -> None:
    """Separate isolates and small components so the full graph remains legible."""
    xy = layout(lcc,seed)
    components = sorted(nx.weakly_connected_components(g),key=lambda s:(-len(s),min(s)))
    fig,axes = plt.subplots(1,3,figsize=(15,6),gridspec_kw={"width_ratios":[1.7,1,1]})
    draw(axes[0],lcc,xy,1.7)
    axes[0].set_title(f"Largest component · {len(lcc):,} courses")
    small = [s for s in components[1:] if len(s)>1]
    cols = max(1,int(np.ceil(np.sqrt(len(small)))))
    for i,s in enumerate(small):
        sub = g.subgraph(sorted(s))
        pos = layout(sub,seed+i)*.86+[i%cols,-(i//cols)]
        draw(axes[1],sub,pos,1.3)
    axes[1].set_title(f"{len(small):,} other linked components")
    count = nx.number_of_isolates(g)
    idx = np.arange(count)
    cols = max(1,int(np.ceil(np.sqrt(count))))
    axes[2].scatter(idx%cols,-(idx//cols),s=.42,color="#637583",linewidths=0)
    axes[2].set_aspect("equal")
    axes[2].axis("off")
    axes[2].set_title(f"{count:,} isolated courses")
    fig.suptitle("University of Toronto Arts & Science  |  Possible prerequisite network")
    save(fig,out,"full_network")
    f = f.loc[list(lcc)]
    bc = f.betweenness.to_numpy()
    pr = f.pagerank_paper.to_numpy()
    for name,title in (("lcc","Largest connected component"),("pagerank","CPN PageRank"),
                       ("betweenness","Directed betweenness"),("combined","Betweenness and CPN PageRank")):
        fig,ax = plt.subplots(figsize=(9,8))
        sizes = 3 if name=="lcc" else 400*pr/pr.max() if name=="pagerank" else 500*bc/bc.max()
        # A separate neutral base layer shows positions of zero-betweenness courses.
        if name in ("betweenness","combined"):
            ax.scatter(*xy.T,s=1,color="#aab6b9",lw=0)
        if name=="combined":
            art = draw(ax,lcc,xy,sizes,pr,cmap="viridis",norm=LogNorm(vmin=1,vmax=pr.max()))
            fig.colorbar(art,ax=ax,shrink=.5,label="Paper-scale PageRank")
        else:
            draw(ax,lcc,xy,sizes,ORANGE if name=="betweenness" else BLUE)
        ax.set_title(title+"  |  UofT Arts & Science",loc="left")
        if name in ("pagerank","betweenness","combined"):
            foot = "Marker area ∝ PageRank" if name=="pagerank" else "Marker area ∝ betweenness · gray dots include zero scores"
            fig.text(.02,.015,foot,fontsize=9)
        save(fig,out,name)


def distributions(f: pd.DataFrame, fits: pd.DataFrame, out: Path) -> None:
    """Plot counts and unconditional CCDFs, scaling the fitted tail by the observed tail fraction."""
    fig,axes = plt.subplots(1,3,figsize=(13,4))
    cc,axs = plt.subplots(1,3,figsize=(13,4))
    for ax,b,col in zip(axes,axs,DEGREES):
        vals = f[col].to_numpy()
        k,c = np.unique(vals,return_counts=True)
        ax.vlines(k,0.8,c,color=BLUE,lw=1)
        ax.scatter(k,c,s=6,color=BLUE)
        ax.set(yscale="log",xlabel=col.replace("_"," ").capitalize(),ylabel="Courses")
        pos = k>0
        b.step(k[pos],(c[::-1].cumsum()[::-1]/len(f))[pos],where="pre",color=BLUE,label="Empirical")
        row = fits.loc[col]
        grid = np.arange(int(row.k_min),k[-1]+1)
        b.plot(grid,row.tail_n/len(vals)*zeta(row.gamma,grid)/zeta(row.gamma,row.k_min),
               color=ORANGE,lw=2,label="Discrete tail fit")
        b.set(xscale="log",yscale="log",xlabel=col.replace("_"," ").capitalize(),ylabel="Pr(K ≥ k)")
        b.set_title(f"Cutoff {row.k_min:.0f} · {sum(vals==0):,} zeros",fontsize=10)
        b.legend(frameon=False,fontsize=8)
    fig.suptitle("Degree frequencies  |  UofT Arts & Science largest component")
    cc.suptitle("Empirical survival and fitted power-law tails  |  UofT Arts & Science")
    save(fig,out,"degree_distributions")
    save(cc,out,"power_law_ccdfs")
    dec = f.groupby("total_degree")[["in_degree","out_degree"]].mean()
    fig,ax = plt.subplots(figsize=(9,4.8))
    ax.bar(dec.index,dec.out_degree,color=BLUE,label="Mean out-degree")
    ax.bar(dec.index,-dec.in_degree,color=ORANGE,label="Mean in-degree (below axis)")
    ax.axhline(0,color="#555",lw=.6)
    ax.set(xlabel="Observed total degree",ylabel="Mean contribution",title="Degree decomposition  |  UofT Arts & Science")
    ax.legend(frameon=False)
    save(fig,out,"degree_decomposition")
    fig,ax = plt.subplots(figsize=(7,5))
    ax.scatter(f.pagerank_paper,f.betweenness,s=8,alpha=.33,color=BLUE,lw=0)
    ax.set(xscale="log",yscale="symlog",xlabel="Paper-scale PageRank",ylabel="Unnormalized directed betweenness",
           title="Foundational courses and shortest-path bridges")
    ax.set_ylim(bottom=-.12)
    ax.text(.98,.04,f"{(f.betweenness==0).sum():,} courses at zero",ha="right",transform=ax.transAxes)
    save(fig,out,"centrality_scatter")


def hierarchy(frame: pd.DataFrame,out: Path) -> None:
    """Plot all courses by condensation stratum and catalogue course level."""
    fig,ax = plt.subplots(figsize=(11,5))
    tbl = pd.crosstab(frame.stratum,frame.level)
    tbl.plot.bar(stacked=True,ax=ax,width=.88,colormap="tab20c")
    ax.set(xlabel="Sink-based stratum of SCC block (S₁ first)",ylabel="Courses",
           title="Topological stratification  |  UofT Arts & Science largest component")
    ax.legend(title="Course level",bbox_to_anchor=(1,.98),loc="upper left",fontsize=8)
    save(fig,out,"topological_strata")


def group_plots(g: nx.DiGraph, mat: pd.DataFrame, name: str, out: Path) -> None:
    """Show complete labelled matrices and directed weighted group networks."""
    n = len(mat)
    side = max(8,n*.135)
    fig,ax = plt.subplots(figsize=(side+2,side))
    finite = mat.to_numpy()
    cap = np.max(finite[np.isfinite(finite)])
    palette = plt.get_cmap("viridis").copy()
    palette.set_over("#c64430")
    im = ax.imshow(np.where(np.isinf(finite),cap*1.1,finite),vmin=0,vmax=cap,cmap=palette,interpolation="none")
    ax.set_xticks(np.arange(n),mat.columns,rotation=90,fontsize=7)
    ax.set_yticks(np.arange(n),mat.index,fontsize=7)
    ax.set(xlabel="Receiving group",ylabel="Source of knowledge",title=f"UofT Arts & Science {name} interdependence")
    fig.colorbar(im,ax=ax,shrink=.5,label="Inverse surprisal (red = infinite)")
    save(fig,out,name+"_heatmap",180)
    fig,ax = plt.subplots(figsize=(12,11))
    if name=="division":
        pos = nx.circular_layout(g)
        labeled = list(g)
    else:
        xy = layout(g,221001)
        pos = dict(zip(g,xy))
        labeled = sorted(g,key=lambda n:(-g.degree(n),n))[:15]
    weights = np.array([g[u][v]["weight"] for u,v in g.edges])
    bound = max(weights[np.isfinite(weights)],default=1)
    widths = .3+2.5*np.minimum(weights,bound)/bound
    nx.draw_networkx_edges(g,pos,ax=ax,width=widths,arrows=True,arrowsize=7,
                           alpha=.18 if name=="area" else .45,edge_color=BLUE,
                           connectionstyle="arc3,rad=0.055",node_size=65)
    nx.draw_networkx_nodes(g,pos,ax=ax,node_size=22 if name=="area" else 80,node_color=ORANGE)
    for node in labeled:
        x,y = pos[node]
        ax.annotate(node,(x,y),xytext=(3,4),textcoords="offset points",fontsize=8,
                    bbox=dict(facecolor="white",edgecolor="none",alpha=.7,pad=.5))
    ax.set_title(f"Knowledge flow between {name} groups  |  UofT Arts & Science",loc="left")
    ax.axis("off")
    fig.text(.02,.02,"Arrows point to receivers · Width increases with inverse surprisal · All cross-group edges shown")
    save(fig,out,name+"_network")

