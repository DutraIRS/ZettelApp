"""LaTeX to MathML for the Android reading view (zettelapp.core.mathml)."""

from __future__ import annotations

import xml.etree.ElementTree as ET

import pytest

from zettelapp.core.mathml import MAX_LATEX, to_mathml
from zettelapp.core.render import NoteRenderer


def body(latex: str, display: bool = False) -> str:
    """The formula's MathML without the <math>, <semantics> and annotation around it."""
    out = to_mathml(latex, display)
    assert out is not None, latex
    ET.fromstring(out)  # well-formed
    return out.split("<semantics>", 1)[1].split("<annotation", 1)[0]


def op(char: str, extra: str = "") -> str:
    return f'<mo stretchy="false" lspace="0" rspace="0"{extra}>{char}</mo>'


def fence(char: str) -> str:
    return f'<mo stretchy="true" lspace="0" rspace="0" symmetric="true">{char}</mo>'


THIN, MEDIUM, THICK = (f'<mspace width="{w}em"/>' for w in ("0.1667", "0.2222", "0.2778"))


def test_scripts_fractions_and_roots():
    assert body("x^2") == "<msup><mi>x</mi><mn>2</mn></msup>"
    assert body("x_i^2") == "<msubsup><mi>x</mi><mi>i</mi><mn>2</mn></msubsup>"
    assert body(r"\frac{a}{b}") == "<mfrac><mi>a</mi><mi>b</mi></mfrac>"
    assert body(r"\frac12") == "<mfrac><mn>1</mn><mn>2</mn></mfrac>"
    assert body(r"\sqrt[3]{x}") == "<mroot><mi>x</mi><mn>3</mn></mroot>"
    assert body(r"\sqrt2") == "<msqrt><mn>2</mn></msqrt>"
    # Digits make one number, but a script takes one token, as in LaTeX.
    assert (
        body("3.14x^12") == "<mrow><mn>3.14</mn><msup><mi>x</mi><mn>1</mn></msup><mn>2</mn></mrow>"
    )


def test_spaces_follow_tex():
    assert body("a = -b + c") == (
        f"<mrow><mi>a</mi>{THICK}{op('=')}{THICK}{op('−')}<mi>b</mi>"
        f"{MEDIUM}{op('+')}{MEDIUM}<mi>c</mi></mrow>"
    )
    # No spaces around operators in a script; a thin one after a function, none before (.
    assert body("x^{a+b}") == f"<msup><mi>x</mi><mrow><mi>a</mi>{op('+')}<mi>b</mi></mrow></msup>"
    assert body(r"\sin x") == f"<mrow><mi>sin</mi>{THIN}<mi>x</mi></mrow>"
    assert body(r"\sin(x)") == f"<mrow><mi>sin</mi>{op('(')}<mi>x</mi>{op(')')}</mrow>"
    assert body("a, b") == f"<mrow><mi>a</mi>{op(',')}{THIN}<mi>b</mi></mrow>"
    assert body(r"a\quad b") == '<mrow><mi>a</mi><mspace width="1.0em"/><mi>b</mi></mrow>'
    assert body("a<b") == f"<mrow><mi>a</mi>{THICK}{op('&lt;')}{THICK}<mi>b</mi></mrow>"


def test_symbols_and_alphabets():
    assert body(r"\alpha\Gamma") == '<mrow><mi>α</mi><mi mathvariant="normal">Γ</mi></mrow>'
    assert body(r"\mathbb{R}\mathbf{v}\mathcal{L}\mathfrak{g}") == (
        "<mrow><mi>ℝ</mi><mi>𝐯</mi><mi>ℒ</mi><mi>𝔤</mi></mrow>"
    )
    assert body(r"\mathrm{d}x") == '<mrow><mi mathvariant="normal">d</mi><mi>x</mi></mrow>'
    assert body(r"\infty") == '<mi mathvariant="normal">∞</mi>'
    assert body(r"\text{if } x").startswith("<mrow><mtext>if </mtext>")
    assert body(r"\text{50\%}") == "<mtext>50%</mtext>"
    assert body(r"\hat{x}") == f'<mover accent="true"><mi>x</mi>{op("ˆ")}</mover>'


