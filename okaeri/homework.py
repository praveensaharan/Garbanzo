"""Homework check: the model reads the worksheet, code works out every answer.

The vision model only transcribes ("23-9", the child wrote "16"). Everything after that is plain code:
* `evaluate` computes the right answer with a tiny parser (+ - × ÷ and brackets, exact fractions);
* `grade` marks each problem right, wrong, blank or unsure (unreadable is never marked wrong);
* `hint_leaks` catches a reply that gives away an answer the child still has to find.

No network here (layer 0).
"""

from __future__ import annotations

import ast
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from fractions import Fraction

MAX_ITEMS = 30
MAX_EXPR_CHARS = 40
MAX_NUMBER = 1_000_000

_OPS = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/"}
_PRETTY = {"+": " + ", "-": " − ", "*": " × ", "/": " ÷ "}
_REMAINDER = re.compile(r"^(-?\d+)\s*(?:あまり|余り|amari|r|R|\.\.\.|…)\s*(\d+)$")
_NUMBER = re.compile(r"^-?\d+(?:\.\d+)?$")
_FRACTION = re.compile(r"^(-?\d+)/(\d+)$")


@dataclass(frozen=True)
class Answer:
    value: Fraction | None = None              # a plain number
    quotient_remainder: tuple[int, int] | None = None


@dataclass
class Item:
    label: str
    problem: str            # pretty, e.g. "23 − 9"
    child_answer: str       # as written
    status: str             # right | wrong | blank | unsure
    correct: str = ""       # computed by code; "" when the problem could not be read
    op: str = ""            # the last operation: + - * /

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Report:
    items: list[Item] = field(default_factory=list)

    def count(self, status: str) -> int:
        return sum(1 for i in self.items if i.status == status)

    @property
    def checked(self) -> int:
        return sum(1 for i in self.items if i.status in {"right", "wrong", "blank"})

    @property
    def to_look_at(self) -> list[Item]:
        return [i for i in self.items if i.status in {"wrong", "blank"}]

    def summary(self) -> dict:
        """Counts and problems only: what the parent sees and what is logged (never the child's words)."""
        return {
            "total": self.checked, "right": self.count("right"), "wrong": self.count("wrong"),
            "blank": self.count("blank"), "unsure": self.count("unsure"),
            "to_practise": [i.problem for i in self.items if i.status == "wrong"][:5],
        }


# ── the expression ─────────────────────────────────────────────────────────────
def normalize_expression(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "")
    t = re.sub(r"(?<=\d)\s*[xX]\s*(?=\d)", "*", t)
    for a, b in (("×", "*"), ("÷", "/"), ("−", "-"), ("ー", "-"), ("–", "-"), ("—", "-"), (":", "/")):
        t = t.replace(a, b)
    t = t.replace(" ", "").rstrip("=?").strip()
    return t


def _parse(expr: str) -> ast.Expression:
    if not expr or len(expr) > MAX_EXPR_CHARS or not re.fullmatch(r"[0-9+\-*/().]+", expr):
        raise ValueError(f"not a simple sum: {expr!r}")
    tree = ast.parse(expr, mode="eval")
    if sum(1 for _ in ast.walk(tree)) > 25:
        raise ValueError("too long")
    return tree


def _value(node: ast.AST) -> Fraction:
    if isinstance(node, ast.Expression):
        return _value(node.body)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        v = Fraction(str(node.value))
        if abs(v) > MAX_NUMBER:
            raise ValueError("number too big")
        return v
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _value(node.operand)
        return -v if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        a, b = _value(node.left), _value(node.right)
        op = _OPS[type(node.op)]
        if op == "/" and b == 0:
            raise ValueError("division by zero")
        return a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a / b
    raise ValueError(f"not allowed: {type(node).__name__}")


def evaluate(expression: str) -> Fraction:
    """The exact value of a primary-school sum. Raises ValueError for anything else."""
    return _value(_parse(normalize_expression(expression)))


def pretty(expression: str) -> str:
    expr = normalize_expression(expression)
    return "".join(_PRETTY.get(ch, ch) for ch in expr) if expr else (expression or "").strip()


def _top(tree: ast.Expression) -> tuple[str, ast.AST | None, ast.AST | None]:
    body = tree.body
    if isinstance(body, ast.BinOp) and type(body.op) in _OPS:
        return _OPS[type(body.op)], body.left, body.right
    return "", None, None


