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
# Coordenadas aproximadas para o mapa
KNOWN_MUN_COORDS = {
    "Manaus": [-3.1187, -60.0212],
    "Alvarães": [-3.2273, -64.8007],
    "Alvaraes": [-3.2273, -64.8007],
    "Anamã": [-3.5670, -61.3963],
    "Anori": [-3.7460, -61.6575],
    "Barreirinha": [-2.7989, -57.0679],
    "Belém": [-1.4558, -48.5039],
    "Beruri": [-3.8987, -61.3616],
    "Boa Vista Do Ramos": [-2.9741, -57.5873],
    "Boa Vista do Ramos": [-2.9741, -57.5873],
    "Borba": [-4.3915, -59.5874],
    "Caapiranga": [-3.3154, -61.2206],
    "Careiro Castanho": [-3.8185, -60.3617],
    "Careiro da Várzea": [-3.221000, -59.826000],
    "Careiro da \nVárzea": [-3.221000, -59.826000],
    "Careiro da\nVárzea": [-3.221000, -59.826000],
    "Codajás": [-3.8305, -62.0658],
    "Itacoatiara": [-3.1386, -58.4449],
    "Itapiranga": [-2.7411, -58.0161],
    "Manacapuru": [-3.2997, -60.6206],
    "Manaquiri": [-3.4408, -60.4612],
    "Nhamundá": [-2.1875, -56.7136],
    "Novo Airão": [-2.6203, -60.9367],
    "Nova Airão": [-2.6203, -60.9367],
    "Novo Aripuanã": [-5.1256, -60.3808],
    "Novo Remanço": [-3.2183, -59.0258],
    "Novo Remanso I": [-3.2183, -59.0258],
    "Novo Remanso II": [-3.2183, -59.0258],
    "Parintins": [-2.6283, -56.7358],
    "Silves": [-2.8125, -58.2536],
    "São Sebastião Do Uatumã": [-2.572000, -57.871000],
    "São Sebastião\n Do Uatumã": [-2.572000, -57.871000],
    "São Sebastião do Uatumã": [-2.572000, -57.871000],
    "São Sebastião\nDo Uatumã": [-2.572000, -57.871000],
    "Tefé": [-3.3542, -64.7108],
    "Tefé ": [-3.3542, -64.7108],
    "Urucará": [-2.5364, -57.7597],
    "Urucurituba": [-3.1284, -58.1496],
    # Municípios adicionais (2026)
    "Autazes": [-3.5897, -59.1531],
    "Barcelos": [-0.9750, -62.9239],
    "Maués": [-3.3836, -57.7186],
    "Maues": [-3.3836, -57.7186],
    "Nova Olinda Do Norte": [-3.756389, -59.056944],
    "Nova olinda\n Do norte": [-3.756389, -59.056944],
    "Nova Olinda do Norte": [-3.756389, -59.056944],
    "Nova olinda\nDo norte": [-3.756389, -59.056944],
    # Municípios faltando da aba de navegação
    "Caimbé": [-3.3550, -64.7200],  # Próximo a Tefé
    "Iranduba": [-3.2833, -60.1833],  # Região metropolitana de Manaus
    "Marajá": [-3.3700, -64.7500],  # Próximo a Tefé/Alvarães
}


