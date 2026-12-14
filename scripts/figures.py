"""Figures for public and synthetic examples."""
import matplotlib.pyplot as plt


from scripts.tert_evidence import promoter_calls
from scripts.evidence_graph import evidence

INK, TEAL, RUST, GREY, RULE = "#142e40", "#006e67", "#a34620", "#475f6d", "#ccd9db"


def graph_figure(db):
    """Only public call counts and published evidence can enter this figure."""
    result = evidence(db)
    calls = promoter_calls(db)
    matches = {r["call_id"] for r in result["matches"] if r["rel"] == "MATCHES_ALLELE"}
    if not matches or matches != {c["call_id"] for c in calls if c["alt"]=="A"}:
        raise ValueError("Recheck the curated coordinates and public results")
    paper = {r["endpoint"]: r for r in result["studies"]}
    expr = paper["expression"]
    path = result["pathways"][0]
    ids = {}
    calls.sort(key=lambda c: (c["alt"],c["patient_key"],c["study"]))
    for c in calls:
        ids.setdefault(c["patient_key"],chr(65+len(ids)))
    if (len(calls),len(ids),len(matches)) != (4,3,2):
        raise ValueError("This layout is for the fixed four-call snapshot")
    fig, ax = plt.subplots(figsize=(12,6.45))
    fig.subplots_adjust(0,0,1,1)
    ax.set(xlim=(0,1),ylim=(0,1))
    ax.axis("off")
    def label(x,y,txt,size=11,color=INK,bold=False,ha="left"):
        ax.text(x,y,txt,color=color,fontsize=size,weight="bold" if bold else "normal",ha=ha,va="center")
    def line(x1,y1,x2,y2,color=RULE,lw=1.2):
        ax.plot([x1,x2],[y1,y2],color=color,lw=lw,zorder=0,solid_capstyle="round")
    label(.036,.935,"Four TERT promoter calls resolve to three patient IDs",21,INK,True)
    label(.037,.862,"cBioPortal    /    GRCh37 chr5 position 1,295,228    /    C228T corresponds to genomic G → A",12,GREY)
    for x,t in [(.036,"GENOMIC ALLELE"),(.312,"SAMPLE HISTOLOGY"),(.65,"LINKED ID"),(.793,"C228T MATCH")]:
        label(x,.769,t,10,GREY,True)
    line(.036,.728,.962,.728)
    for i,c in enumerate(calls):
        y=.662-i*.092
        match=c["call_id"] in matches
        tone=TEAL if match else RUST
        if i%2==0:
            label(.036,y-.046,"G → "+c["alt"],18,tone,True)
            line(.14,y-.046,.19,y-.046,tone,1.75)
            line(.19,y,.19,y-.092,tone,1.75)
        line(.19,y,.292,y,tone,1.75)
        ax.scatter(.292,y,s=68,c=tone,edgecolors="white",zorder=3)
        hist={"CPC":"Carcinoma","CPP":"Papilloma"}[c["histology"]]
        label(.312,y,f'{hist} ({c["histology"]})',12,INK)
        end=y if match else .432
        line(.51,y,.651,end,tone,1.75)
        if match or i==2:
            ax.scatter(.661,end,s=115,c=tone,edgecolors="white",zorder=3)
            label(.682,end,ids[c["patient_key"]],13,tone,True)
            label(.795,end,"Yes" if match else "Different allele",12,tone,True)
    line(.036,.328,.962,.328)
    mislabeled = [ids[c["patient_key"]] for c in calls if c["call_id"] in matches and c["any_acpp"] and c["histology"]!="ACPP"]
    if mislabeled!=["A"]:
        raise ValueError("Review the cross-study diagnosis check")
    label(.036,.276,"Atypical CPP appears on a different record for A. Both G → A samples are coded CPP.",12,INK,True)
    label(.036,.209,f'{path["gene"]}    →    {path["uniprot"]}    →    {path["pathway"]}  ({path["reactome"]})',11,TEAL)
    label(.036,.141,f'Published cohort    /    TERT RNA was higher in promoter-mutant tumors ({expr["value"]} vs {expr["comparison"]} normalized counts).',11,INK)
    label(.036,.073,f'{expr["citation"]}  ·  {expr["location"].replace("Results and ","")}  ·  C228T and C250T grouped together',9.5,GREY)
    label(.036,.030,"Matching MSK IDs are linked across studies. Assay coverage is unknown. Counts do not estimate prevalence.",9.5,GREY)
    return fig


