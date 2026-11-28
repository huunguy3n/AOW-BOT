"""S2 (bo loc ung vien hoc duoc) + S3 (bandit bo trong so lai) - chu du an 2026-11-28 "lam luon"."""
import json
import os
import random

import cv2
import numpy as np
import pytest

from bot import steer, steerml


# ---------------------------------------------------------------- S3
def test_reward_win_lose_progress():
    assert steerml.reward({"result": "win"}) == 1.0
    assert steerml.reward({"result": "lose", "prog_end": 0.5}) == pytest.approx(0.4)
    assert steerml.reward({"result": "lose"}) == 0.0
    assert steerml.reward({"result": "error"}) is None


def test_pick_arm_cold_start_tries_least_used_first():
    stats = {("intel", "base"): [3.0, 5], ("intel", "buff_plus"): [1.0, 2]}
    assert steerml.pick_arm(stats, "intel", min_n=5) == "dodge_plus"     # 0 tran, dung truoc attack_plus theo thu tu
    stats.update({("intel", "dodge_plus"): [1, 5], ("intel", "attack_plus"): [1, 5]})
    assert steerml.pick_arm(stats, "intel", min_n=5) == "buff_plus"      # con 2 < 5


def test_pick_arm_thompson_prefers_better_arm_per_group():
    stats = {("campaign", "base"): [10.0, 40], ("campaign", "dodge_plus"): [32.0, 40],
             ("campaign", "buff_plus"): [12.0, 40], ("campaign", "attack_plus"): [9.0, 40],
             ("intel", "base"): [35.0, 40], ("intel", "dodge_plus"): [8.0, 40],
             ("intel", "buff_plus"): [10.0, 40], ("intel", "attack_plus"): [9.0, 40]}
    rng = random.Random(3)
    camp = [steerml.pick_arm(stats, "campaign", rng=rng) for _ in range(200)]
    intel = [steerml.pick_arm(stats, "intel", rng=rng) for _ in range(200)]
    assert camp.count("dodge_plus") > 180 and intel.count("base") > 180