def test_big_operators_and_limits():
    sum_op = op("∑", ' largeop="true" movablelimits="true"')
    assert body(r"\sum_{i=1}^n i", display=True) == (
        f"<mrow><munderover>{sum_op}<mrow><mi>i</mi>{op('=')}<mn>1</mn></mrow><mi>n</mi>"
        f"</munderover>{THIN}<mi>i</mi></mrow>"
    )
    integral = op("∫", ' largeop="true" movablelimits="false"')
    assert body(r"\int_0^1").startswith(f"<msubsup>{integral}<mn>0</mn><mn>1</mn>")
    lim = op("lim", ' movablelimits="true"')
    assert body(r"\lim_{x\to0}").startswith(f"<munder>{lim}<mrow><mi>x</mi>")


def test_brackets():
    assert body(r"\left( \frac{a}{b} \right)") == (
        f"<mrow>{fence('(')}<mfrac><mi>a</mi><mi>b</mi></mfrac>{fence(')')}</mrow>"
    )
    assert body(r"\left. x \right|") == f"<mrow><mi>x</mi>{fence('|')}</mrow>"
    assert 'minsize="1.2em"' in body(r"\big( x \big)")
    assert body(r"\binom{n}{k}") == (
        f'<mrow>{fence("(")}<mfrac linethickness="0"><mi>n</mi><mi>k</mi></mfrac>'
        f"{fence(')')}</mrow>"
    )


def test_environments():
    matrix = body(r"\begin{pmatrix} a & b \\ c & d \end{pmatrix}")
    assert matrix == (
        f'<mrow>{fence("(")}<mtable displaystyle="false">'
        "<mtr><mtd><mi>a</mi></mtd><mtd><mi>b</mi></mtd></mtr>"
        "<mtr><mtd><mi>c</mi></mtd><mtd><mi>d</mi></mtd></mtr>"
        f"</mtable>{fence(')')}</mrow>"
    )
    cases = body(r"\begin{cases} 1 & x > 0 \\ 0 & \text{otherwise} \\ \end{cases}")
    assert cases.count("<mtr>") == 2  # the trailing \\ adds no row
    assert '<mtd style="text-align:left"><mtext>otherwise</mtext></mtd>' in cases
    aligned = body(r"\begin{aligned} x &= 1 \\ y &= 2 \end{aligned}", display=True)
    assert aligned.startswith('<mtable displaystyle="true"><mtr>')
    # The = after & is spaced on both sides, as LaTeX spaces it.
    assert (
        f'<mtd style="text-align:left;padding-left:0"><mrow>{THICK}{op("=")}{THICK}<mn>1</mn>'
        in aligned
    )
    assert body(r"\begin{array}{lr} a & b \end{array}").count("text-align:") == 2


@pytest.mark.parametrize(
    "latex",
    [r"\unknown", r"\frac{a}", "{", "a}", "x^", "a & b", r"a \\ b", r"\left( x", r"\begin{foo}",
     r"\begin{matrix} a \end{pmatrix}", "{" * 30 + "x" + "}" * 30, "", "x" * (MAX_LATEX + 1)],
)  # fmt: skip
def test_what_it_cannot_read_gives_none(latex: str):
    assert to_mathml(latex) is None


def test_the_math_element():
    out = to_mathml("a<b", display=True)
    assert out is not None
    assert out.startswith('<math display="block" dir="ltr"><semantics>')
    assert out.endswith(
        '<annotation encoding="application/x-tex">a&lt;b</annotation></semantics></math>'
    )
    assert to_mathml("x", display=False).startswith('<math dir="ltr">')


def test_renderer_writes_formulas_as_markup():
    renderer = NoteRenderer(lambda target: None, math_markup=to_mathml)
    page = renderer.render("Inline $x^2$ and\n\n$$\\frac{1}{2}$$\n\nbut $\\nope$ and `$code$`")
    assert "<msup><mi>x</mi><mn>2</mn></msup>" in page
    assert '<math display="block" dir="ltr">' in page
    assert "<code>\\nope</code>" in page  # what it cannot read shows as its source
    assert "<code>$code$</code>" in page
    # Without math_markup (or math_href) a formula stays text, as before.
    assert "<math" not in NoteRenderer(lambda target: None).render("$x^2$")