def _int_constant(node) -> int | None:
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return node.value
    return None


# ── the child's answer ───────────────────────────────────────────────────────────
def parse_answer(text: str) -> Answer | None:
    """None when blank. Raises ValueError when it cannot be read as a number."""
    t = unicodedata.normalize("NFKC", text or "").strip()
    if not t:
        return None
    t = t.replace("−", "-").replace(",", "")
    if m := _REMAINDER.match(t):
        return Answer(quotient_remainder=(int(m.group(1)), int(m.group(2))))
    t = re.sub(r"[^\d./\-]+$", "", t).strip()   # trailing counters or units: 15こ, 12cm
    if _NUMBER.match(t):
        return Answer(value=Fraction(t))
    if m := _FRACTION.match(t):
        if int(m.group(2)) == 0:
            raise ValueError("bad fraction")
        return Answer(value=Fraction(int(m.group(1)), int(m.group(2))))
    raise ValueError(f"unreadable answer: {text!r}")


def _show(v: Fraction) -> str:
    if v.denominator == 1:
        return str(v.numerator)
    d = v.denominator
    while d % 2 == 0:
        d //= 2
    while d % 5 == 0:
        d //= 5
    if d == 1:  # a terminating decimal
        return f"{float(v):.4f}".rstrip("0").rstrip(".")
    return f"{v.numerator}/{v.denominator}"


# ── grading ──────────────────────────────────────────────────────────────────────
def grade_item(label: str, expression: str, child_answer: str) -> Item:
    item = Item(label=(label or "").strip()[:8], problem=pretty(expression)[:MAX_EXPR_CHARS + 10],
                child_answer=(child_answer or "").strip()[:20], status="unsure")
    try:
        tree = _parse(normalize_expression(expression))
        value = _value(tree)
    except (ValueError, SyntaxError, ZeroDivisionError):
        return item
    op, left, right = _top(tree)
    item.op = op
    a, b = _int_constant(left), _int_constant(right)
    remainder_style = op == "/" and a is not None and b not in (None, 0) and a % b != 0 and a >= 0 and b > 0
    if remainder_style:
        q, r = divmod(a, b)
        item.correct = f"{q} あまり {r}"
    else:
        item.correct = _show(value)
    try:
        answer = parse_answer(child_answer)
    except ValueError:
        return item  # unreadable: never marked wrong
    if answer is None:
        item.status = "blank"
    elif answer.quotient_remainder is not None:
        item.status = "right" if remainder_style and answer.quotient_remainder == divmod(a, b) else "wrong"
    else:
        item.status = "right" if answer.value == value else "wrong"
    return item


def grade(rows: list[dict]) -> Report:
    """rows: [{"label", "expression", "child_answer"}] as the model transcribed them."""
    return Report([grade_item(r.get("label", ""), r.get("expression", ""), r.get("child_answer", ""))
                   for r in rows[:MAX_ITEMS]])


# ── keeping the answer for the child to find ───────────────────────────────────────
_KANA_ONES = {1: ["いち"], 2: ["に"], 3: ["さん"], 4: ["よん", "し"], 5: ["ご"], 6: ["ろく"], 7: ["なな", "しち"],
              8: ["はち"], 9: ["きゅう", "く"]}
_KANA_TENS = {1: ["じゅう"], 2: ["にじゅう"], 3: ["さんじゅう"], 4: ["よんじゅう"], 5: ["ごじゅう"], 6: ["ろくじゅう"],
              7: ["ななじゅう"], 8: ["はちじゅう"], 9: ["きゅうじゅう"]}
_KANJI = "〇一二三四五六七八九"


def spoken_forms(n: int) -> set[str]:
    """Ways a reply could write a number from 10 to 99 other than digits (じゅうよん, 十四)."""
    if not 10 <= n <= 99:
        return set()
    tens, ones = divmod(n, 10)
    kana = {t + o for t in _KANA_TENS[tens] for o in (_KANA_ONES.get(ones) or [""])}
    kanji = ("" if tens == 1 else _KANJI[tens]) + "十" + (_KANJI[ones] if ones else "")
    return kana | {kanji}


