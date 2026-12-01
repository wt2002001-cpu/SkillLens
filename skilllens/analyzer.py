"""确定性预算与双语 TF-IDF 体检。docs/js/analyzer.js 使用相同规则。"""

import math
import re
from collections import Counter, defaultdict
from itertools import combinations

from .config import DEFAULT_SETTINGS


CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]")
WORD = re.compile(r"[A-Za-z0-9_'-]+")
STOP = set("""the and for with from that this into your have will when what where which while
about after before between through under over also only more most some such than then them they
their there these those use used using uses skill skills agent agents tool tools help helps helper
support supports supported based workflow workflows task tasks data file files local mode make
build create run runs work works working can may not are was were has had but all any one two
new via per etc 用于 适用 支持 进行 处理 相关 提供 自动 智能 工具 技能 任务 基于 以及 可以 需要 使用
场景 模式 系统 帮助 用户 能够 实现 完成 或者 并且 通过 针对 包含 包括 主要 常见 快速 高效 一键
本地 平台 文件 数据 内容 结果 输出 输入 生成 管理""".split())
DUPLICATE_ADVICE = "检测到多个目录同时启用了同名 Skill，建议仅保留主目录版本并停用其余副本。"


def estimate_tokens(text):
    if not text.strip():
        return 0
    rest, cjk = CJK.subn(" ", text)
    rest, words = WORD.subn("", rest)
    other = len(re.sub(r"\s", "", rest))
    # 以十分之一 Token 计数，避免浮点误差影响向上取整。
    return max(1, (10 * cjk + 13 * words + 5 * other + 9) // 10)


def metadata(name, description):
    return dict(name_chars=len(name), desc_chars=len(description),
                meta_chars=len(name) + len(description) + 16,
                est_tokens=estimate_tokens(name + " " + description) + 6)


def order_key(s):
    return s["root_order"], s["folder_name"].lower(), s["id"]


def terms(text):
    for word in re.findall("[a-z][a-z0-9-]{1,}", text.lower()):
        parts = [word] + (word.split("-") if "-" in word else [])
        yield from (part for part in parts if len(part) >= 2 and part not in STOP)
    for phrase in re.findall(r"[\u4e00-\u9fff]{2,}", text):
        yield from (phrase[i:i + 2] for i in range(len(phrase) - 1) if phrase[i:i + 2] not in STOP)


def rounded(value, places):
    scale = 10 ** places
    return math.floor(value * scale + 0.5) / scale


def select(row, keys):
    return {key: row[key] for key in keys.split()}


def conflict_report(skills, enabled):
    names = defaultdict(list)
    for s in enabled:
        names[s["name"].strip().lower()].append(s)
    duplicates = []
    for group in names.values():
        if len(group) < 2:
            continue
        group_id = "duplicate:" + group[0]["id"]
        duplicates.append(dict(id=group_id, name=group[0]["name"], severity="high",
                               skill_ids=[s["id"] for s in group],
                               roots=list(dict.fromkeys(s["root_label"] for s in group)),
                               recommendation=DUPLICATE_ADVICE))
        for s in group:
            s["conflict_ids"].append(group_id)

    # IDF 的语料含停用项，参与相似度配对的只有启用项。
    counts = {}
    frequency = Counter()
    for s in skills:
        counts[s["id"]] = weights = Counter(terms(s["description"]))
        for word in terms(s["name"]):
            weights[word] += 2
        frequency.update(weights.keys())
    idf = {t: math.log((len(skills) + 1) / (df + 1)) + 1 for t, df in frequency.items()}
    vectors = {}
    for s in enabled:
        v = {t: (1 + math.log(n)) * idf[t] for t, n in counts[s["id"]].items()}
        vectors[s["id"]] = v, math.sqrt(sum(w * w for w in v.values()))

    parents = list(range(len(enabled)))

    def find(i):
        while i != parents[i]:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    edges = []
    for i, j in combinations(range(len(enabled)), 2):
        a, b = enabled[i], enabled[j]
        if a["name"].strip().lower() == b["name"].strip().lower():
            continue
        va, na = vectors[a["id"]]
        vb, nb = vectors[b["id"]]
        shared = va.keys() & vb.keys()
        if not shared:
            continue
        score = sum(va[t] * vb[t] for t in sorted(shared)) / (na * nb)
        if score >= 0.36 or (score >= 0.24 and len(shared) >= 2):
            parents[find(j)] = find(i)
            edges.append((i, score, shared))

    connected = defaultdict(list)
    for i, s in enumerate(enabled):
        connected[find(i)].append(s)
    evidence = {}
    for i, score, shared in edges:
        key = find(i)
        maximum, words = evidence.get(key, (0, set()))
        words.update(shared)
        evidence[key] = max(maximum, score), words
    overlaps = []
    for key, (score, words) in evidence.items():
        group = connected[key]
        group_id = "overlap:" + group[0]["id"]
        shared = sorted(words, key=lambda t: (-idf[t], t))[:5]
        heavy = max(group, key=lambda s: s["meta_chars"])
        advice = (f"共享触发词「{'、'.join(shared)}」。建议优先停用开销较大的「{heavy['name']}」"
                  f"（{heavy['est_tokens']} tokens），或在描述中注明各自适用的任务。")
        overlaps.append(dict(id=group_id, severity="high" if score >= 0.42 else "medium",
                             similarity_score=rounded(min(1, score), 4), skill_ids=[s["id"] for s in group],
                             skill_names=[s["name"] for s in group], shared_terms=shared,
                             members=[select(s, "id name root_label meta_chars est_tokens") for s in group],
                             recommendation=advice))
        for s in group:
            s["conflict_ids"].append(group_id)
    overlaps.sort(key=lambda g: (-g["similarity_score"], g["id"]))
    return dict(exact_duplicates=duplicates, overlap_groups=overlaps,
                total_conflict_groups=len(duplicates) + len(overlaps),
                affected_skill_ids=[s["id"] for s in enabled if s["conflict_ids"]])


def analyze(records, settings=None):
    settings = {**DEFAULT_SETTINGS, **(settings or {})}
    unit = settings["budget_unit"]
    limit = settings["budget_limit_" + unit]
    cost = "meta_chars" if unit == "chars" else "est_tokens"
    skills = []
    by_root = {}
    used = chars = tokens = 0
    for record in sorted(records, key=order_key):
        s = {**record, **metadata(record["name"], record["description"]), "conflict_ids": [],
             "is_token_killer": False, "truncation_risk": False, "cumulative_cost": 0}
        skills.append(s)
        root = by_root.setdefault(s["root_id"], dict(root_id=s["root_id"], root_label=s["root_label"],
                                                     total=0, enabled=0, meta_chars=0, est_tokens=0))
        root["total"] += 1
        if s["enabled"]:
            used += s[cost]
            chars += s["meta_chars"]
            tokens += s["est_tokens"]
            root["enabled"] += 1
            root["meta_chars"] += s["meta_chars"]
            root["est_tokens"] += s["est_tokens"]
            s.update(cumulative_cost=used, truncation_risk=used > limit,
                     is_token_killer=(s["desc_chars"] >= settings["token_killer_chars"] or
                                      s["est_tokens"] >= settings["token_killer_tokens"]))
    enabled = [s for s in skills if s["enabled"]]
    killers = [s["id"] for s in enabled if s["is_token_killer"]]
    risks = [s["id"] for s in enabled if s["truncation_risk"]]
    ratio = used / max(1, limit)
    top = sorted(enabled, key=lambda s: -s["meta_chars"])[:8]
    budget = dict(**settings, budget_limit=limit, total_skills=len(skills), enabled_count=len(enabled),
                  disabled_count=len(skills) - len(enabled), total_meta_chars=chars, total_est_tokens=tokens,
                  total_used=used, usage_ratio=rounded(ratio, 4), usage_percent=rounded(ratio * 100, 1),
                  status="healthy" if ratio < 0.75 else "warning" if ratio < 0.95 else "critical",
                  token_killer_ids=killers, token_killer_count=len(killers), truncation_risk_ids=risks,
                  truncated_count=len(risks), per_root_breakdown=list(by_root.values()),
                  top_consumers=[select(s, "id name root_label meta_chars est_tokens desc_chars is_token_killer truncation_risk") for s in top],
                  ordered_enabled_ids=[s["id"] for s in enabled])
    return dict(skills=skills, budget=budget, conflicts=conflict_report(skills, enabled))
