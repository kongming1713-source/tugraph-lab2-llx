import csv
import time
from collections import Counter
import networkx as nx
from neo4j import GraphDatabase

driver = GraphDatabase.driver(
    "bolt://localhost:7687",
    auth=("admin", "73@TuGraph")
)
session = driver.session(database="作业二_llx")

# 1. 通过 Bolt 读取节点：利用节点属性字典提取编号与标签
nid_to_txid, labels = {}, {}
for rec in session.run("MATCH (n:tx) RETURN id(n) AS nid, n"):
    props = dict(rec["n"])
    # 取节点字典中除 label 外的交易编号键，避免点号访问大小写兼容问题
    key = next(k for k in props if k != "label")
    nid_to_txid[rec["nid"]] = int(props[key])
    labels[rec["nid"]] = int(props["label"])

# 2. 读取 FLOW 有向边并构建 NetworkX 有向图
edges = session.run(
    "MATCH (a:tx)-[:FLOW]->(b:tx) RETURN id(a) AS src, id(b) AS dst"
).data()
G = nx.DiGraph()
G.add_nodes_from(nid_to_txid)
G.add_edges_from((r["src"], r["dst"]) for r in edges)
print(f"图规模: {G.number_of_nodes()} 点, {G.number_of_edges()} 边")

# 3. 计算 PageRank
t0 = time.time()
pr = nx.pagerank(G, alpha=0.85, max_iter=100, tol=1e-6)
print(f"计算耗时 {time.time()-t0:.1f}s，分数总和={sum(pr.values()):.6f}")

# 4. 排名统计与结果导出
ranked = sorted(pr.items(), key=lambda x: x[1], reverse=True)
indeg_ranked = sorted(G.in_degree(), key=lambda x: x[1], reverse=True)
top100_pr = {n for n, _ in ranked[:100]}
top100_in = {n for n, _ in indeg_ranked[:100]}

print("===== PageRank Top 20 =====")
for i, (n, score) in enumerate(ranked[:20], 1):
    print(f"{i:2d}. txId={nid_to_txid[n]} pr={score:.8f} "
          f"label={labels[n]} 入度={G.in_degree(n)} 出度={G.out_degree(n)}")

for N in (100, 1000):
    c = Counter(labels[n] for n, _ in ranked[:N])
    print(f"Top {N} 标签分布: 非法(1)={c[1]}, 合法(2)={c[2]}, 未知(3)={c[3]}")
print("Top100重合入度榜节点数:", len(top100_pr & top100_in))

with open("pagerank_results.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["txId", "pagerank", "in_degree", "out_degree", "label"])
    for n, score in ranked:
        w.writerow([nid_to_txid[n], score, G.in_degree(n), G.out_degree(n), labels[n]])

session.close()
driver.close()
