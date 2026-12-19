#!/usr/bin/env python3
"""
Gerador do Painel Executivo — Barco Hospital São João XXIII
=============================================================
Uso:
    python gerar_dashboard.py caminho/para/planilha.ods

Lê a planilha oficial (qualquer aba cujo nome contenha um ano de 4 dígitos,
ex: "2025", "2026", "2027"...), recalcula tudo, e gera um dashboard.html
pronto para publicar (Netlify, GitHub Pages, etc). Nenhuma edição de
código é necessária de um ano para o outro.
"""
import sys
import os
import json
import re
import argparse
import pandas as pd
from datetime import datetime
from parser import extract_all_years, extract_navigation_data

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_PATH = os.path.join(SCRIPT_DIR, "template.html")

import statistics

# Coordenadas conhecidas de municípios do Amazonas (lat, lng)
KNOWN_MUN_COORDS = {
    "Manaus": [-3.1187, -60.0212],
    "Alvarães": [-3.2273, -64.8007],
    "Alvaraes": [-3.2273, -64.8007],
    "Anamã": [-3.1187, -60.0212],
    "Anori": [-3.1187, -60.0212],
    "Barreirinha": [-2.7989, -57.0679],
    "Belém": [-1.4558, -48.5039],
    "Beruri": [-3.8987, -61.3616],
    "Boa Vista Do Ramos": [-2.7989, -57.0679],
    "Boa Vista do Ramos": [-2.7989, -57.0679],
    "Borba": [-4.3915, -59.5874],
    "Caapiranga": [-3.3154, -61.2206],
    "Careiro Castanho": [-3.8185, -60.3617],
    "Careiro da Várzea": [-3.221000, -59.826000],
    "Codajás": [-3.8305, -62.0658],
    "Itacoatiara": [-3.1386, -58.4449],
    "Itapiranga": [-2.7411, -58.0161],
    "Manacapuru": [-3.2997, -60.6206],
    "Manaquiri": [-3.4408, -60.4612],
    "Nhamundá": [-2.1875, -56.7136],
    "Novo Airão": [-2.6203, -60.9367],
    "Novo Aripuanã": [-5.1256, -60.3808],
    "Novo Remanço": [-3.2183, -59.0258],
    "Novo Remanso I": [-3.2183, -59.0258],
    "Novo Remanso II": [-3.2183, -59.0258],
    "Parintins": [-2.6283, -56.7358],
    "Silves": [-2.8125, -58.2536],
    "São Sebastião Do Uatumã": [-2.5592, -57.871000],
    "São Sebastião Do Uatumã ": [-2.572000, -57.871000],
    "Tefé": [-3.3542, -64.7108],
    "Tefé ": [-3.3542, -64.7108],
    "Urucará": [-2.5364, -57.7597],
    "Urucurituba": [-3.1284, -58.1496],
    # Municípios adicionais (2026)
    "Autazes": [-3.5897, -59.1531],
    "Barcelos": [-0.9750, -62.9239],
    "Maués": [-3.3836, -57.7186],
    "Maues": [-3.3836, -57.7186],
    "Nova Olinda Do Norte": [-3.8878, -59.0939],
    "Nova olinda\n Do norte": [-3.8878, -59.0939],
    # Municípios faltando da aba de navegação
    "Caimbé": [-3.3550, -64.7200],
    "Iranduba": [-3.2833, -60.1833],
    "Marajá": [-3.3700, -64.7500],
    # Variações com quebras de linha / espaços / maiúsculas (municípios que aparecem nos dados)
    "Careiro da\nVárzea": [-3.221000, -59.826000],
    "Careiro da Várzea": [-3.221000, -59.826000],
    "Nova Airão": [-2.6203, -60.9367],
    "Nova Olinda do Norte": [-3.8878, -59.0939],
    "Nova olinda\nDo norte": [-3.8878, -59.0939],
    "São Sebastião\nDo Uatumã": [-2.5592, -57.871000],
    "São Sebastião do Uatumã": [-2.5592, -57.871000],
    "Nova Remanso": [-2.6283, -56.7358],  # Parintins region
    # Comunidades (usar coordenadas aproximadas do município)
    "Cidade": [0.0, 0.0],
    "Cinturão Verde/ Tilheiro": [-3.8185, -60.3617],  # Careiro Castanho
    "Comunidade Bom Jesus": [-2.6203, -60.9367],  # Novo Airão
    "Comunidade Cametá do Ramos": [-2.7989, -57.0679],  # Barreirinha
    "Comunidade Castanhal": [-2.5364, -57.7597],  # Urucará
    "Comunidade Castanho": [-3.8987, -61.3616],  # Beruri
    "Comunidade Distrito\nTerra Preta": [-2.7989, -57.0679],  # Barreirinha
    "Comunidade Itapeaçu": [-3.1284, -58.1496],  # Urucurituba
    "Comunidade Itália": [-3.8987, -61.3616],  # Beruri
    "Comunidade Jacaré": [-3.2997, -60.6206],  # Manacapuru
    "Comunidade Janaucá": [-3.4408, -60.4612],  # Manaquiri
    "Comunidade Juruá": [-2.1875, -56.7136],  # Nhamundá
    "Comunidade Liberdade": [-3.746, -61.6575],  # Anori
    "Comunidade Miracauera": [-3.221, -59.826],  # Careiro da Várzea
    "Comunidade Nossa Senhora\nDo Carmo": [-2.7411, -58.0161],  # Itapiranga
    "Comunidade Santana\nDo massauari": [-2.7989, -57.0679],  # Boa Vista do Ramos
    "Comunidade Santana/ Cidade": [-2.5592, -57.871],  # São Sebastião do Uatumã
    "Comunidade São Jorge": [-3.3154, -61.2206],  # Caapiranga
    "Comunidade São João da Ilha": [-2.8125, -58.2536],  # Silves
    "Comunidade São Miguel\nDo Curuça": [-2.8125, -58.2536],  # Silves
    "Comunidade São Sebastião do\nTabocal": [-3.1284, -58.1496],  # Urucurituba
    "Comunidade Vencendor": [-5.1256, -60.3808],  # Novo Aripuanã
    "Comunidade Vila Rica\nDo Caviana": [-3.2997, -60.6206],  # Manacapuru
    "Comunidade Vila do Caiçara": [-4.3915, -59.5874],  # Borba
    "Comunidade Xiborena": [0.0, 0.0],
    "Icoaraci – COP30": [-1.4558, -48.5039],  # Belém
    "Murituba / Urucurizinho": [-3.8305, -62.0658],  # Codajás
    "Nova Airão": [-2.6203, -60.9367],
    "Nova Olinda do Norte": [-3.8878, -59.0939],
    "Nova olinda\nDo norte": [-3.8878, -59.0939],
    "Novo Remanso": [-2.6283, -56.7358],  # Parintins
    "São Sebastião do Uatumã": [-2.5592, -57.871],
    "marajai": [-3.3700, -64.7500],
}


