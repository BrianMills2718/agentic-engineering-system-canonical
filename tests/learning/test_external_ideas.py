"""External idea intake: config, filtering, ranking, failure handling (fake fetcher, no network)."""
import json
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "learning_loop"))
import external_ideas as E  # noqa: E402

NOW = 1_800_000_000.0


def post(pid, score, age_days, sub="a"):
    ts = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(NOW - age_days * 86400))
    return {"id": pid, "subreddit": sub, "title": f"t{pid}", "score": score, "replies": 1,
            "url": f"https://reddit.com/r/{sub}/{pid}", "body": "see https://github.com/x/y.", "created_at": ts}


def write_cfg(tmp_path, entries):
    p = tmp_path / "c.yaml"
    p.write_text(json.dumps({"subreddits": entries}))  # JSON is valid YAML
    return p


def entry(name="a", **kw):
    base = {"name": name, "reason": "r", "listing": "top", "window": "week", "limit": 10, "min_score": 5}
    base.update(kw)
    return base


@pytest.mark.req("learning-loop/invalid-config-refused", existing=True)
@pytest.mark.parametrize("bad", [entry(listing="hot"), entry(reason=""), entry(limit=0), entry(min_score=-1)])
def test_invalid_config_refused_without_fetch(tmp_path, bad):
    calls = []
    rc = E.run(write_cfg(tmp_path, [bad]), tmp_path / "out", fetch=lambda *a: calls.append(a), now=NOW)
    assert rc != 0 and calls == []


@pytest.mark.req("learning-loop/invalid-config-refused", existing=True)
def test_duplicate_name_refused(tmp_path):
    calls = []
    rc = E.run(write_cfg(tmp_path, [entry("a"), entry("A")]), tmp_path / "out", fetch=lambda *a: calls.append(a), now=NOW)
    assert rc != 0 and calls == []


@pytest.mark.req("learning-loop/digest-filters-and-ranks", existing=True)
def test_filters_and_ranks_and_second_run_is_empty(tmp_path):
    posts = [post("seen", 99, 1), post("low", 1, 1), post("old", 99, 30), post("p1", 10, 2), post("p2", 40, 3)]
    out = tmp_path / "out"
    (out).mkdir()
    (out / "seen.json").write_text(json.dumps(["seen"]))
    fetch = lambda *a: {"subreddit": "a", "listing": "top", "count": len(posts), "results": posts}
    cfg = write_cfg(tmp_path, [entry()])
    assert E.run(cfg, out, fetch=fetch, now=NOW) == 0
    digest = next(out.glob("digest-*.md")).read_text()
    assert digest.index("tp2") < digest.index("tp1")
    for gone in ("tseen", "tlow", "told"):
        assert gone not in digest
    for f in out.glob("digest-*.md"):
        f.unlink()
    assert E.run(cfg, out, fetch=fetch, now=NOW) == 0
    assert "tp1" not in next(out.glob("digest-*.md")).read_text()


@pytest.mark.req("learning-loop/repeated-failure-is-down", existing=True)
def test_repeated_failure_is_down_others_continue(tmp_path):
    def fetch(sub, listing, limit, window):
        if sub == "bad":
            raise RuntimeError("403")
        return {"subreddit": sub, "listing": listing, "count": 1, "results": [post("g", 10, 1, sub)]}
    out = tmp_path / "out"
    rc = E.run(write_cfg(tmp_path, [entry("bad"), entry("good")]), out, fetch=fetch, now=NOW)
    assert rc != 0
    assert "tg" in next(out.glob("digest-*.md")).read_text()
    log = [json.loads(line) for line in next(out.glob("runs-*.jsonl")).read_text().splitlines()]
    assert any(r.get("subreddit") == "bad" and r.get("status") == "down" for r in log)


