"""
Extrai o snapshot das views SQL já embutido em html/friomax_dashboard.html para data/dashboard_snapshot.json.
O app Streamlit lê esse arquivo (não há PostgreSQL no Streamlit Community Cloud). Nenhum indicador é recalculado.

Uso:  python python/export_snapshot.py   (após python/build_html_dashboard.py)
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    html = (ROOT / "html" / "friomax_dashboard.html").read_text(encoding="utf-8")
    tpl = (ROOT / "python" / "dashboard_template.html").read_text(encoding="utf-8")
    prefix = tpl.split("__DATA__")[0][-60:]  # trecho do template imediatamente antes dos dados
    start = html.index(prefix) + len(prefix)
    data, _ = json.JSONDecoder().raw_decode(html[start:])
    assert {"rows", "lots", "monthly", "kpis"} <= set(data), "estrutura inesperada"
    out = ROOT / "data" / "dashboard_snapshot.json"
    out.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print(f"{out.relative_to(ROOT)}: {len(data['rows'])} itens, {len(data['lots'])} lotes, "
          f"{len(data['monthly'])} registros mensais")


if __name__ == "__main__":
    main()
