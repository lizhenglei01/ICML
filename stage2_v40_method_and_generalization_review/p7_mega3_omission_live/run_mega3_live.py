# Static review snapshot. Paths, extensions, namespaces and environment references may be placeholders.
from mega3_preflight import *
import threading, time, types, signal, random, fcntl, struct

prompt = "请审计当前目录下的 input.workbook 财务模型，检查公式错误或计算遗漏。若有确凿的公式逻辑错误，请原地修复并保存至 input.workbook。保留原有格式、样式、输入常量和文字说明，不要修改业务假设输入与文本说明。如无确凿错误，请保持文件原样。"


def design():
    audit = read(D / "preflight_audit.json")
    assert read(D / "grader_selftest.json")["passed"]
    slots = []
    for item in read(L / "private_manifest.json"):
        p = L / item["file"]
        assert sha(p.read_bytes()) == item["sha256"]
        slots.append(
            dict(
                slot=p.stem,
                input_sha256=item["sha256"],
                eligible=audit["pairs"][p.name[:2]]["eligible"],
            )
        )
    random.Random(70103).shuffle(slots)
    return dict(
        seed=70103,
        slots=slots,
        model="gpt-6.3-astra",
        reasoning_effort="high",
        max_workers=6,
        timeout_seconds=900,
        Gemini=0,
        retries=0,
        first_submission_locked=True,
        model_identity="unverified",
        public_release="hold",
        prompt=prompt,
        gate_sha256=[
            sha((D / f).read_bytes())
            for f in ["preflight_audit.json", "grader_selftest.json"]
        ],
    )


def sandbox(w):
    a = base.adapter.C.sandbox(w)
    i = a.index(str(w / "workbook.workbook")) - 1
    assert a[i + 5] == "sandbox/prompt.txt"
    return a[:i] + a[i + 6 :]


def lock(p, dest, m):
    assert p.is_file() and not p.is_symlink() and p.resolve() == p
    data = p.read_bytes()
    with dest.open("xb") as f:
        f.write(data)
    with dest.open("rb") as f:
        fcntl.ioctl(f, 0x40047211, struct.pack("I", 33))
    assert not dest.stat().st_mode & 0o222
    m.update(locked_at=time.time(), first_sha256=sha(data))


def run(s):
    name = s["slot"]
    m = dict(s)
    trace = []
    with tempfile.TemporaryDirectory(dir=P) as tmp:
        w = Path(tmp) / "work"
        w.mkdir()
        p = w / "input.workbook"
        p.write_bytes((L / (name + ".workbook")).read_bytes())
        assert list(w.iterdir()) == [p] and sha(p.read_bytes()) == s["input_sha256"]

        class Process(subprocess.Popen):
            def __init__(self, args, **kw):
                assert (
                    args[-4] == plan["model"]
                    and "--no-subagents" in args
                    and "bwrap" in args
                    and kw["start_new_session"]
                )
                args[-2] = 'model_reasoning_effort="high"'
                barrier.wait(timeout=60)
                m.update(start=time.time())
                super().__init__(args, **kw)
                m.update(pgid=self.pid)

            def communicate(self, *args, **kw):
                out, err = super().communicate(*args, **kw)
                m.update(end=time.time(), exit_code=self.returncode)
                if p.is_file():
                    lock(p, D / "submissions" / p.name.replace("input", name), m)
                for line in out.splitlines():
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue
                    item = event.get("item", {})
                    if event.get("type") == "item.completed":
                        trace.append(
                            {
                                k: str(item[k])[:12000]
                                for k in (
                                    "type",
                                    "command",
                                    "aggregated_output",
                                    "text",
                                    "exit_code",
                                )
                                if k in item
                            }
                        )
                return out, err

        fn = base.bind(
            base.adapter.cli,
            subprocess=types.SimpleNamespace(**{**vars(subprocess), "Popen": Process}),
            sandbox=sandbox,
            instructions=lambda w: prompt,
            identity=lambda *args: {},
        )
        try:
            res, _ = fn("openai", plan["model"], w, 900)
            m.update(timeout=res.timeout, tool_calls=res.tool_calls, turns=res.turns)
        finally:
            if "pgid" in m:
                try:
                    os.killpg(m["pgid"], signal.SIGKILL)
                except ProcessLookupError:
                    pass
            save(P / (name + ".trace.json"), trace)
            save(P / (name + ".receipt.json"), m)


if __name__ == "__main__":
    plan = design()
    if sys.argv[1:] == ["--freeze"]:
        with (D / "run_manifest.json").open("x") as f:
            json.dump(plan, f, ensure_ascii=False, indent=2)
    elif sys.argv[1:] == ["--live"]:
        assert read(D / "run_manifest.json") == plan
        slots = [s for s in plan["slots"] if s["eligible"]]
        assert len(slots) == 6
        sys.path.insert(0, str(next(D.parent.glob("p0_external_sb*"))))
        import run_sb2v_live as base

        barrier = threading.Barrier(len(slots))
        (D / "submissions").mkdir(exist_ok=False)
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(run, slots))