@pytest.mark.req("learning-loop/output-outside-repo", existing=True)
def test_all_files_under_out(tmp_path):
    out = tmp_path / "out"
    fetch = lambda sub, *a: {"subreddit": sub, "listing": "top", "count": 0, "results": []}
    cfg = write_cfg(tmp_path, [entry()])
    before = set(tmp_path.rglob("*"))
    E.run(cfg, out, fetch=fetch, now=NOW)
    new = set(tmp_path.rglob("*")) - before
    assert new and all(out in p.parents or p == out for p in new)


@pytest.mark.req("learning-loop/invalid-config-refused", existing=True)
def test_shipped_config_is_valid_and_excludes_locallama():
    cfg = E.load_config(Path(E.__file__).with_name("external_sources.yaml"))
    names = [e["name"] for e in cfg]
    assert len(names) == 8 and "LocalLLaMA" not in names


@pytest.mark.req("learning-loop/digest-filters-and-ranks", existing=True)
def test_malformed_post_is_skipped_not_fatal(tmp_path):
    posts = [{"id": "m", "title": "x"}, {**post("n", None, 1)}, post("ok", 10, 1)]
    out = tmp_path / "out"
    fetch = lambda *a: {"subreddit": "a", "listing": "top", "count": 3, "results": posts}
    assert E.run(write_cfg(tmp_path, [entry()]), out, fetch=fetch, now=NOW) == 0
    d = next(out.glob("digest-*.md")).read_text()
    assert "tok" in d and "tm" not in d.replace("tok", "")


@pytest.mark.req("learning-loop/repeated-failure-is-down", existing=True)
def test_retry_success_and_different_errors(tmp_path):
    n = {"a": 0, "b": 0}
    def fetch(sub, *a):
        n[sub] += 1
        if sub == "a" and n[sub] == 1:
            raise RuntimeError("blip")
        if sub == "b":
            raise RuntimeError(f"err{n[sub]}")
        return {"subreddit": sub, "listing": "top", "count": 0, "results": []}
    out = tmp_path / "out"
    assert E.run(write_cfg(tmp_path, [entry("a"), entry("b")]), out, fetch=fetch, now=NOW) == 1
    log = [json.loads(l) for l in next(out.glob("runs-*.jsonl")).read_text().splitlines()]
    st = {r["subreddit"]: r["status"] for r in log if r["step"] == "fetch"}
    assert st == {"a": "ok", "b": "failed"}


@pytest.mark.req("learning-loop/invalid-config-refused", existing=True)
def test_corrupt_seen_and_bad_yaml_refused(tmp_path):
    out = tmp_path / "out"; out.mkdir()
    (out / "seen.json").write_text("{trunc")
    fetch = lambda *a: pytest.fail("fetched")
    assert E.run(write_cfg(tmp_path, [entry()]), out, fetch=fetch, now=NOW) == 2
    bad = tmp_path / "b.yaml"; bad.write_text("subreddits: [a: b: c")
    assert E.run(bad, tmp_path / "o2", fetch=fetch, now=NOW) == 2
    assert E.run(write_cfg(tmp_path, [entry(limit=True)]), tmp_path / "o3", fetch=fetch, now=NOW) == 2


def _fetch3(sub, *a):
    return {"subreddit": sub, "listing": "top", "count": 3, "results": [post("u1", 10, 1, sub), post("u2", 20, 1, sub), post("u3", 30, 1, sub)]}


@pytest.mark.req("learning-loop/useful-digest-groups-by-project", existing=True)
def test_useful_digest_groups_and_ignores_unknown_id(tmp_path):
    out = tmp_path / "out"
    judge = lambda sub, posts: {"u2": (["aes"], "adopt this"), "ghost": (["aes"], "not fetched")}
    assert E.run(write_cfg(tmp_path, [entry()]), out, fetch=_fetch3, now=NOW, judge=judge) == 0
    useful = next(out.glob("digest-useful-*.md")).read_text()
    assert "Projects: aes" in useful and "tu2" in useful and "adopt this" in useful
    assert "tu1" not in useful and "ghost" not in useful
    score_only = next(p for p in out.glob("digest-*.md") if "useful" not in p.name).read_text()
    assert all(f"tu{i}" in score_only for i in (1, 2, 3))


