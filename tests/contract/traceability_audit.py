"""Автоматичний аудит матриці простежуваності (ЛР 6, крок 12).

Шукає:
- порожні клітинки матриці (окремо - пояснені приміткою);
- ID вимог, критеріїв і BDD-сценаріїв, яких немає в матриці або яких немає в джерелах
  (`spec/srs.tex`, `spec/addenda/*.md`, `spec/features/*.feature`);
- тестові модулі, не пов'язані з жодною вимогою, і посилання матриці на відсутні тести;
- модулі коду поза матрицею й посилання на відсутні модулі;
- операції контракту поза матрицею, розбіжності з `x-req-ids` контракту;
- посилання документації на відсутні розділи посібника, README, об'єкти Sphinx і файли;
- тікети: посилання на неіснуючі, тікети поза матрицею, відкриті тікети (через `gh`, якщо є).

Запуск: .venv\\Scripts\\python tests/contract/traceability_audit.py > звіт.md
"""

import importlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
MATRIX = ROOT / "spec" / "traceability.md"
COLS = ["req", "short", "ac", "bdd", "tickets", "tests", "code", "api", "docs"]
COL_NAMES = {
    "ac": "Критерій",
    "bdd": "BDD",
    "tickets": "Тікети",
    "tests": "Тести",
    "code": "Код",
    "api": "Інтерфейс",
    "docs": "Документація",
}
EMPTY = re.compile(r"^\s*—")
findings: dict[str, list[str]] = {}


def note(section: str, text: str) -> None:
    """Додати знахідку до розділу звіту."""
    findings.setdefault(section, []).append(text)


def read(path: Path) -> str:
    """Текст файлу в UTF-8."""
    return path.read_text(encoding="utf-8")


def matrix_rows() -> list[dict]:
    """Рядки матриці як словники за колонками COLS."""
    rows = []
    for line in read(MATRIX).splitlines():
        if line.startswith("| REQ-"):
            cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
            rows.append(dict(zip(COLS, cells, strict=True)))
    return rows


def source_ids() -> tuple[set[str], set[str], set[str]]:
    """ID вимог, критеріїв і сценаріїв з першоджерел."""
    srs = read(ROOT / "spec" / "srs.tex")
    adds = "\n".join(read(p) for p in (ROOT / "spec" / "addenda").glob("*.md"))
    reqs = {f"REQ-{x}" for x in re.findall(r"\\req\{((?:F|NF)-\d+)\}", srs)}
    reqs |= set(re.findall(r"REQ-(?:F|NF)-\d+", srs))
    acs = {f"AC-{x}" for x in re.findall(r"\\ac\{((?:F|NF)-\d+)\}", srs)}
    acs |= set(re.findall(r"AC-(?:F|NF)-\d+", adds))
    reqs |= set(re.findall(r"^### (REQ-(?:F|NF)-\d+)", adds, re.M))
    feats = "\n".join(read(p) for p in (ROOT / "spec" / "features").glob("*.feature"))
    scs = {x[1:] for x in re.findall(r"@SC-\d+", feats)}
    return reqs, acs, scs


def audit_cells(rows: list[dict]) -> None:
    """Порожні клітинки: пояснені приміткою й без пояснення."""
    for r in rows:
        for col, name in COL_NAMES.items():
            cell = r[col]
            if not cell or EMPTY.match(cell):
                explained = re.search(r"[¹²³⁴⁵]|лише CLI|немає в API", cell)
                if col == "bdd":
                    note("Порожні BDD (дозволено: перевірка за AC)", f"{r['req']}")
                elif explained:
                    note("Порожні клітинки з поясненням", f"{r['req']} / {name}: `{cell}`")
                else:
                    note("Порожні клітинки без пояснення", f"{r['req']} / {name}")


def audit_ids(rows: list[dict]) -> None:
    """ID у матриці проти першоджерел."""
    reqs, acs, scs = source_ids()
    m_reqs = {r["req"] for r in rows}
    m_acs = {r["ac"] for r in rows}
    m_scs = set(re.findall(r"SC-\d+", " ".join(r["bdd"] for r in rows)))
    for kind, src, mat in (("вимоги", reqs, m_reqs), ("критерії", acs, m_acs), ("BDD", scs, m_scs)):
        for x in sorted(src - mat):
            note("ID із джерел, відсутні в матриці", f"{kind}: {x}")
        for x in sorted(mat - src):
            note("ID у матриці, відсутні в джерелах", f"{kind}: {x}")
    for r in rows:
        if r["ac"] != "AC-" + r["req"][4:]:
            note("Невідповідність вимоги й критерію", f"{r['req']} ↔ {r['ac']}")