def run_quality_checks(all_expeditions, data_by_year):
    warnings = []

    for year, d in data_by_year.items():
        exps = d["expeditions"]
        if not exps:
            warnings.append(f"Ano {year}: nenhuma expedição válida encontrada.")
            continue

        for e in exps:
            if e["geral"] == 0:
                warnings.append(f"{year} · Expedição {e['n']} ({e['mun']}): Atendimento Geral está zerado.")
            if not e.get("mun") or e["mun"].strip().lower() in ("nan", ""):
                warnings.append(f"{year} · Expedição {e['n']}: nome de município vazio.")

        gerais = [e["geral"] for e in exps if e["geral"] > 0]
        if len(gerais) >= 3:
            med = statistics.median(gerais)
            for e in exps:
                if e["geral"] > 0 and (e["geral"] > med * 2.2 or e["geral"] < med * 0.35):
                    warnings.append(
                        f"{year} · Expedição {e['n']} ({e['mun']}): Atendimento Geral = {e['geral']:,} "
                        f"foge muito da mediana do ano ({med:,.0f}) — vale conferir na planilha."
                        .replace(",", ".")
                    )

        seen = {}
        for e in exps:
            seen[e["n"]] = seen.get(e["n"], 0) + 1
        for n, count in seen.items():
            if count > 1:
                warnings.append(f"{year}: número de expedição {n} aparece {count} vezes (deveria ser único).")

        for e in exps:
            expected = e["saude"] + e["alim"]
            if e["geral"] > 0 and abs(e["geral"] - expected) > max(2, e["geral"] * 0.02):
                warnings.append(
                    f"{year} · Expedição {e['n']} ({e['mun']}): Total Geral ({e['geral']}) não bate com "
                    f"Saúde + Alimentação ({expected}) — confira a planilha."
                )

        for e in exps:
            if e.get("data"):
                found_years = re.findall(r'(20\d{2})', e["data"])
                if found_years and str(year) not in found_years:
                    warnings.append(
                        f"{year} · Expedição {e['n']} ({e['mun']}): data informada é \"{e['data']}\", "
                        f"que não contém o ano {year} — confira a planilha."
                    )

    return warnings