def hint_leaks(text: str, report: Report) -> bool:
    """True when the reply states the right answer to a problem the child still has to fix.

    Numbers printed on the sheet (the problem, its label and their single digits) do not count: saying them gives
    nothing away. The model never sees an answer, so this catches one it worked out for itself."""
    t = unicodedata.normalize("NFKC", text or "")
    numbers = set(re.findall(r"\d+(?:\.\d+)?", t))
    for item in report.to_look_at:
        if not item.correct:
            continue
        on_sheet = f"{item.label} {item.problem}"
        printed = set(re.findall(r"\d+(?:\.\d+)?", on_sheet)) | set(re.findall(r"\d", on_sheet))
        said = numbers - printed
        if "あまり" in item.correct:
            q, r = (x.strip() for x in item.correct.split("あまり"))
            if q in numbers and r in numbers and (q in said or r in said):
                return True
            continue
        if item.correct in said:
            return True
        if item.correct.isdigit() and item.correct not in printed \
                and any(form in t for form in spoken_forms(int(item.correct))):
            return True
    return False


_SPOKEN = {"+": "たす", "−": "ひく", "×": "かける", "÷": "わる"}


def spoken(problem: str) -> str:
    """"23 − 9" → "23 ひく 9": reads naturally aloud."""
    return re.sub(r" ([+−×÷]) ", lambda m: f" {_SPOKEN[m.group(1)]} ", problem)


def hint_for(item: Item) -> str:
    """A code-written hint about HOW to work it out. It never contains the answer (see hint_leaks)."""
    if item.status == "blank":
        return f"{item.label} が まだ あいているよ。"
    simple = re.fullmatch(r"(\d+) [+−×÷] (\d+)", item.problem)
    lead = f"{item.label} の {spoken(item.problem)} を、もういちど みてみよう。"
    if not simple:
        return lead + "ゆっくり けいさんしてみよう。"
    a, b = int(simple.group(1)), int(simple.group(2))
    a1, b1 = a % 10, b % 10
    if item.op == "+":
        if a < 10 and b < 10 and a + b > 10:
            k = 10 - a
            return lead + f"{b}を {k}と {b - k}に わけて、{a}と {k}で 10を つくってみよう。"
        if a < 10 and b < 10:
            return lead + "ゆびで かぞえてみよう。"
        carry = "くりあがりに 気をつけてね。" if a1 + b1 >= 10 else ""
        return lead + f"一のくらいの {a1} たす {b1} から けいさんしよう。{carry}"
    if item.op == "-":
        if b < 10 < a and a1 < b:
            return lead + f"{a}から 10を ひいて、{10 - b}を たしてみよう。"
        if a < 10:
            return lead + "ゆびで かぞえてみよう。"
        if a // 10 == b // 10:
            return lead + "十のくらいは おなじだね。一のくらいだけ ひいてみよう。"
        if a1 < b1:
            return lead + f"一のくらいの {a1}から {b1}は ひけないね。十のくらいから 10を かりてこよう。"
        return lead + f"一のくらいの {a1} ひく {b1} から けいさんしよう。"
    if item.op == "*":
        if 2 <= b <= 9 and a <= 9:
            return lead + f"{a}のだんだよ。{a} かける {b - 1} の こたえに {a}を たすと みつかるよ。"
        return lead + f"{a}を {b}かい たすと かんがえてみよう。" if b <= 5 else lead + "ひっさんで やってみよう。"
    if item.op == "/" and b:
        return lead + f"{b}のだんで、{a}を こえない いちばん 大きい こたえを さがそう。"
    return lead + "ゆっくり けいさんしてみよう。"


def praise(report: Report) -> str:
    right, total = report.count("right"), report.checked
    if right == total:
        return f"{total}もん ぜんぶ せいかい！よく がんばったね！"
    return f"{total}もん中 {right}もん せいかい！よく がんばったね。"


def template_reply(report: Report) -> str:
    """The code-written reply: used when the model is down, unsafe, or gives an answer away."""
    if report.checked == 0:
        return "うまく よめなかったよ。あかるいところで、もういちど みせてくれる？"
    return compose(praise(report), report)


def compose(praise_text: str, report: Report) -> str:
    """The spoken reply: praise (the model's, once checked, or code's), then code's hint for one problem."""
    look = report.to_look_at
    return praise_text if not look else f"{praise_text} {hint_for(look[0])}"