def audit_tests(rows: list[dict]) -> None:
    """Тести з матриці проти фактичних тестових модулів."""
    cited = set()
    for r in rows:
        for t in re.findall(r"`((?:unit|api)/test_\w+|tests/[\w/]+\.py)`", r["tests"]):
            path = ROOT / ("tests/" + t + ".py" if not t.startswith("tests/") else t)
            cited.add(path.resolve())
            if not path.exists():
                note("Посилання на відсутні тести", f"{r['req']}: {t}")
        if "усі `tests/api/*`" in r["tests"]:
            cited |= {p.resolve() for p in (ROOT / "tests" / "api").glob("test_*.py")}
    for p in sorted((ROOT / "tests").rglob("test_*.py")):
        if p.resolve() not in cited:
            note("Тести без вимог у матриці", p.relative_to(ROOT).as_posix())
    for p in sorted((ROOT / "tests" / "contract").glob("*.py")):
        text = read(p)
        refs = re.findall(r"REQ-|ADD-|ЛР 6|ризик", text)
        if p.resolve() not in cited and not refs:
            note("Тести без вимог у матриці", p.relative_to(ROOT).as_posix())


def audit_code(rows: list[dict]) -> None:
    """Модулі коду з матриці проти фактичних модулів."""
    real = {
        p.relative_to(ROOT / "src" / "labtracker").with_suffix("").as_posix()
        for p in (ROOT / "src" / "labtracker").rglob("*.py")
        if p.name != "__init__.py"
    }
    cited = set()
    for r in rows:
        for m in re.findall(r"`([\w/]+)`", r["code"]):
            if m.startswith("_") or m in ("confirm", "same_name", "StatusChange", "HOST"):
                continue
            if m in ("lab_history", "AtomicWrite"):
                continue
            cited.add(m)
            if m not in real:
                note("Посилання на відсутні модулі коду", f"{r['req']}: {m}")
    for m in sorted(real - cited):
        note("Модулі коду поза матрицею", m)


def audit_api(rows: list[dict]) -> None:
    """Операції з матриці проти контракту та його x-req-ids."""
    spec = yaml.safe_load(read(ROOT / "spec" / "api" / "openapi.yaml"))
    ops = {}
    for item in spec["paths"].values():
        for op in item.values():
            if isinstance(op, dict) and "operationId" in op:
                ops[op["operationId"]] = set(op.get("x-req-ids", []))
    by_req = {r["req"]: set(re.findall(r"`(\w+)`", r["api"])) & set(ops) for r in rows}
    all_ops_rows = {r["req"] for r in rows if "усі операції" in r["api"]}
    cited = set().union(*by_req.values())
    for r in rows:
        for op in re.findall(r"`([a-z]+[A-Z]\w*)`", r["api"]):  # operationId - camelCase
            if op not in ops:
                note("Посилання на відсутні операції", f"{r['req']}: {op}")
    for op in sorted(set(ops) - cited):
        note("Операції контракту поза матрицею", op)
    for op, reqs in sorted(ops.items()):
        for req in sorted(reqs):
            if req in all_ops_rows:
                continue
            if op not in by_req.get(req, set()):
                note("Розбіжність з x-req-ids контракту", f"{op} має {req}, а в матриці - ні")


def guide_sections() -> set[str]:
    """Номери розділів посібника (`## n.`)."""
    return set(re.findall(r"^## (\d+)\.", read(ROOT / "docs" / "user-guide.md"), re.M))


def readme_sections() -> set[str]:
    """Заголовки розділів README."""
    return set(re.findall(r"^## (.+)$", read(ROOT / "README.md"), re.M))