def build_dashboard(ods_path, output_path, proxy_url="", proxy_secret=""):
    if not os.path.isfile(ods_path):
        print("ERRO: Arquivo não encontrado: " + ods_path)
        sys.exit(1)

    print("Lendo planilha: " + ods_path)
    data_by_year = extract_all_years(ods_path)

    if not data_by_year:
        print("ERRO: Nenhuma aba com ano válido (ex: 2025, 2026) foi encontrada na planilha.")
        sys.exit(1)

    all_expeditions = []
    specialties_by_year = {}
    exams_by_year = {}

    navigation_raw = extract_navigation_data(ods_path)

    for year in sorted(data_by_year.keys()):
        d = data_by_year[year]
        exps = d["expeditions"]
        valid_exps = [e for e in exps if e["geral"] > 0 and e.get("mun") and e["mun"].strip().lower() not in ("nan", "")]
        for exp in valid_exps:
            key = f"{year}_{exp['n']}"
            nav_info = navigation_raw.get(key, {})
            exp["diesel"] = nav_info.get("diesel", None)
            exp["comunidade"] = nav_info.get("comunidade") if nav_info.get("comunidade") else ""
            exp["municipio_nav"] = nav_info.get("municipio", "")
            exp["observacoes"] = nav_info.get("observacoes", "")
        all_expeditions.extend(valid_exps)
        specialties_by_year[str(year)] = d["specialties"]
        exams_by_year[str(year)] = d["exams"]
        total_geral = sum(e["geral"] for e in valid_exps)
        print("   OK " + str(year) + ": " + str(len(valid_exps)) + " expedições . "
              + str(len(d["specialties"])) + " especialidades . " + str(len(d["exams"])) + " tipos de exame . "
              + str(total_geral) + " atendimentos gerais".replace(",", "."))

    if not os.path.isfile(TEMPLATE_PATH):
        print("ERRO: Arquivo de template não encontrado: " + TEMPLATE_PATH)
        sys.exit(1)

    print()
    print("Verificando qualidade dos dados...")
    warnings = run_quality_checks(all_expeditions, data_by_year)
    if warnings:
        print("AVISO: " + str(len(warnings)) + " ponto(s) de atenção encontrados (o arquivo será gerado mesmo assim):")
        for w in warnings:
            print("   * " + w)
    else:
        print("   OK Nenhuma inconsistencia encontrada.")

    template = open(TEMPLATE_PATH, encoding="utf-8").read()
    generated_at = datetime.now().strftime("%d/%m/%Y %H:%M")

    patient_data_by_year = {}
    days_data_by_year = {}

    navigation_data = {}
    for year in sorted(data_by_year.keys()):
        d = data_by_year[year]
        exps = d["expeditions"]
        valid_exps = [e for e in exps if e["geral"] > 0 and e.get("mun") and e.get("mun").strip().lower() not in ("nan", "")]
        total_pacientes = sum(e.get("pacientes", 0) for e in valid_exps)
        total_atendimentos = sum(e.get("geral", 0) for e in valid_exps)
        total_dias_atendimento = sum((e.get("diasAtendimento") or 0) for e in valid_exps)
        total_dias_expedicoes = len(valid_exps) * 7

        patient_data_by_year[str(year)] = {
            "atendimentos": total_atendimentos,
            "pacientes": total_pacientes
        }
        days_data_by_year[str(year)] = {
            "diasAtendimento": round(total_dias_atendimento, 1),
            "diasExpedicoes": total_dias_expedicoes,
            "expedicoes": len(valid_exps)
        }

        for exp in valid_exps:
            key = f"{year}_{exp['n']}"
            dias_val = exp.get("diasAtendimento")
            dias_total = round(float(dias_val)) if dias_val is not None else 0

            nav_info = navigation_raw.get(key, {})

            navigation_data[key] = {
                "municipio": nav_info.get("municipio", ""),
                "comunidade": exp.get("comunidade", ""),
                "data": exp.get("data", ""),
                "diasTotal": dias_total,
                "idaMin": nav_info.get("idaMin", 0),
                "voltaMin": nav_info.get("voltaMin", 0),
                "extraMin": 0,
                "nota": nav_info.get("observacoes", ""),
                "observacoes": nav_info.get("observacoes", ""),
                "diesel": nav_info.get("diesel", None),
            }

    html = template

    # INJETAR valueLabelPlugin IMEDIATAMENTE APÓS ALL_EXPEDITIONS,
    # ANTES de qualquer gráfico ser criado, para garantir que Chart.register()
    # seja executado antes de qualquer new Chart()
    valueLabelPlugin_js = '''
const valueLabelPlugin = {
  id: 'valueLabelPlugin',
  afterDatasetsDraw(chart){
    const {ctx} = chart;
    const root = document.documentElement;
    const textColor = getComputedStyle(root).getPropertyValue('--chart-axis-text').trim() || '#14202e';
    const chartType = chart.config?.type || chart.type;
    const isDoughnut = chartType === 'doughnut' || chartType === 'pie';
    const isLine = chartType === 'line';
    chart.data.datasets.forEach((ds, dsIndex)=>{
      const meta = chart.getDatasetMeta(dsIndex);
      meta.data.forEach((el, i)=>{
        const val = ds.data[i];
        if(val===undefined || val===null) return;
        ctx.save();
        ctx.fillStyle = textColor;
        ctx.font = "700 11px 'JetBrains Mono', monospace";
        if(isDoughnut){
          const ca = chart.chartArea;
          const centerX = (ca.left + ca.right) / 2;
          const centerY = (ca.top + ca.bottom) / 2;
          const metaData = meta.data[i];
          const startAngle = metaData.startAngle !== undefined ? metaData.startAngle : 0;
          const endAngle = metaData.endAngle !== undefined ? metaData.endAngle : 0;
          const angle = (startAngle + endAngle) / 2;
          const outerRadius = chart.outerRadius || 0;
          const radius = outerRadius * 0.82;
          const x = centerX + Math.cos(angle - Math.PI / 2) * radius;
          const y = centerY + Math.sin(angle - Math.PI / 2) * radius;
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(fmt(val), x, y);
        } else if(isLine){
          const pt = meta.data[i];
          ctx.textAlign = 'center';
          ctx.textBaseline = 'bottom';
          ctx.fillText(fmt(val), pt.x, pt.y - 6);
        } else {
          if(chart.options.indexAxis==='y'){
            ctx.textAlign = 'left';
            ctx.textBaseline = 'middle';
            ctx.fillText(fmt(val), el.x + 6, el.y);
          } else {
            ctx.textAlign = 'center';
            ctx.textBaseline = 'bottom';
            ctx.fillText(fmt(val), el.x, el.y - 4);
          }
        }
        ctx.restore();
      });
    });
  }
};

if(window.Chart) Chart.register(valueLabelPlugin);

'''
    # Substituir __ALL_EXPEDITIONS__ uma única vez, incluindo o plugin imediatamente após
    html = html.replace("__ALL_EXPEDITIONS__", json.dumps(all_expeditions, ensure_ascii=False) + valueLabelPlugin_js)

    html = html.replace("__SPECIALTIES_BY_YEAR__", json.dumps(specialties_by_year, ensure_ascii=False))
    html = html.replace("__EXAMS_BY_YEAR__", json.dumps(exams_by_year, ensure_ascii=False))
    html = html.replace("__PATIENT_DATA_BY_YEAR__", json.dumps(patient_data_by_year, ensure_ascii=False))
    html = html.replace("__DAYS_DATA_BY_YEAR__", json.dumps(days_data_by_year, ensure_ascii=False))
    html = html.replace("__NAVIGATION_DATA__", json.dumps(navigation_data, ensure_ascii=False))
    html = html.replace("__GENERATED_AT__", generated_at)
    html = html.replace("__PROXY_URL__", proxy_url)
    html = html.replace("__PROXY_SECRET__", proxy_secret)

    all_municipios = set()
    for year in sorted(data_by_year.keys()):
        for exp in data_by_year[year]["expeditions"]:
            if exp["geral"] == 0 or not exp.get("mun") or exp["mun"].strip().lower() in ("nan", ""):
                continue
            if exp.get("mun"):
                all_municipios.add(exp["mun"])
            key = f"{exp.get('year')}_{exp['n']}"
            if key in navigation_data:
                nav_municipio = navigation_data[key].get("municipio")
                if nav_municipio:
                    all_municipios.add(nav_municipio)

    MUN_COORDS = dict(KNOWN_MUN_COORDS)
    for mun in sorted(all_municipios):
        if mun not in MUN_COORDS:
            MUN_COORDS[mun] = [0.0, 0.0]
            print("   [AVISO] Municipio sem coordenada conhecida: {} (usando placeholder)".format(mun))

    MUN_COORDS_ESCAPED = {}
    for k, v in MUN_COORDS.items():
        key_escaped = k.replace('\n', '\\n').replace('\r', '\\r')
        MUN_COORDS_ESCAPED[key_escaped] = v

    mun_coords_js = json.dumps(MUN_COORDS_ESCAPED, ensure_ascii=False)
    start_marker = 'const MUN_COORDS = {'
    start_pos = html.find(start_marker)
    if start_pos != -1:
        brace_count = 0
        end_pos = start_pos
        for i, ch in enumerate(html[start_pos:]):
            if ch == '{':
                brace_count += 1
            elif ch == '}':
                brace_count -= 1
                if brace_count == 0:
                    end_pos = start_pos + i + 1
                    break
        if end_pos > start_pos:
            html = html[:start_pos] + 'const MUN_COORDS = ' + mun_coords_js + html[end_pos:]

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    total_geral_all = sum(e["geral"] for e in all_expeditions)
    print()
    print("OK Painel gerado com sucesso: " + output_path)
    print("   Total: {} expedições · {} atendimentos gerais".format(len(all_expeditions), "{:,}".format(total_geral_all).replace(",", ".")))
    print("   Anos incluídos: {}".format(", ".join(str(y) for y in sorted(data_by_year.keys()))))
    print("   Gerado em: {}".format(generated_at))
    if proxy_url:
        print("   Assistente de IA: conectado ao proxy ({})".format(proxy_url))
    else:
        print("   Assistente de IA: modo local (sem proxy configurado — use --proxy-url para ativar)")
    print()
    print("=>  Agora é só publicar o {} (ex: arrastar a pasta no https://app.netlify.com/drop)".format(output_path))


if __name__ == "__main__":
    parser_args = argparse.ArgumentParser(description="Gera o painel executivo a partir da planilha de expedições.")
    parser_args.add_argument("planilha", nargs="?", default="EXPEDICOES BHSJXXIII 2025_2026.ods",
                              help="Caminho para o arquivo .ods (padrão: EXPEDICOES BHSJXXIII 2025_2026.ods na mesma pasta)")
    parser_args.add_argument("-o", "--output", default="index.html",
                              help="Nome do arquivo de saída (padrão: index.html, pronto para publicar sem precisar renomear)")
    parser_args.add_argument("--proxy-url", default="https://api-ia-bhsj23.alsf.workers.dev",
                              help="URL do Cloudflare Worker (veja worker.js) para ativar a IA completa. "
                                   "Use --proxy-url \"\" para gerar sem IA de proxy (só o motor local).")
    parser_args.add_argument("--proxy-secret", default="",
                              help="Senha compartilhada com o Worker (DASHBOARD_SECRET) para proteger o proxy")
    args = parser_args.parse_args()
    build_dashboard(args.planilha, args.output, args.proxy_url, args.proxy_secret)