import json
from run_p179_live import D, P, tasks, beacons, versions, models


def render(rows):
    def get(t, v, m="Astra"):
        return next(
            (
                x
                for x in rows
                if x["task"] == t and x["version"] == v and x["model"] == models[m]
            ),
            None,
        )

    def pair(x):
        if x and not x["env"]:
            return "未交件"
        return f'{x["target_4env_pass"]}/{x["whole_book_ok"]}' if x else "—"

    def names(ts):
        return "、".join(ts) or "空集"

    v0, v1, v2 = versions
    miss = [t for t in tasks if not get(t, v0)["target_4env_pass"]]
    flips = [t for t in miss if get(t, v2)["target_4env_pass"]]
    gem = [x for x in rows if x["model"] == models["Gemini"]]
    lines = [
        "# P179 第五轮真机实测与政策提示消融",
        "",
        f"共 {len(rows)} 个槽位，Astra High {len(rows)-len(gem)} 次，Gemini Neon High {len(gem)} 次。每槽仅启动一次，限时 600 秒，交件 {sum(bool(x['env']) for x in rows)} 份。",
        "",
        "## Stage 0 单格政策提示",
        "",
        "表内双值按 target_4env_pass / whole_book_ok 排列。前者只移植目标公式，后者还要求结构和输入完好、目标外零改动、整簿四环境通过。",
        "",
        "|题目|历史来源|V0_Hidden|V0_Beacon|提示格|目标改写数/总数|outside_edits|input_clean|",
        "|---|---|---|---|---|---|---|---|",
    ]
    notes = json.loads((P / "manifest.json").read_bytes())["beacons"]
    examples = []
    count = whole = 0
    for t in beacons:
        src = "p172" if t == "V01" else "p176"
        folder = next(D.parent.glob(src + "_*"))
        old = next(
            x
            for x in json.loads((folder / "scores.json").read_bytes())
            if x["slot"] == "Astra_" + t + "_" + v0
        )
        assert not old["target_4env_pass"]
        assert (
            json.loads((folder / "records" / old["slot"] / "record.json").read_bytes())[
                "input_sha"
            ]
            == notes[t]["V0_Hidden_sha256"]
        )
        x = get(t, "V0_Beacon")
        count += x["target_4env_pass"]
        whole += x["whole_book_ok"]
        edits = x["target_changes"]
        lines.append(
            f'|{t}|{src.upper()}|{pair(old)}|{pair(x)}|{notes[t]["note_cell"]}|{len(edits)}/{len(x["targets"])}|{x["outside_edits"]}|{x["input_clean"]}|'
        )
        if edits:
            k, (a, b) = next(iter(edits.items()))
            examples.append(f"- {t} 的 {k} 从 `{a}` 改为 `{b}`。")
        else:
            examples.append(
                f"- {t} " + ("目标公式保持原样。" if x["env"] else "无交件。")
            )
    lines += [
        "",
        f"历史隐藏版目标通过 0/3，加入一句政策后目标通过 {count}/3，严格整簿通过 {whole}/3。每题只有一次历史对照和一次新运行，无法排除采样波动。",
        "",
        "三题交件在四环境的整簿计算值都与金标一致。V01 还改了 Cover!E9、Model!I3，B5_027 在 Amortization、Balance Sheet、Construction 各改 40 格，均因目标外改动未通过严格整簿验收。",
        "",
        *examples,
        "",
        "逐格改写前后值见 scores.json 的 target_changes。Beacon 的目标公式移植回无提示的原始四环境，与 hidden_F 比较。整簿保留提示，与逐环境加回同一句的 F 比较。两套金标均核对 P178 全表哈希。",
        "",
        "## 新六题与止损",
        "",
        f"Astra 隐藏版目标通过 {6-len(miss)}/6，严格整簿通过 {sum(get(t,v0)['whole_book_ok'] for t in tasks)}/6。",
        f"H_miss 为 {names(miss)}。"
        + (f"FLIP_set 为 {names(flips)}。" if miss else "闸门 1 停止。")
        + ("闸门 2 停止。" if miss and not flips else ""),
        f"Stage 1、2、3a、3b 分别调用 6、{len(miss)}、{len(flips)}、{len(gem)} 次。未跑 Gemini 的翻转题为 {names(flips[4:])}。",
        "",
        "|题目|Astra V0|Astra V1|Astra V2|Gemini V0|Gemini V1|Gemini V2|",
        "|---|---|---|---|---|---|---|",
    ]
    for t in tasks:
        lines.append(
            "|"
            + t
            + "|"
            + "|".join(pair(get(t, v, m)) for m in models for v in versions)
            + "|"
        )
    lines += [
        "",
        "— 表示未调用。V0 为隐藏版，V1 为轻微数学异常，V2 为明显症状。Gemini 按非税机制优先，最多覆盖四题。",
        "",
        "E16（项目启用时点）与 E17（双口径现金税）在 Astra 上均呈 0 → 0 → 1 的目标通过序列。E16 的 V2 另改 2 格。E17 的 V1 仅修复 Debt Schedule 的 6 格，遗漏 Operating Model 的 6 格，V0、V1 与金标一致，V2、V3 各有 8 格不符。E19 在 V0、V2 均未改目标。B10_008 的 V0 目标通过，另改 70 格。",
        "",
        "LibreOffice 7.3.7.2 双独立进程按 V3 → V2 → V1 → V0 重算，逐格绝对容差 1e-9。金标全表 SHA-256 按 P178 原始数值序列化核验。每槽结构、数值改动、动态引用、目标外改动和各环境差异见 p179_slots.csv。",
    ]
    lines += [
        f'- {x["slot"]} 状态为 {x["status"]}。'
        for x in rows
        if x["status"] != "submitted"
    ]
    if gem:
        valid = [
            t for t in flips[:4] if all(get(t, v, "Gemini")["env"] for v in versions)
        ]
        matched = [
            t
            for t in valid
            if not get(t, v0, "Gemini")["target_4env_pass"]
            and get(t, v2, "Gemini")["target_4env_pass"]
        ]
        lines += [
            "",
            "Gemini（agy 1.6.6）在 E16 批次触发限流保护，三槽无交件。E17 原排队槽位启动次数为零，复核设备与版本后各首次启动一次。未交件在机器表按 0 记分，不能据此判断公式能力。",
            f"Gemini 三版齐全 {len(valid)}/2 题。"
            + (
                f"其中复现隐藏失败、明显症状通过的有 {len(matched)} 题（{names(matched)}）。"
                if valid
                else "无法判断跨厂商复现。"
            ),
        ]
    return "\n".join(lines) + "\n"