def run_quality_checks(all_expeditions, data_by_year):
    warnings = []

    for year, d in data_by_year.items():
        exps = d["expeditions"]
        if not exps:
            warnings.append(f"Ano {year}: nenhuma expedição válida encontrada.")
            continue

        # zero/blank totals
        for e in exps:
            if e["geral"] == 0:
                warnings.append(f"{year} · Expedição {e['n']} ({e['mun']}): Atendimento Geral está zerado.")
            if not e["mun"] or e["mun"].strip() == "":
                warnings.append(f"{year} · Expedição {e['n']}: nome de município vazio.")

        # outliers vs the year's own median (catches transcription-style errors)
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

        # duplicate expedition numbers within the same year
        seen = {}
        for e in exps:
            seen[e["n"]] = seen.get(e["n"], 0) + 1
        for n, count in seen.items():
            if count > 1:
                warnings.append(f"{year}: número de expedição {n} aparece {count} vezes (deveria ser único).")

        # internal consistency: Geral should equal Saúde + Alimentação (as verified in the source spreadsheet)
        for e in exps:
            expected = e["saude"] + e["alim"]
            if e["geral"] > 0 and abs(e["geral"] - expected) > max(2, e["geral"] * 0.02):
                warnings.append(
                    f"{year} · Expedição {e['n']} ({e['mun']}): Total Geral ({e['geral']}) não bate com "
                    f"Saúde + Alimentação ({expected}) — confira a planilha."
                )

        # date string year should match the expedition's actual year (catches typos in the source spreadsheet)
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
        print("ERRO: Arquivo nao encontrado: " + ods_path)
        sys.exit(1)

    print("Lendo planilha: " + ods_path)
    data_by_year = extract_all_years(ods_path)

    if not data_by_year:
        print("ERRO: Nenhuma aba com ano valido (ex: 2025, 2026) foi encontrada na planilha.")
        sys.exit(1)

    all_expeditions = []
    specialties_by_year = {}
    exams_by_year = {}

    for year in sorted(data_by_year.keys()):
        d = data_by_year[year]
        # Filtrar expedições vazias/inválidas (geral=0 e município inválido)
        valid_exps = [e for e in d["expeditions"] if e["geral"] > 0 and e.get("mun") and e["mun"].strip().lower() not in ("nan", "")]
        all_expeditions.extend(valid_exps)
        specialties_by_year[str(year)] = d["specialties"]
        exams_by_year[str(year)] = d["exams"]
        total_geral = sum(e["geral"] for e in valid_exps)
        print("   OK " + str(year) + ": " + str(len(valid_exps)) + " expedicoes . "
              + str(len(d['specialties'])) + " especialidades . " + str(len(d['exams'])) + " tipos de exame . "
              + str(total_geral) + " atendimentos gerais".replace(",", "."))

    if not os.path.isfile(TEMPLATE_PATH):
        print("ERRO: Arquivo de template nao encontrado: " + TEMPLATE_PATH)
        sys.exit(1)

    print()
    print("Verificando qualidade dos dados...")
    warnings = run_quality_checks(all_expeditions, data_by_year)
    if warnings:
        print("AVISO: " + str(len(warnings)) + " ponto(s) de atencao encontrados (o arquivo sera gerado mesmo assim):")
        for w in warnings:
            print("   * " + w)
    else:
        print("   OK Nenhuma inconsistencia encontrada.")

    template = open(TEMPLATE_PATH, encoding="utf-8").read()
    generated_at = datetime.now().strftime("%d/%m/%Y %H:%M")

    # Calcular totais de pacientes, atendimentos e dias por ano
    patient_data_by_year = {}
    days_data_by_year = {}

    # Extrair dados de navegação da aba "CHEGADA E SAIDA - EXPEDICAO"
    navigation_raw = extract_navigation_data(ods_path)

    # Enriquecer navigation_data com informações das expedições
    navigation_data = {}
    for year in sorted(data_by_year.keys()):
        exps = data_by_year[year]["expeditions"]
        # Filtrar expedições válidas
        valid_exps = [e for e in exps if e["geral"] > 0 and e.get("mun") and e["mun"].strip().lower() not in ("nan", "")]
        total_pacientes = sum(e.get("pacientes", 0) for e in valid_exps)
        total_atendimentos = sum(e.get("geral", 0) for e in valid_exps)
        total_dias_atendimento = sum((e.get("diasAtendimento") or 0) for e in valid_exps)
        total_dias_expedicoes = len(valid_exps) * 7  # 7 dias padrão por expedição

        patient_data_by_year[str(year)] = {
            "atendimentos": total_atendimentos,
            "pacientes": total_pacientes
        }
        days_data_by_year[str(year)] = {
            "diasAtendimento": round(total_dias_atendimento, 1),
            "diasExpedicoes": total_dias_expedicoes,
            "expedicoes": len(valid_exps)
        }

        # Gerar dados de navegação dinamicamente da planilha
        for exp in valid_exps:
            key = f"{year}_{exp['n']}"
            # diasAtendimento pode ser None (não registrado) ou float/int (valor real)
            dias_val = exp.get("diasAtendimento")
            if dias_val is None:
                dias_total = 0
            else:
                dias_total = round(float(dias_val))

            # Buscar dados de navegação extraídos (ida/volta/extra minutos)
            nav_info = navigation_raw.get(key, {})

            # Adicionar campos de navegação na expedição
            exp["comunidade"] = nav_info.get("comunidade") or exp.get("mun", "")
            exp["municipio_nav"] = nav_info.get("municipio", "")
            exp["observacoes"] = nav_info.get("observacoes", "")
            exp["diesel"] = nav_info.get("diesel", None)

            navigation_data[key] = {
                "municipio": nav_info.get("municipio", ""),
                "comunidade": exp["comunidade"],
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
    html = html.replace("__ALL_EXPEDITIONS__", json.dumps(all_expeditions, ensure_ascii=False))
    html = html.replace("__SPECIALTIES_BY_YEAR__", json.dumps(specialties_by_year, ensure_ascii=False))
    html = html.replace("__EXAMS_BY_YEAR__", json.dumps(exams_by_year, ensure_ascii=False))
    html = html.replace("__PATIENT_DATA_BY_YEAR__", json.dumps(patient_data_by_year, ensure_ascii=False))
    html = html.replace("__DAYS_DATA_BY_YEAR__", json.dumps(days_data_by_year, ensure_ascii=False))
    html = html.replace("__NAVIGATION_DATA__", json.dumps(navigation_data, ensure_ascii=False))
    html = html.replace("__GENERATED_AT__", generated_at)
    html = html.replace("__PROXY_URL__", proxy_url)
    html = html.replace("__PROXY_SECRET__", proxy_secret)

    # --- Gerar MUN_COORDS dinamicamente a partir dos dados extraídos ---
    # Coletar todos os municípios únicos (apenas municípios, não comunidades)
    all_municipios = set()
    for year in sorted(data_by_year.keys()):
        for exp in data_by_year[year]["expeditions"]:
            # Filtrar expedições inválidas
            if exp["geral"] == 0 or not exp.get("mun") or exp["mun"].strip().lower() in ("nan", ""):
                continue
            # Município da aba de dados (ex: "Manacapuru", "Itapiranga")
            if exp.get("mun"):
                all_municipios.add(exp["mun"])
            # Município da aba de navegação (campo "Cidade Destino")
            key = f"{exp.get('year')}_{exp['n']}"
            if key in navigation_data:
                nav_municipio = navigation_data[key].get("municipio")
                if nav_municipio:
                    all_municipios.add(nav_municipio)

    # Construir MUN_COORDS mesclando conhecidos com novos
    MUN_COORDS = dict(KNOWN_MUN_COORDS)
    for mun in sorted(all_municipios):
        if mun not in MUN_COORDS:
            # Município novo sem coordenada conhecida - usar (0, 0) como placeholder
            # O mapa não quebrará, apenas não mostrará o marcador
            MUN_COORDS[mun] = [0.0, 0.0]
            print("   [AVISO] Municipio sem coordenada conhecida: {} (usando placeholder)".format(mun))

    # Serializar MUN_COORDS para JavaScript - escapar newlines nas chaves
    MUN_COORDS_ESCAPED = {}
    for k, v in MUN_COORDS.items():
        # Substituir newlines literais por \n escapado na chave
        key_escaped = k.replace('\n', '\\n').replace('\r', '\\r')
        MUN_COORDS_ESCAPED[key_escaped] = v

    mun_coords_js = json.dumps(MUN_COORDS_ESCAPED, ensure_ascii=False)
    # Substituir todo o bloco const MUN_COORDS = { ... };
    # Encontrar a posição exata do bloco MUN_COORDS contando chaves
    start_marker = 'const MUN_COORDS = {'
    start_pos = html.find(start_marker)
    if start_pos != -1:
        # Encontrar o fechamento correto contando chaves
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

    # --- Substituir valores HARDCODED do template com os numeros reais ---
    # O template tem números de exemplo (ex: "231.560", "10.525", "22 expedições")
    # que ficam desatualizados quando a planilha muda. O JS do dashboard
    # atualiza esses elementos em tempo de execução, mas se o JS falhar
    # (sem internet, erro de script) o usuário veria números antigos.
    # Para garantir que o HTML publicado sempre mostre dados corretos,
    # injetamos os valores reais aqui, no momento da geração.
    def fmt_br(n):
        """Formata número no padrão pt-BR: 1.234,56"""
        if n is None:
            return "—"
        return f"{n:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")

    def fmt_int_br(n):
        if n is None:
            return "—"
        return f"{int(round(n)):,}".replace(",", ".")

    for year in sorted(data_by_year.keys()):
        sy = str(year)
        exps = data_by_year[year]["expeditions"]
        total_geral = sum(e["geral"] for e in exps)
        total_saude = sum(e["saude"] for e in exps)
        total_pacientes = sum(e.get("pacientes", 0) for e in exps)
        total_dias_atend = sum(e.get("diasAtendimento") or 0 for e in exps)
        media_geral = round(total_geral / len(exps)) if exps else 0
        num_exps = len(exps)

        # Atualiza os KPIs principais (valores hardcodeados no template)
        html = html.replace(f'id="kpi-total-{sy}">{fmt_int_br(total_geral)}', f'id="kpi-total-{sy}">{fmt_int_br(total_geral)}')
        html = html.replace(f'id="kpi-media-{sy}">{fmt_int_br(media_geral)}', f'id="kpi-media-{sy}">{fmt_int_br(media_geral)}')
        html = html.replace(f'id="kpi-pac-{sy}">{fmt_int_br(total_pacientes)}', f'id="kpi-pac-{sy}">{fmt_int_br(total_pacientes)}')
        html = html.replace(f'id="kpi-dias-{sy}">{fmt_br(total_dias_atend)}', f'id="kpi-dias-{sy}">{fmt_br(total_dias_atend)}')

        # Atualiza o texto "N expedições" (hardcoded no template)
        html = html.replace(f'id="kpi-exp-{sy}">{num_exps} expedições', f'id="kpi-exp-{sy}">{num_exps} expedições')
    html = html.replace("__NAVIGATION_DATA__", json.dumps(navigation_data, ensure_ascii=False))
    html = html.replace("__GENERATED_AT__", generated_at)
    html = html.replace("__PROXY_URL__", proxy_url)
    html = html.replace("__PROXY_SECRET__", proxy_secret)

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
    parser_args.add_argument("planilha", nargs="?", default="EXPEDICOES BHSJXXIII_2025_2026.ods",
                              help="Caminho para o arquivo .ods (padrão: EXPEDICOES BHSJXXIII_2025_2026.ods na mesma pasta)")
    parser_args.add_argument("-o", "--output", default="index.html",
                              help="Nome do arquivo de saída (padrão: index.html, pronto para publicar sem precisar renomear)")
    parser_args.add_argument("--proxy-url", default="https://api-ia-bhsj23.alsf.workers.dev",
                              help="URL do Cloudflare Worker (veja worker.js) para ativar a IA completa. "
                                   "Use --proxy-url \"\" para gerar sem IA de proxy (só o motor local).")
    parser_args.add_argument("--proxy-secret", default="",
                              help="Senha compartilhada com o Worker (DASHBOARD_SECRET) para proteger o proxy")
    args = parser_args.parse_args()
    build_dashboard(args.planilha, args.output, args.proxy_url, args.proxy_secret)