def learning_curve(results):
    """Distinct training sizes, equally spaced for the closely spaced small runs."""
    fig,ax=plt.subplots(figsize=(10,4.5))
    fig.subplots_adjust(left=.084,right=.95,bottom=.24,top=.75)
    steps=sorted(results)
    values=[100*results[n] for n in steps]
    ax.plot(range(len(steps)),values,lw=2.5,color=TEAL,marker='o',ms=8)
    ax.set_xticks(range(len(steps)), ['Base' if n==0 else f'{n:,}' for n in steps])
    ax.set_ylim(0,110)
    ax.set_yticks(range(0,101,25),[f'{v}%' for v in range(0,101,25)])
    ax.spines[:].set_visible(False)
    ax.set_axisbelow(True)
    ax.tick_params(colors=GREY,length=0,pad=8)
    ax.grid(axis='y',color=RULE,lw=.7)
    for i,y in enumerate(values):
        ax.annotate(f'{y:g}%',(i,y),xytext=(0,11),textcoords='offset points',
                    ha='center',weight='bold',color=INK,fontsize=11)
    fig.text(.035,.91,'Qwen3.5 4B on the same 40 synthetic development reports',color=INK,size=17,weight='bold')
    fig.text(.036,.835,'Exact report matches across four domains   /   Supervised LoRA, two epochs per training run',color=GREY,size=11)
    ax.set_xlabel('Training reports per run (categorical spacing)',color=GREY,labelpad=10)
    fig.text(.035,.033,'The final two runs differ by one report. Training size and optimizer steps increased together.',size=10,color=GREY)
    return fig


def style(ax):
    ax.set_axisbelow(True)
    ax.grid(axis='y', color=RULE, linewidth=.8)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=7, colors=GREY)


def training_loss(losses):
    import statistics
    means = [statistics.mean(losses[i:i+100]) for i in range(0,len(losses),100)]
    reduction = [100*(1-v/means[0]) for v in means]
    fig, ax = plt.subplots(figsize=(10,3.8))
    fig.subplots_adjust(left=.085,right=.97,top=.78,bottom=.18)
    style(ax)
    ax.plot(range(100,len(losses)+1,100), reduction, color=TEAL,lw=2.4)
    ax.axvline(2000,ls='--',color=GREY,lw=1)
    ax.set_ylim(-3,100)
    ax.set_yticks(range(0,101,25),[f'{v}%' for v in range(0,101,25)])
    ax.set_xticks([100,1000,2000,3000,4000])
    ax.set_xlabel('Training step',color=GREY)
    fig.text(.035,.90,'Reduction in mean training loss relative to the first 100 steps',
             fontsize=16,weight='bold',color=INK)
    fig.text(.035,.818,'Each point covers 100 updates. The dashed line separates the two passes through the data.',color=GREY,fontsize=11)
    return fig


def holdout(scores):
    fig,ax=plt.subplots(figsize=(10,4.25))
    fig.subplots_adjust(left=.085,right=.97,top=.75,bottom=.13)
    style(ax)
    tasks=['molecular','pathology','therapy','imaging']
    for model,offset,color,label in [('base',-.18,GREY,'Base'),('joint2000',.18,TEAL,'Fine-tuned')]:
        vals=[scores[model][k]['exact'] for k in tasks]
        bars=ax.bar([i+offset for i in range(4)],vals,.32,color=color,label=label)
        ax.bar_label(bars,padding=4,color=INK,weight='bold')
    ax.set_ylim(0,53)
    ax.set_xticks(range(4),[t.title() for t in tasks])
    ax.legend(frameon=False,loc='lower right',bbox_to_anchor=(1,1.015),ncol=2)
    fig.text(.035,.90,'Fine-tuning improved exact matches most on fictional pathology reports',
             fontsize=15,weight='bold',color=INK)
    fig.text(.035,.80,'Exact matches out of 50 per task',color=GREY,fontsize=11)
    return fig