def _meta(root, name, **m):
    d = os.path.join(root, name)
    os.makedirs(d)
    with open(os.path.join(d, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(m, f)
    return d


def test_arm_stats_reads_meta_and_trace_progress(tmp_path):
    r = str(tmp_path)
    _meta(r, "1_i1", arm="base", step="intel", result="win")
    d = _meta(r, "2_i1", arm="base", step="notify", result="lose")       # meta cu: tien do lay tu trace
    with open(os.path.join(d, "trace.jsonl"), "w") as f:
        f.write(json.dumps({"prog": 0.2}) + "\n" + json.dumps({"prog": 0.5}) + "\n" + json.dumps({"prog": None}) + "\n")
    _meta(r, "3_i1", arm="dodge_plus", step="campaign", result="lose", prog_end=1.0)
    _meta(r, "4_i1", arm="base", step="intel", result="error")              # khong tinh
    _meta(r, "5_i1", step="intel", result="win")                            # truoc S3, khong co arm
    st = steerml.arm_stats(r)
    assert st[("intel", "base")] == [pytest.approx(1.4), 2]
    assert st[("campaign", "dodge_plus")] == [pytest.approx(0.8), 1]
    assert len(st) == 2


def test_choose_weights_switch_and_no_data():
    assert steerml.choose_weights({"steer_ml": {"bandit": False}}, "x", "intel") == ("base", {})
    assert steerml.choose_weights({"steer_ml": {}}, None, "intel") == ("base", {})     # khong ghi S1 -> khong hoc


def test_arm_weights_change_lane_choice():
    """Cong do gan ben trai + buff xa ben phai: bo goc / ne manh khac nhau o diem, bo nao cung khong di XUYEN cong."""
    det = {"buff": [(150, 520, 60)], "nerf": [(170, 560, 120)], "danger": [], "enemy": [], "block": [],
           "target": [], "bolt": []}
    base = steer.choose(det, 270)
    plus = steer.choose(det, 270, steerml.ARMS["buff_plus"])
    dodge = steer.choose(det, 270, steerml.ARMS["dodge_plus"])
    assert steer.choose(det, 270, {}) == base
    assert plus[1] != base[1] or dodge[1] != base[1]
    assert abs(dodge[0] - 170) >= abs(base[0] - 170) - 15


# ---------------------------------------------------------------- S2
def _scene(rng, n_true=2, n_false=2):
    """Duong xam; vat THAT = bang xanh duong dac (buff), nhan NHAM = bao cat nau vang co cham xanh nho."""
    img = np.zeros((960, 540, 3), np.uint8)
    img[:] = (95, 115, 140)
    t, f = [], []
    for _ in range(n_true):
        cx, cy = rng.randint(80, 460), rng.randint(150, 550)
        cv2.rectangle(img, (cx - 35, cy - 25), (cx + 35, cy + 25), (230, 120, 20), -1)
        cv2.putText(img, "+5", (cx - 18, cy + 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
        t.append((cx, cy, 70))
    for _ in range(n_false):
        cx, cy = rng.randint(80, 460), rng.randint(150, 550)
        for k in range(6):
            cv2.ellipse(img, (cx - 30 + 12 * k, cy + (k % 2) * 8), (14, 9), 0, 0, 360, (60, 150, 190), -1)
        cv2.circle(img, (cx, cy), 6, (230, 120, 20), -1)
        f.append((cx, cy, 80))
    return img, t, f


def _dataset(root, labels, n=70, seed=5):
    rng = random.Random(seed)
    os.makedirs(os.path.join(root, "9_i1"))
    with open(labels, "w", encoding="utf-8") as fl:
        for i in range(n):
            img, t, f = _scene(rng)
            name = f"f_{i:03d}.jpg"
            cv2.imwrite(os.path.join(root, "9_i1", name), img)
            for b, ok in [(b, True) for b in t] + [(b, False) for b in f]:
                fl.write(json.dumps({"rec": "9_i1", "img": name, "cls": "buff", "box": list(b), "ok": ok}) + "\n")


def test_train_verifier_gates_class_and_drops_false_candidates(tmp_path, monkeypatch):
    root, labels, mdir = str(tmp_path / "rec"), str(tmp_path / "l.jsonl"), str(tmp_path / "m")
    _dataset(root, labels)
    rep = steerml.train(root, labels, mdir)
    assert rep["n"] == 280
    cv = rep["cv"]["buff"]
    assert cv["reject_precision"] >= 0.95 and cv["true_lost"] <= 0.05
    assert steerml.gated_classes(rep["cv"], min_labels=100) == ["buff"]
    assert steerml.gated_classes(rep["cv"], min_labels=1000) == []          # it nhan -> khong duoc loai
    v = steerml.Verifier.load({"steer_ml": {"min_labels": 100}}, model_dir=mdir)
    assert v and v.gated == {"buff"}
    img, t, f = _scene(random.Random(99), 2, 2)
    det = {"buff": t + f, "nerf": [], "danger": [], "block": []}
    out = v.apply(img, det)
    assert sorted(det["buff"]) == sorted(t)                                  # bao cat bi loai, bang xanh giu lai
    assert len(out["buff"]) == 4
    assert steerml.Verifier.load({"steer_ml": {"verifier": "shadow", "min_labels": 100}}, model_dir=mdir).gated == set()
    assert steerml.Verifier.load({"steer_ml": {"verifier": "off"}}, model_dir=mdir) is None


def test_verifier_shadow_never_removes(tmp_path):
    root, labels, mdir = str(tmp_path / "rec"), str(tmp_path / "l.jsonl"), str(tmp_path / "m")
    _dataset(root, labels, n=20)
    steerml.train(root, labels, mdir)
    v = steerml.Verifier.load({"steer_ml": {"min_labels": 100}}, model_dir=mdir)   # 80 nhan < 100 -> bong
    assert v.gated == set()
    img, t, f = _scene(random.Random(7))
    det = {"buff": t + f}
    v.apply(img, det)
    assert len(det["buff"]) == 4


def test_labels_last_one_wins(tmp_path):
    p = tmp_path / "l.jsonl"
    rows = [{"rec": "a", "img": "f.jpg", "cls": "buff", "box": [1, 2, 3], "ok": True},
            {"rec": "a", "img": "f.jpg", "cls": "buff", "box": [1, 2, 3], "ok": False}]
    p.write_text("\n".join(json.dumps(r) for r in rows))
    assert [r["ok"] for r in steerml.load_labels(str(p))] == [False]


def test_no_model_means_no_verifier(tmp_path):
    assert steerml.Verifier.load({}, model_dir=str(tmp_path)) is None


# ---------------------------------------------------------------- S2b ung vien nong (vat bi bo sot)
def _pale_crate(img, cx, cy):
    pale = cv2.cvtColor(np.uint8([[[60, 110, 200]]]), cv2.COLOR_HSV2BGR)[0, 0].tolist()   # xanh la nhat (S 110)
    cv2.rectangle(img, (cx - 30, cy - 25), (cx + 30, cy + 25), pale, -1)
    return img


def test_loose_buffs_finds_pale_item_missed_by_detect():
    img = np.zeros((960, 540, 3), np.uint8)
    img[:] = (95, 115, 140)
    _pale_crate(img, 200, 300)
    assert not steer.detect(img)["buff"]                       # nguong cu bo sot
    assert [(c[0], c[1]) for c in steerml.loose_buffs(img, {"buff": []})] == [(200, 300)]
    assert steerml.loose_buffs(img, {"buff": [(210, 310, 60)]}) == []    # trung buff da co
    _pale_crate(img, 300, 800)                                 # duoi dai phia truoc -> bo
    assert len(steerml.loose_buffs(img, {"buff": []})) == 1


def test_gated_add_class_needs_accept_precision():
    rep = {"buff_loose": {"n": 150, "false": 60, "reject_precision": 0.5, "accept_precision": 0.97},
           "buff": {"n": 150, "false": 60, "reject_precision": 0.5, "accept_precision": 0.99}}
    assert steerml.gated_classes(rep) == ["buff_loose"]
    rep["buff_loose"]["accept_precision"] = 0.9
    assert steerml.gated_classes(rep) == []


def test_verifier_adds_accepted_loose_candidates(tmp_path):
    root, labels, mdir = str(tmp_path / "rec"), str(tmp_path / "l.jsonl"), str(tmp_path / "m")
    rng = random.Random(4)
    os.makedirs(os.path.join(root, "9_i1"))
    with open(labels, "w", encoding="utf-8") as fl:
        for i in range(70):
            img, t, f = _scene(rng)
            name = f"f_{i:03d}.jpg"
            cv2.imwrite(os.path.join(root, "9_i1", name), img)
            for b, ok in [(b, True) for b in t] + [(b, False) for b in f]:
                fl.write(json.dumps({"rec": "9_i1", "img": name, "cls": "buff_loose", "box": list(b), "ok": ok}) + "\n")
    rep = steerml.train(root, labels, mdir)
    assert rep["cv"]["buff_loose"]["accept_precision"] >= 0.95
    v = steerml.Verifier.load({"steer_ml": {"min_labels": 100}}, model_dir=mdir)
    assert v.gated == {"buff_loose"}
    img, t, f = _scene(random.Random(77), 2, 2)
    det = {"buff": [], "buff_loose": t + f}
    v.apply(img, det)
    assert sorted(det["buff"]) == sorted(t)                    # chi them vat that, khong them bao cat


def test_choose_keeps_lane_unless_clearly_better():
    det = {"buff": [(150, 520, 60), (400, 520, 60)], "nerf": [], "danger": [], "enemy": [], "block": [],
           "target": [], "bolt": []}
    best = steer.choose(det, 270)[0]
    other = 400 if best < 270 else 150
    assert abs(steer.choose(det, 270, prev=other)[0] - other) <= 8   # 2 buff ngang nhau -> khong lat lan
    det["danger"] = [(other, 520, 120)]
    assert abs(steer.choose(det, 270, prev=other)[0] - other) > 60  # lan cu co bom -> doi


def test_step_limit_scales_with_decision_interval():
    assert steer.step_limit(False, 1.3) == steer.MAX_SQUAD_STEP
    assert 50 <= steer.step_limit(False, 0.43) <= 70
    assert steer.step_limit(True, 0.43) > steer.step_limit(False, 0.43)
    assert steer.step_limit(False, 0.01) == 30