@pytest.mark.req("learning-loop/judge-failure-keeps-posts-unseen", existing=True)
def test_judge_failure_keeps_posts_unseen(tmp_path):
    out = tmp_path / "out"
    def judge(sub, posts):
        raise RuntimeError("model down")
    cfg = write_cfg(tmp_path, [entry()])
    assert E.run(cfg, out, fetch=_fetch3, now=NOW, judge=judge, assessed_dir=tmp_path / 'none') == 1
    log = [json.loads(l) for l in next(out.glob("runs-*.jsonl")).read_text().splitlines()]
    assert any(r["step"] == "judge" and r["status"] == "failed" for r in log)
    assert json.loads((out / "seen.json").read_text()) == []


def test_profile_validation(tmp_path):
    bad = tmp_path / "p.yaml"; bad.write_text("projects: [{name: x}]")
    with pytest.raises(E.ConfigError):
        E.load_profile(bad)


@pytest.mark.req("learning-loop/judge-failure-keeps-posts-unseen", existing=True)
def test_failed_subreddit_is_named_in_digest_and_others_continue(tmp_path):
    out = tmp_path / "out"
    def judge(sub, posts):
        if sub == "bad":
            raise RuntimeError("x")
        return {"u1": (["aes"], "why")}
    rc = E.run(write_cfg(tmp_path, [entry("bad"), entry("good")]), out, fetch=_fetch3, now=NOW, judge=judge)
    assert rc == 1
    assert "r/bad" in next(p for p in out.glob("digest-*.md") if "useful" not in p.name).read_text()
    assert "tu1" in next(out.glob("digest-useful-*.md")).read_text()


@pytest.mark.req("learning-loop/useful-digest-groups-by-project", existing=True)
def test_unknown_project_names_dropped_and_judged_posts_marked_seen(tmp_path):
    out = tmp_path / "out"
    def judge(sub, posts):
        return {"u1": (["aes", "madeup"], "r")}
    judge.names = ["aes"]
    assert E.run(write_cfg(tmp_path, [entry()]), out, fetch=_fetch3, now=NOW, judge=judge, assessed_dir=tmp_path / 'none') == 0
    u = next(out.glob("digest-useful-*.md")).read_text()
    assert "Projects: aes" in u and "madeup" not in u
    assert sorted(json.loads((out / "seen.json").read_text())) == ["u1", "u2", "u3"]


@pytest.mark.req("learning-loop/already-assessed-dropped", existing=True)
def test_already_assessed_posts_are_dropped(tmp_path):
    raw = tmp_path / "raw"; (raw / "2026-11-16-reddit-u2-some-slug").mkdir(parents=True)
    out = tmp_path / "out"
    assert E.run(write_cfg(tmp_path, [entry()]), out, fetch=_fetch3, now=NOW, assessed_dir=raw) == 0
    d = next(out.glob("digest-*.md")).read_text()
    assert "tu2" not in d and "tu1" in d and "tu3" in d
    assert E.assessed_ids(raw) == {"u2"}


@pytest.mark.req("learning-loop/judge-failure-keeps-posts-unseen", existing=True)
def test_unjudged_posts_stay_unseen_and_are_offered_again(tmp_path):
    out = tmp_path / "out"
    def judge(sub, posts):
        judge.unjudged = {"u3"}
        return {"u1": (["aes"], "why", "title")}
    cfg = write_cfg(tmp_path, [entry()])
    none = tmp_path / "none"
    assert E.run(cfg, out, fetch=_fetch3, now=NOW, judge=judge, assessed_dir=none) == 0
    assert sorted(json.loads((out / "seen.json").read_text())) == ["u1", "u2"]
    for f in out.glob("digest-*.md"):
        f.unlink()
    assert E.run(cfg, out, fetch=_fetch3, now=NOW, judge=judge, assessed_dir=none) == 0
    assert "tu3" in next(p for p in out.glob("digest-*.md") if "useful" not in p.name).read_text()
