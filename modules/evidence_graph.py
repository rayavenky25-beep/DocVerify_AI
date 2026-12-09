import base64
import io
import networkx as nx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def build_evidence_graph_base64(result: dict) -> str:
    G = nx.DiGraph()
    verdict = result["verdict"]
    root_label = f"VERDICT\n{verdict.split('—')[0].strip()}\n({result['trust_score']}%)"
    G.add_node(root_label, color="#16a34a" if result["badge"] == "success" else "#dc2626")

    for chk in result["checks"]:
        node_label = f"{chk['id']}: {chk['status']}"
        color = "#22c55e" if chk["status"] == "PASS" else ("#f59e0b" if chk["status"] == "WARN" else "#ef4444")
        G.add_node(node_label, color=color)
        G.add_edge(node_label, root_label)

    fig, ax = plt.subplots(figsize=(9, 4.6), dpi=130)
    pos = nx.spring_layout(G, seed=42, k=0.95)
    colors = [G.nodes[n]["color"] for n in G.nodes]
    nx.draw_networkx_edges(G, pos, ax=ax, edge_color="#94a3b8", arrows=True, arrowsize=14, width=1.4)
    nx.draw_networkx_nodes(G, pos, ax=ax, node_color=colors, node_size=1550, alpha=0.92)
    nx.draw_networkx_labels(G, pos, ax=ax, font_size=7.5, font_weight="bold", font_color="#ffffff")
    ax.set_title("DocVerify AI — Forensic & Registry Evidence Graph", fontsize=11, fontweight="bold", color="#0f172a")
    ax.axis("off")
    plt.tight_layout()

    buf = io.BytesIO()
    plt.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("utf-8")
