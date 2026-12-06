"""Install the bank case picker in the shared interview homepage."""
import argparse
import html
import json
from pathlib import Path
import re


def picker():
    here = Path(__file__).resolve().parent
    labels = json.loads((here.parents[2] / ".agents/skills/bank-material-eval/references/cases.json").read_text(encoding="utf8"))
    titles = {row["case"]: row["docName"] for row in json.loads(
        (here / "acceptance/result.json").read_text(encoding="utf8"))["rows"]}
    companies = "".join(f'<option value="{html.escape(k)}">{html.escape(v["name"])}</option>'
                        for k, v in labels["companies"].items())
    choices = "".join(f'<option data-company="{html.escape(c["company"])}" value="{html.escape(c["id"])}">'
                      f'{html.escape(c["id"])} · {html.escape(titles[c["id"]])}</option>' for c in labels["cases"])
    return f'''<form class="bank-launch" action="http://127.0.0.1:8766/live/bank.html#testing">
            <label for="bank-company">演示企业</label><select name="company" id="bank-company">{companies}</select>
            <label for="bank-case">材料用例</label><select name="case" id="bank-case">{choices}</select>
            <button class="primary">进入材料验收测试工作台</button>
            <script>(()=>{{
              const company=document.getElementById('bank-company'), cases=document.getElementById('bank-case');
              const all=Array.from(cases.options);
              const refresh=()=>cases.replaceChildren(...all.filter(o=>o.dataset.company===company.value));
              company.addEventListener('change',refresh);refresh();
            }})();</script></form>'''


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("homepage", type=Path)
    page = parser.parse_args().homepage
    content = page.read_text(encoding="utf8")
    pattern = r'<form class="bank-launch"[^>]*>.*?</form>'
    if len(re.findall(pattern, content, re.S)) != 1:
        parser.error("Expected exactly one bank-launch form in the existing interview homepage")
    updated = re.sub(pattern, lambda _: picker(), content, count=1, flags=re.S)
    if updated != content:
        page.write_text(updated, encoding="utf8")