def sphinx_object(name: str) -> bool:
    """Чи існує об'єкт довідника: `module.obj`, `Class.method` або `labtracker.module`."""
    import labtracker  # noqa: F401

    if name.startswith("labtracker."):
        try:
            importlib.import_module(name)
            return True
        except ImportError:
            return False
    modules = ["api.server", "service", "model", "lifecycle", "errors", "ordering"]
    modules += ["storage", "journal", "config", "logreport"]
    first, *rest = name.split(".")
    for mod in modules:
        m = importlib.import_module("labtracker." + mod)
        if mod.split(".")[-1] == first and rest:
            return hasattr(m, rest[0])
        obj = getattr(m, first, None)
        if obj is not None and all(hasattr(obj, x) for x in rest):
            return True
    return False


def audit_docs(rows: list[dict]) -> None:
    """Посилання колонки «Документація» на розділи, об'єкти й файли."""
    ug, rd = guide_sections(), readme_sections()
    for r in rows:
        cell = r["docs"]
        for group in re.findall(r"UG ((?:§\d+(?: \([^)]*\))?,? ?)+)", cell):
            for n in re.findall(r"§(\d+)", group):
                if n not in ug:
                    note("Документація: відсутні розділи", f"{r['req']}: UG §{n}")
        for sec in re.findall(r"«([^»]+)»", cell.split("README", 1)[-1].split(";")[0]):
            if "README" in cell and sec not in rd:
                note("Документація: відсутні розділи", f"{r['req']}: README «{sec}»")
        sph = cell.split("Sphinx", 1)[1] if "Sphinx" in cell else ""
        for obj in re.findall(r"`([\w.]+)`", sph):
            if not sphinx_object(obj):
                note("Документація: відсутні об'єкти Sphinx", f"{r['req']}: {obj}")
        for f in re.findall(r"`((?:docs|spec)/[\w./-]+)`", cell):
            if not (ROOT / f).exists():
                note("Документація: відсутні файли", f"{r['req']}: {f}")


def audit_tickets(rows: list[dict]) -> None:
    """Тікети з матриці проти GitHub Issues (якщо доступний gh)."""
    cited = set()
    for r in rows:
        cited |= {int(x) for x in re.findall(r"#(\d+)", r["tickets"])}
    if not shutil.which("gh"):
        note("Тікети", "gh недоступний - статуси тікетів не перевірено")
        return
    run = subprocess.run(
        ["gh", "issue", "list", "--state", "all", "--limit", "200", "--json", "number,state"],
        capture_output=True,
        cwd=ROOT,
    )
    if run.returncode:
        note("Тікети", "gh повернув помилку - статуси тікетів не перевірено")
        return
    issues = {i["number"]: i["state"] for i in json.loads(run.stdout)}
    general = {1, 24, 25, 26, 27}  # стосуються всіх вимог (вступ матриці)
    for n in sorted(cited - set(issues)):
        note("Тікети: посилання на неіснуючі", f"#{n}")
    for n in sorted(set(issues) - cited - general):
        note("Тікети поза матрицею", f"#{n}")
    opened = sorted(n for n in cited | general if issues.get(n) == "OPEN")
    if opened:
        note("Тікети: відкриті", ", ".join(f"#{n}" for n in opened))


def main() -> int:
    """Провести аудит і надрукувати звіт у Markdown."""
    rows = matrix_rows()
    audit_cells(rows)
    audit_ids(rows)
    audit_tests(rows)
    audit_code(rows)
    audit_api(rows)
    audit_docs(rows)
    audit_tickets(rows)
    print(f"Рядків матриці: {len(rows)}\n")
    for section, items in findings.items():
        print(f"### {section} ({len(items)})\n")
        print("\n".join(f"- {x}" for x in items) + "\n")
    blocking = {
        "Порожні клітинки без пояснення",
        "ID із джерел, відсутні в матриці",
        "ID у матриці, відсутні в джерелах",
        "Невідповідність вимоги й критерію",
        "Посилання на відсутні тести",
        "Посилання на відсутні модулі коду",
        "Посилання на відсутні операції",
        "Операції контракту поза матрицею",
        "Розбіжність з x-req-ids контракту",
        "Документація: відсутні розділи",
        "Документація: відсутні об'єкти Sphinx",
        "Документація: відсутні файли",
        "Тікети: посилання на неіснуючі",
    }
    hard = sum(len(v) for k, v in findings.items() if k in blocking)
    print(f"Істотних розривів: {hard}")
    return 1 if hard else 0


if __name__ == "__main__":
    sys.exit(main())
