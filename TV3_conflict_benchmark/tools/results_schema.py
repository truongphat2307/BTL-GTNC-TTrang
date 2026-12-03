"""Đọc kết quả solver theo hợp đồng chung của nhóm (mapf-cbs-core/docs, schema JSON của TV1 và TV2),
đồng thời vẫn đọc được tên khóa cũ của TV3 trong các file kết quả đã chạy trước đó.

Trạng thái chung: solved | timeout | no_solution | resource_limit | invalid | error.
"""
from __future__ import annotations

STATUS_ALIASES = {"success": "solved", "infeasible": "no_solution", "memout": "resource_limit"}

# tên chung -> tên cũ của TV3
FIELD_ALIASES = {
    "soc": "cost",
    "hl_expanded": "expanded",
    "hl_generated": "generated",
    "runtime_s": "runtime",
    "runtime_detect_s": "select_s",
    "runtime_lowlevel_s": "lowlevel_s",
    "lb_certified": "certified_lb",
    "lb_independent": "independent_lb",
    "lb_frontier": "frontier_lb",
}


def normalize_status(result: dict) -> str:
    """Status của một JSON kết quả, theo bộ chung. Báo solved mà lời giải không hợp lệ thì thành invalid."""
    raw = result.get("status", "error")
    st = STATUS_ALIASES.get(raw, raw)
    if st == "solved":
        validity = result.get("validity")
        if validity == "invalid" or (validity is None and result.get("valid") is False):
            return "invalid"
    return st


def record_status(rec: dict) -> str:
    """Status của một dòng .jsonl do runner ghi (kể cả file cũ ghi 'success')."""
    res = rec.get("result")
    if res is None:
        st = rec.get("status", "error")
        return STATUS_ALIASES.get(st, st)
    return normalize_status(res)


def is_solved(rec: dict) -> bool:
    """Chỉ tính là giải được khi status = solved và lời giải đã được kiểm tra hợp lệ."""
    res = rec.get("result") or {}
    if record_status(rec) != "solved":
        return False
    validity = res.get("validity")
    if validity is not None:
        return validity == "valid"
    return res.get("valid") is True


def field(rec: dict, name: str):
    """Lấy một trường của kết quả theo tên chung, rơi về tên cũ nếu file cũ không có."""
    res = rec.get("result") or {}
    if name in res and res[name] is not None:
        return res[name]
    other = FIELD_ALIASES.get(name) or OLD_TO_NEW.get(name)
    if other is not None and res.get(other) is not None:
        return res[other]
    return rec.get(name)


OLD_TO_NEW = {old: new for new, old in FIELD_ALIASES.items()}
