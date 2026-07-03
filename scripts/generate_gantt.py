#!/usr/bin/env python3
"""Generate WBS Gantt chart for MSSQL+MySQL→EDB migration (Scenario C: 42 PM, 8 months).

Outputs: PNG, PDF, and Excel (.xlsx) with color-coded Gantt.
"""

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.font_manager as fm
import os

# ── Korean font setup ────────────────────────────────────────────────
# Clear stale cache, find NanumGothic, and force it globally.
cache_dir = os.path.expanduser("~/.cache/matplotlib")
if os.path.isdir(cache_dir):
    import shutil
    shutil.rmtree(cache_dir, ignore_errors=True)

_nanum = [f for f in fm.findSystemFonts() if "NanumGothic" in f and "Bold" not in f and "Extra" not in f]
if _nanum:
    fm.fontManager.addfont(_nanum[0])
    _prop = fm.FontProperties(fname=_nanum[0])
    _family = _prop.get_name()
else:
    _family = "NanumGothic"

plt.rcParams.update({
    "font.family": _family,
    "axes.unicode_minus": False,
    "font.size": 10,           # global base — bumped from default 8
})

# ═══════════════════════════════════════════════════════════════════
# Shared data
# ═══════════════════════════════════════════════════════════════════

ROLES = [
    "마이그레이션 엔지니어 1",
    "마이그레이션 엔지니어 2",
    "DB 마이그레이션 전문가",
    "QA 엔지니어",
    "PM (프로젝트 매니저)",
    "호스트 언어 개발자",
]

MONTHS = ["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8"]
MONTH_LABELS = [
    "M1\n분석+계획",
    "M2\nDDL+쿼리",
    "M3\nSP+트리거",
    "M4\n임베디드+셸",
    "M5\n호스트코드",
    "M6\n단위테스트",
    "M7\n통합테스트",
    "M8\nUAT",
]

# Colors
C_ANALYSIS   = "#4A90D9"
C_CAPABILITY = "#7B68EE"
C_DDL_QUERY  = "#2ECC71"
C_SP_TRIGGER = "#E67E22"
C_EMBEDDED   = "#F39C12"
C_HOST_CODE  = "#E74C3C"
C_UNIT_TEST  = "#1ABC9C"
C_INT_TEST   = "#3498DB"
C_UAT        = "#9B59B6"
C_MGMT       = "#95A5A6"
C_IDLE       = "#ECEFF1"

COLOR_NAMES = {
    C_ANALYSIS: "분석/계획", C_CAPABILITY: "Mimi 역량 구축",
    C_DDL_QUERY: "DDL+쿼리 변환", C_SP_TRIGGER: "SP/트리거 변환",
    C_EMBEDDED: "임베디드 SQL/셸", C_HOST_CODE: "호스트 코드 수정",
    C_UNIT_TEST: "단위 테스트", C_INT_TEST: "통합 테스트",
    C_UAT: "UAT/사인오프", C_MGMT: "PM 관리", C_IDLE: "대기",
}

# Tasks: (role_idx, m_start, m_end, color, label)
# Labels use plain Korean — professional but widely understood vocabulary.
# EDB DBA removed — client's DBA team provides DB environment and tuning support.
TASKS = [
    # 마이그레이션 엔지니어 1
    (0, 0, 0, C_CAPABILITY, "도구 준비 (파서/설정 개발)"),
    (0, 1, 1, C_DDL_QUERY,  "테이블+쿼리 일괄 변환"),
    (0, 2, 2, C_SP_TRIGGER, "프로시저 변환 (Cucu)"),
    (0, 3, 3, C_EMBEDDED,   "애플리케이션 내장 SQL 변환"),
    (0, 4, 4, C_HOST_CODE,  "애플리케이션 코드 수정 지원"),
    (0, 5, 5, C_UNIT_TEST,  "검증 스크립트 생성"),
    (0, 6, 6, C_INT_TEST,   "연계 흐름 검증"),
    (0, 7, 7, C_UAT,        "인수 테스트 지원"),
    # 마이그레이션 엔지니어 2
    (1, 0, 0, C_CAPABILITY, "도구 준비 (트리거/셸/EDB)"),
    (1, 1, 1, C_DDL_QUERY,  "쿼리 변환 검증"),
    (1, 2, 2, C_SP_TRIGGER, "트리거 변환 (Cucu)"),
    (1, 3, 3, C_EMBEDDED,   "배치 스크립트 SQL 변환"),
    (1, 4, 4, C_EMBEDDED,   "배치 스크립트 접속정보 변환"),
    (1, 5, 5, C_UNIT_TEST,  "프로시저/트리거 단건 검증"),
    (1, 6, 6, C_INT_TEST,   "프로시저→트리거→테이블 연쇄"),
    (1, 7, 7, C_UAT,        "인수 테스트 지원"),
    # DB 마이그레이션 전문가
    (2, 0, 0, C_ANALYSIS,   "소스 DB 현황 파악"),
    (2, 1, 1, C_DDL_QUERY,  "데이터 타입 매핑 확인"),
    (2, 2, 2, C_SP_TRIGGER, "프로시저 업무 로직 검토"),
    (2, 3, 3, C_SP_TRIGGER, "트리거 동작 방식 검증"),
    (2, 4, 4, C_HOST_CODE,  "SQL 방언 특이 케이스 처리"),
    (2, 5, 5, C_UNIT_TEST,  "변환 오류 분류/원인 분석"),
    (2, 6, 7, C_UAT,        "업무 관점 결과 동등성 검증"),
    # QA 엔지니어
    (3, 0, 0, C_ANALYSIS,   "테스트 전략 수립"),
    (3, 1, 2, C_IDLE,       "대기 (변환 완료 대기)"),
    (3, 3, 3, C_UNIT_TEST,  "테스트 도구/환경 준비"),
    (3, 4, 4, C_UNIT_TEST,  "코드 변경 회귀 테스트"),
    (3, 5, 5, C_UNIT_TEST,  "단위 테스트 실행/분류"),
    (3, 6, 6, C_INT_TEST,   "통합 테스트 실행/분류"),
    (3, 7, 7, C_UAT,        "인수 테스트 조율/증빙 수집"),
    # PM
    (4, 0, 0, C_MGMT, "범위 확정/작업 순서 계획"),
    (4, 1, 1, C_MGMT, "진행 관리/위험 점검"),
    (4, 2, 2, C_MGMT, "프로시저 검토 관리"),
    (4, 3, 3, C_MGMT, "진행 관리/코드 수정 조율"),
    (4, 4, 4, C_MGMT, "진행 관리/테스트 준비"),
    (4, 5, 5, C_MGMT, "단위 검증 관리/오류 배분"),
    (4, 6, 6, C_MGMT, "진행 관리/커버리지 확인"),
    (4, 7, 7, C_MGMT, "최종 승인/Go·No-Go 판정"),
    # 호스트 언어 개발자 (조건부 — ORM 미사용 시)
    (5, 0, 2, C_IDLE,      ""),
    (5, 3, 3, C_HOST_CODE,  "DB 드라이버 교체"),
    (5, 4, 4, C_HOST_CODE,  "파라미터/결과 매핑 수정"),
    (5, 5, 5, C_HOST_CODE,  "오류 처리 코드 수정"),
    (5, 6, 6, C_UNIT_TEST,  "코드 변경 회귀 테스트"),
    (5, 7, 7, C_IDLE,       ""),
]

# ═══════════════════════════════════════════════════════════════════
# 1. Matplotlib Gantt (PNG + PDF)
# ═══════════════════════════════════════════════════════════════════

def generate_chart():
    fig, ax = plt.subplots(figsize=(22, 11))

    bar_height = 0.72
    n_roles = len(ROLES)
    n_months = len(MONTHS)

    # Grid
    for i in range(n_months + 1):
        ax.axvline(x=i, color='#E0E0E0', linewidth=0.5, zorder=0)
    for i in range(n_roles + 1):
        ax.axhline(y=i, color='#E0E0E0', linewidth=0.5, zorder=0)

    # Phase bands (top)
    phase_bands = [
        (0, 1, C_ANALYSIS, "Phase A+B  분석+계획"),
        (1, 5, C_DDL_QUERY, "Phase C — 이관 실행"),
        (5, 6, C_UNIT_TEST, "Phase D  단위 테스트"),
        (6, 7, C_INT_TEST, "Phase E  통합 테스트"),
        (7, 8, C_UAT, "Phase F  UAT"),
    ]
    for start, end, color, label in phase_bands:
        ax.barh(n_roles + 0.5, end - start, left=start, height=0.6,
                color=color, alpha=0.3, edgecolor=color, linewidth=1.5, zorder=1)
        ax.text((start + end) / 2, n_roles + 0.5, label,
                ha='center', va='center', fontsize=10, fontweight='bold', color='#333', zorder=2)

    # Task bars
    for role_idx, m_start, m_end, color, label in TASKS:
        y = n_roles - 1 - role_idx
        width = m_end - m_start + 1
        short_label = label.replace(" / ", "\n").replace(" (", "\n(") if len(label) > 14 else label

        if color == C_IDLE:
            ax.barh(y, width, left=m_start, height=bar_height,
                    color=C_IDLE, edgecolor='#CCC', linewidth=0.5, zorder=1)
            if label:
                ax.text(m_start + width / 2, y, short_label,
                        ha='center', va='center', fontsize=7.5, color='#999', zorder=3)
        else:
            ax.barh(y, width, left=m_start, height=bar_height,
                    color=color, alpha=0.85, edgecolor='white', linewidth=1, zorder=2)
            if label:
                ax.text(m_start + width / 2, y, short_label,
                        ha='center', va='center', fontsize=8, color='white',
                        fontweight='bold', zorder=3,
                        bbox=dict(boxstyle='round,pad=0.1', facecolor=color, alpha=0.4, edgecolor='none'))

    # Axes
    ax.set_yticks(range(n_roles))
    ax.set_yticklabels(list(reversed(ROLES)), fontsize=11, fontweight='bold')
    ax.set_xticks([i + 0.5 for i in range(n_months)])
    ax.set_xticklabels(MONTH_LABELS, fontsize=10, fontweight='bold')
    ax.set_xlim(0, n_months)
    ax.set_ylim(-0.5, n_roles + 1.2)

    # Title
    ax.set_title(
        "MSSQL + MySQL → PostgreSQL EDB 마이그레이션 — WBS Gantt Chart\n"
        "시나리오 C: Mimi + Cucu  |  42 PM  |  8개월  |  6명\n"
        "※ PM: Person-Month (1인 1개월 전담 투입 공수 단위)",
        fontsize=15, fontweight='bold', pad=20, color='#1a235b')

    # Legend
    legend_items = [
        (C_ANALYSIS, "분석/계획"), (C_CAPABILITY, "Mimi 역량 구축"),
        (C_DDL_QUERY, "DDL+쿼리 변환"), (C_SP_TRIGGER, "SP/트리거 변환"),
        (C_EMBEDDED, "임베디드 SQL/셸"), (C_HOST_CODE, "호스트 코드 수정"),
        (C_UNIT_TEST, "단위 테스트"), (C_INT_TEST, "통합 테스트"),
        (C_UAT, "UAT/사인오프"), (C_MGMT, "PM 관리"),
    ]
    handles = [mpatches.Patch(color=c, label=l) for c, l in legend_items]
    ax.legend(handles=handles, loc='lower center', ncol=5, fontsize=9,
              bbox_to_anchor=(0.5, -0.11), frameon=True, fancybox=True)

    # PM footnote
    pm_text = (
        "월별 PM:  M1=5  M2=4  M3=4  M4=6  M5=6  M6=6  M7=6  M8=5  →  합계 42 PM  "
        "(EDB DBA는 고객사 제공 — 환경 구축, DDL 검토, 성능 튜닝, 전환 리허설)"
    )
    fig.text(0.5, 0.02, pm_text, ha='center', fontsize=9, color='#666', style='italic')

    # Gate markers
    for x, label in [(1, "Gate 1\n범위 확정"), (5, "Gate 2\nSP 검토 완료"),
                     (6, "Gate 3\n단위 통과"), (8, "Gate 4\n사인오프")]:
        ax.axvline(x=x, color='#E74C3C', linewidth=2, linestyle='--', alpha=0.6, zorder=1)
        ax.text(x, -0.8, label, ha='center', va='top', fontsize=9,
                color='#E74C3C', fontweight='bold')

    plt.tight_layout()
    plt.subplots_adjust(bottom=0.12)

    for out in ["docs/proposals/MSSQL_MySQL_to_EDB_WBS_Gantt.png",
                "docs/proposals/MSSQL_MySQL_to_EDB_WBS_Gantt.pdf"]:
        fig.savefig(out, dpi=200, bbox_inches='tight', facecolor='white')
        print(f"Generated: {out}")
    plt.close(fig)


# ═══════════════════════════════════════════════════════════════════
# 2. Excel workbook
# ═══════════════════════════════════════════════════════════════════

def generate_excel():
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()

    # ── Sheet 1: Gantt ────────────────────────────────────────────
    ws = wb.active
    ws.title = "WBS Gantt"

    thin = Side(style='thin', color='CCCCCC')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    header_font = Font(name='맑은 고딕', size=11, bold=True, color='FFFFFF')
    header_fill = PatternFill(start_color='1A235B', end_color='1A235B', fill_type='solid')
    cell_font = Font(name='맑은 고딕', size=10)
    wrap = Alignment(wrap_text=True, vertical='center', horizontal='center')
    left_wrap = Alignment(wrap_text=True, vertical='center', horizontal='left')

    # Title
    ws.merge_cells('A1:I1')
    c = ws['A1']
    c.value = "MSSQL + MySQL → PostgreSQL EDB 마이그레이션 — WBS Gantt (시나리오 C: 42 PM, 8개월)"
    c.font = Font(name='맑은 고딕', size=14, bold=True, color='1A235B')
    c.alignment = Alignment(horizontal='center', vertical='center')
    ws.row_dimensions[1].height = 30

    ws.merge_cells('A2:I2')
    c2 = ws['A2']
    c2.value = "※ PM: Person-Month (1인 1개월 전담 투입 공수 단위)"
    c2.font = Font(name='맑은 고딕', size=9, italic=True, color='666666')
    c2.alignment = Alignment(horizontal='center')

    # Headers
    headers = ["역할"] + MONTH_LABELS
    for j, h in enumerate(headers, 1):
        c = ws.cell(row=4, column=j, value=h.replace('\n', ' '))
        c.font = header_font
        c.fill = header_fill
        c.alignment = wrap
        c.border = border

    ws.column_dimensions['A'].width = 22
    for j in range(2, 10):
        ws.column_dimensions[get_column_letter(j)].width = 22

    # Color map for Excel fills (strip '#')
    def hex_fill(hex_color, alpha=1.0):
        h = hex_color.lstrip('#')
        if alpha < 1.0:
            r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
            r = int(r + (255 - r) * (1 - alpha))
            g = int(g + (255 - g) * (1 - alpha))
            b = int(b + (255 - b) * (1 - alpha))
            h = f'{r:02X}{g:02X}{b:02X}'
        return PatternFill(start_color=h, end_color=h, fill_type='solid')

    def font_for(color):
        if color in (C_IDLE,):
            return Font(name='맑은 고딕', size=9, color='999999')
        return Font(name='맑은 고딕', size=9, bold=True, color='FFFFFF')

    # Build a grid: role × month → (color, label)
    grid = {}
    for role_idx, m_start, m_end, color, label in TASKS:
        for m in range(m_start, m_end + 1):
            grid[(role_idx, m)] = (color, label if m == m_start else "")

    # Write cells
    for i, role in enumerate(ROLES):
        row = 5 + i
        ws.cell(row=row, column=1, value=role).font = Font(name='맑은 고딕', size=10, bold=True)
        ws.cell(row=row, column=1).alignment = left_wrap
        ws.cell(row=row, column=1).border = border
        ws.row_dimensions[row].height = 45

        for m in range(8):
            col = 2 + m
            color, label = grid.get((i, m), (C_IDLE, ""))
            c = ws.cell(row=row, column=col, value=label)
            c.fill = hex_fill(color, 0.85 if color != C_IDLE else 1.0)
            c.font = font_for(color)
            c.alignment = wrap
            c.border = border

    # Phase row
    row_phase = 5 + len(ROLES) + 1
    ws.cell(row=row_phase, column=1, value="단계").font = Font(name='맑은 고딕', size=10, bold=True)
    phases = [
        ("Phase A+B 분석+계획", C_ANALYSIS),
        ("Phase C 이관 실행", C_DDL_QUERY),
        ("Phase C 이관 실행", C_SP_TRIGGER),
        ("Phase C 이관 실행", C_EMBEDDED),
        ("Phase C 이관 실행", C_HOST_CODE),
        ("Phase D 단위 테스트", C_UNIT_TEST),
        ("Phase E 통합 테스트", C_INT_TEST),
        ("Phase F UAT", C_UAT),
    ]
    for m, (ph, color) in enumerate(phases):
        c = ws.cell(row=row_phase, column=2 + m, value=ph)
        c.fill = hex_fill(color, 0.3)
        c.font = Font(name='맑은 고딕', size=9, bold=True, color='333333')
        c.alignment = wrap
        c.border = border
    ws.row_dimensions[row_phase].height = 30

    # Gate row
    row_gate = row_phase + 1
    ws.cell(row=row_gate, column=1, value="게이트").font = Font(name='맑은 고딕', size=10, bold=True)
    gates = {0: "Gate 1 범위 확정", 4: "Gate 2 SP 검토 완료", 5: "Gate 3 단위 통과", 7: "Gate 4 사인오프"}
    for m in range(8):
        c = ws.cell(row=row_gate, column=2 + m, value=gates.get(m, ""))
        if m in gates:
            c.font = Font(name='맑은 고딕', size=9, bold=True, color='E74C3C')
        c.alignment = wrap
        c.border = border

    # ── Sheet 2: PM 배분 ──────────────────────────────────────────
    ws2 = wb.create_sheet("PM 배분")

    ws2.merge_cells('A1:I1')
    ws2['A1'].value = "월별 PM 배분 (시나리오 C: 42 PM)"
    ws2['A1'].font = Font(name='맑은 고딕', size=14, bold=True, color='1A235B')
    ws2['A1'].alignment = Alignment(horizontal='center')

    pm_headers = ["역할", "M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "합계"]
    for j, h in enumerate(pm_headers, 1):
        c = ws2.cell(row=3, column=j, value=h)
        c.font = header_font
        c.fill = header_fill
        c.alignment = wrap
        c.border = border

    # Total = exactly 42 PM from our 6 people.
    # Client provides EDB DBA (환경 구축, DDL 검토, 성능 튜닝, 전환 리허설).
    #                            M1  M2   M3  M4   M5  M6   M7  M8  = sum
    pm_data = [
        ("마이그레이션 엔지니어 1", [1,  1,   1,  1,   1,  1,   1,  1  ]),  # 8
        ("마이그레이션 엔지니어 2", [1,  1,   1,  1,   1,  1,   1,  1  ]),  # 8
        ("DB 마이그레이션 전문가",       [1,  1,   1,  1,   1,  1,   1,  1  ]),  # 8
        ("QA 엔지니어",              [1,  0,   0,  1,   1,  1,   1,  1  ]),  # 6
        ("PM",                       [1,  1,   1,  0.5, 0.5,0.5, 0.5,1  ]),  # 6
        ("호스트 언어 개발자 *",      [0,  0,   0,  1.5, 1.5,1.5, 1.5,0  ]),  # 6
    ]                                                                       # 8+8+8+6+6+6 = 42
    ws2.column_dimensions['A'].width = 24
    for j in range(2, 11):
        ws2.column_dimensions[get_column_letter(j)].width = 8

    for i, (role, months) in enumerate(pm_data):
        row = 4 + i
        ws2.cell(row=row, column=1, value=role).font = cell_font
        ws2.cell(row=row, column=1).alignment = left_wrap
        ws2.cell(row=row, column=1).border = border
        total = 0
        for m, val in enumerate(months):
            c = ws2.cell(row=row, column=2 + m, value=val if val > 0 else "")
            c.font = cell_font
            c.alignment = wrap
            c.border = border
            if val == 0:
                c.fill = hex_fill(C_IDLE)
            total += val
        c = ws2.cell(row=row, column=10, value=total)
        c.font = Font(name='맑은 고딕', size=10, bold=True)
        c.alignment = wrap
        c.border = border

    # Totals row
    row_total = 4 + len(pm_data)
    ws2.cell(row=row_total, column=1, value="월별 합계").font = Font(name='맑은 고딕', size=10, bold=True)
    ws2.cell(row=row_total, column=1).fill = hex_fill('#E8F0FE')
    ws2.cell(row=row_total, column=1).border = border
    grand = 0
    for m in range(8):
        col_sum = sum(pm_data[r][1][m] for r in range(len(pm_data)))
        c = ws2.cell(row=row_total, column=2 + m, value=col_sum)
        c.font = Font(name='맑은 고딕', size=10, bold=True)
        c.fill = hex_fill('#E8F0FE')
        c.alignment = wrap
        c.border = border
        grand += col_sum
    c = ws2.cell(row=row_total, column=10, value=grand)
    c.font = Font(name='맑은 고딕', size=11, bold=True, color='1A235B')
    c.fill = hex_fill('#E8F0FE')
    c.alignment = wrap
    c.border = border

    ws2.cell(row=row_total + 2, column=1, value="* 호스트 언어 개발자는 Scope Q2 (ORM vs Raw 드라이버) 결과에 따라 조건부 투입").font = Font(name='맑은 고딕', size=9, italic=True, color='666666')
    ws2.merge_cells(start_row=row_total+2, start_column=1, end_row=row_total+2, end_column=9)

    # ── Sheet 3: 작업 설명 ─────────────────────────────────────────
    ws3 = wb.create_sheet("작업 설명")

    ws3.merge_cells('A1:D1')
    ws3['A1'].value = "WBS 작업 항목 설명 — 각 작업이 무엇을 하는지 쉽게 이해할 수 있도록 정리한 표입니다."
    ws3['A1'].font = Font(name='맑은 고딕', size=13, bold=True, color='1A235B')
    ws3['A1'].alignment = Alignment(horizontal='left', vertical='center')
    ws3.row_dimensions[1].height = 30

    ws3.merge_cells('A2:D2')
    ws3['A2'].value = "※ PM: Person-Month — 1명이 1개월 전담 투입하는 공수 단위 (Man-Month와 동일)"
    ws3['A2'].font = Font(name='맑은 고딕', size=9, italic=True, color='666666')

    # Headers
    desc_headers = ["시기", "작업명", "담당", "무엇을 하는 작업인가"]
    for j, h in enumerate(desc_headers, 1):
        c = ws3.cell(row=4, column=j, value=h)
        c.font = header_font
        c.fill = header_fill
        c.alignment = wrap
        c.border = border

    ws3.column_dimensions['A'].width = 16
    ws3.column_dimensions['B'].width = 28
    ws3.column_dimensions['C'].width = 22
    ws3.column_dimensions['D'].width = 70

    # Task descriptions in plain language
    descriptions = [
        # M1 분석+계획
        ("M1 분석+계획", "도구 준비 (파서/설정 개발)", "엔지니어 1, 2",
         "Mimi가 MSSQL과 MySQL의 SQL을 읽고 변환할 수 있도록, SQL 문법 분석기(파서)와 데이터 타입 변환 규칙(설정 파일)을 새로 만드는 작업입니다. 한 번 만들어 두면 이후 같은 유형의 프로젝트에 재사용됩니다."),
        ("M1", "소스 DB 현황 파악", "DB 전문가",
         "원본 데이터베이스(MSSQL, MySQL)에 어떤 테이블, 쿼리, 프로시저, 트리거가 있는지 전수 조사합니다. 각 항목의 복잡도를 분류하여 위험도를 사전에 파악합니다."),
        ("M1", "DB 서버 환경 구축", "고객사 DBA ☆",
         "마이그레이션 결과물을 넣고 테스트할 타겟 DB 서버(EDB/PostgreSQL)를 개발용·테스트용·인수용 3개 환경으로 설치하고 준비합니다. ☆ 고객사 DBA 팀이 수행하며, 당사 엔지니어가 요구사항을 전달합니다."),
        ("M1", "테스트 전략 수립", "QA 엔지니어",
         "22,000건 이상의 아티팩트를 어떤 기준으로 검증할 것인지 방법과 기준을 미리 정합니다. 행 수 비교, 체크섬, 결과값 동등성 검증 등의 방식을 선택합니다."),
        ("M1", "범위 확정 / 작업 순서 계획", "PM",
         "고객과 협의하여 마이그레이션 대상 범위를 확정하고, DDL→쿼리→프로시저→트리거→배치 순서로 작업 파도(웨이브)를 계획합니다."),

        # M2 DDL+쿼리
        ("M2 DDL+쿼리", "테이블+쿼리 일괄 변환", "엔지니어 1",
         "Mimi를 사용하여 ~11,000건의 SQL 쿼리와 테이블 정의(DDL)를 한꺼번에 자동 변환합니다. 각 변환 결과에 신뢰도 점수가 매겨지며, 높은 점수(0.8 이상)는 자동 승인, 낮은 점수는 수동 검토 대상이 됩니다."),
        ("M2", "쿼리 변환 검증", "엔지니어 2",
         "엔지니어 1이 일괄 변환한 쿼리들의 결과가 올바른지 샘플 검증하고, 오류가 발견되면 변환 규칙을 보정합니다."),
        ("M2", "데이터 타입 매핑 확인", "DB 전문가",
         "MSSQL/MySQL의 데이터 타입(예: datetime2, nvarchar, tinyint)이 EDB의 타입(timestamp, varchar, boolean 등)으로 정확하게 변환되었는지 확인합니다."),
        ("M2", "타겟 테이블 구조 검토", "고객사 DBA ☆",
         "변환된 테이블 구조(DDL)가 EDB에서 정상 동작하는지, 인덱스와 제약 조건이 제대로 생성되는지 검토합니다. ☆ 고객사 DBA가 수행, 당사 SME가 변환 의도를 설명합니다."),

        # M3 SP+트리거
        ("M3 SP+트리거", "프로시저 변환 (Cucu)", "엔지니어 1",
         "~3,300건의 저장 프로시저를 Cucu를 사용하여 변환합니다. Cucu는 프로시저 안의 업무 로직(BOM 전개, 원가 계산 등)을 이해하고, T-SQL을 PL/pgSQL로 재작성합니다. 각 변환은 자동 검토(리뷰어)를 거칩니다."),
        ("M3", "트리거 변환 (Cucu)", "엔지니어 2",
         "~200-500건의 트리거를 변환합니다. MSSQL 트리거는 '한 번에 여러 행 처리'(문장 단위)이고, PostgreSQL은 '한 행씩 처리'(행 단위)라서 동작 방식이 다릅니다. 이 차이를 정확히 반영해야 합니다."),
        ("M3", "프로시저 업무 로직 검토", "DB 전문가",
         "변환된 프로시저가 원래의 업무 로직(재고 계산, MRP, 원가 집계 등)을 정확히 수행하는지 업무 전문가 관점에서 검토합니다. 이 단계를 'Gate 2 검토'라 합니다."),
        ("M3", "EPAS 호환성 검증", "고객사 DBA ☆",
         "EDB의 MSSQL/Oracle 호환 기능(EDB-SPL)이 변환된 프로시저에서 제대로 동작하는지 확인합니다. ☆ 고객사 DBA가 EPAS 설정을 담당, 당사 엔지니어가 변환 결과를 제공합니다."),

        # M4 임베디드+셸
        ("M4 임베디드+셸", "애플리케이션 내장 SQL 변환", "엔지니어 1",
         "Java, C# 등 애플리케이션 소스 코드 안에 들어 있는 ~6,600건의 SQL 문장을 찾아서(추출) 변환합니다. 코드 안에 숨어 있는 SQL을 찾아내는 것이 핵심입니다."),
        ("M4", "배치 스크립트 SQL 변환", "엔지니어 2",
         "야간 배치 등에 사용되는 ~1,100건의 셸 스크립트 안에 들어 있는 SQL과 DB 접속 명령어(sqlcmd, mysql 등)를 PostgreSQL용(psql)으로 변환합니다."),
        ("M4", "트리거 동작 방식 검증", "DB 전문가",
         "M3에서 변환한 트리거가 원본과 동일하게 동작하는지 검증합니다. 특히 '한꺼번에 여러 건 입력' 시나리오에서 결과가 달라지지 않는지 확인합니다."),

        # M5 호스트코드
        ("M5 호스트코드", "애플리케이션 코드 수정 지원", "엔지니어 1",
         "SQL은 변환되었지만, 그 SQL을 사용하는 Java/C# 코드도 함께 수정해야 합니다. DB 드라이버 교체, 파라미터 전달 방식 변경, 결과값 읽기 방식 변경 등 SQL 주변 코드를 수정하도록 지원합니다."),
        ("M5", "DB 드라이버 교체", "호스트 개발자",
         "애플리케이션이 DB에 접속하는 부분을 MSSQL/MySQL 전용 드라이버에서 PostgreSQL 드라이버로 교체합니다. 접속 URL, 인증 방식 등이 달라집니다."),
        ("M5", "파라미터/결과 매핑 수정", "호스트 개발자",
         "SQL에 값을 전달하는 방식(파라미터 바인딩)과 결과를 읽는 방식(ResultSet 매핑)이 DB마다 다릅니다. 예: MSSQL의 setNString → PG의 setString, getInt → getDouble 등."),
        ("M5", "SQL 방언 특이 케이스 처리", "DB 전문가",
         "자동 변환이 어려운 특이한 SQL 패턴(예: PIVOT, MERGE의 특수 구문, 동적 SQL)을 수동으로 처리합니다."),

        # M6 단위테스트
        ("M6 단위테스트", "검증 스크립트 생성", "엔지니어 1",
         "Mimi가 변환된 각 항목(테이블, 쿼리, 프로시저)에 대해 '원본과 결과가 같은지' 확인하는 검증 SQL을 자동 생성합니다. 행 수 비교, 체크섬, 샘플 데이터 비교 등을 포함합니다."),
        ("M6", "프로시저/트리거 단건 검증", "엔지니어 2",
         "변환된 프로시저와 트리거를 하나씩 실행하여 원본과 동일한 결과를 내는지 확인합니다."),
        ("M6", "변환 오류 분류 / 원인 분석", "DB 전문가",
         "검증에서 발견된 차이(불일치)를 '반올림 오차', '로직 오류', '범위 차이' 등으로 분류하고, 각각의 원인을 찾아 수정합니다."),
        ("M6", "단위 테스트 실행 / 분류", "QA 엔지니어",
         "자동 생성된 검증 스크립트를 타겟 DB에서 실행하고, 통과/실패를 기록합니다. 실패 건은 원인별로 분류하여 담당자에게 배분합니다."),
        ("M6", "오류 처리 코드 수정", "호스트 개발자",
         "DB 오류를 잡아내는 코드(try-catch)에서 사용하는 예외 클래스와 오류 코드가 DB마다 다릅니다. MSSQL용 오류 처리를 PostgreSQL용으로 수정합니다."),

        # M7 통합테스트
        ("M7 통합테스트", "연계 흐름 검증", "엔지니어 1",
         "Mimi의 마이그레이션 그래프를 사용하여 테이블-프로시저-트리거 간의 모든 의존 관계가 빠짐없이 변환되었는지 확인합니다."),
        ("M7", "프로시저→트리거→테이블 연쇄", "엔지니어 2",
         "프로시저가 트리거를 발동시키고, 트리거가 다른 테이블을 변경하는 연쇄 흐름을 처음부터 끝까지 실행하여 정상 동작을 확인합니다."),
        ("M7", "통합 테스트 실행 / 분류", "QA 엔지니어",
         "여러 오브젝트가 연결된 업무 시나리오(예: 출하→재고 차감→알림 생성)를 타겟 DB에서 실행하고, 원본 DB 결과와 비교합니다."),
        ("M7", "성능 테스트 / 인덱스 최적화", "고객사 DBA ☆",
         "변환된 쿼리와 프로시저의 실행 속도가 허용 범위 안에 있는지 확인합니다. ☆ 고객사 DBA가 인덱스 추가, 실행 계획 조정 등 튜닝을 수행합니다."),
        ("M7", "코드 변경 회귀 테스트", "호스트 개발자",
         "M5에서 수정한 애플리케이션 코드가 기존 기능을 깨뜨리지 않았는지 전체적으로 재확인합니다."),

        # M8 UAT
        ("M8 인수테스트", "인수 테스트 지원", "엔지니어 1, 2",
         "실제 업무 담당자가 테스트하는 과정을 기술적으로 지원합니다. 전환 절차(런북)를 작성하고, 문제 발생 시 원인을 분석합니다."),
        ("M8", "업무 관점 결과 동등성 검증", "DB 전문가",
         "업무 담당자와 함께 실제 업무 질의(예: 월 마감 보고서, 재고 현황)를 원본 DB와 타겟 DB에서 각각 실행하여 결과가 동일한지 확인합니다."),
        ("M8", "인수 테스트 조율 / 증빙 수집", "QA 엔지니어",
         "각 항목의 검증 증빙(스크린샷, 비교 결과, 테스트 로그)을 수집하고 정리하여 최종 승인 자료를 만듭니다."),
        ("M8", "전환 리허설 / 롤백 검증", "고객사 DBA ☆",
         "실제 전환(컷오버)을 연습합니다. ☆ 고객사 DBA가 전환/롤백 절차를 실행, 당사 PM이 조율합니다."),
        ("M8", "최종 승인 / Go·No-Go 판정", "PM",
         "모든 검증 결과를 종합하여 '전환해도 괜찮다(Go)' 또는 '아직 안 된다(No-Go)' 최종 판정을 내립니다. 업무 책임자의 서명을 받습니다."),
    ]

    # Write description rows
    cat_fill = PatternFill(start_color='E8F0FE', end_color='E8F0FE', fill_type='solid')
    cat_font = Font(name='맑은 고딕', size=10, bold=True, color='1A235B')
    desc_font = Font(name='맑은 고딕', size=10)
    desc_wrap = Alignment(wrap_text=True, vertical='top', horizontal='left')

    row = 5
    prev_month = ""
    for month, task, owner, desc in descriptions:
        # Month category header row
        if month != prev_month:
            ws3.cell(row=row, column=1, value=month).font = cat_font
            ws3.cell(row=row, column=1).fill = cat_fill
            ws3.cell(row=row, column=1).alignment = desc_wrap
            ws3.cell(row=row, column=1).border = border
            prev_month = month
        else:
            ws3.cell(row=row, column=1, value="").border = border

        ws3.cell(row=row, column=2, value=task).font = Font(name='맑은 고딕', size=10, bold=True)
        ws3.cell(row=row, column=2).alignment = desc_wrap
        ws3.cell(row=row, column=2).border = border

        ws3.cell(row=row, column=3, value=owner).font = desc_font
        ws3.cell(row=row, column=3).alignment = desc_wrap
        ws3.cell(row=row, column=3).border = border

        ws3.cell(row=row, column=4, value=desc).font = desc_font
        ws3.cell(row=row, column=4).alignment = desc_wrap
        ws3.cell(row=row, column=4).border = border

        ws3.row_dimensions[row].height = 50
        row += 1

    # Glossary at bottom
    row += 1
    ws3.merge_cells(start_row=row, start_column=1, end_row=row, end_column=4)
    ws3.cell(row=row, column=1, value="용어 설명").font = Font(name='맑은 고딕', size=12, bold=True, color='1A235B')
    row += 1

    glossary = [
        ("DDL", "Data Definition Language — 테이블 생성/변경/삭제 구문 (CREATE TABLE, ALTER TABLE 등)"),
        ("SQL 쿼리", "데이터를 조회·수정·삭제하는 명령문 (SELECT, INSERT, UPDATE, DELETE)"),
        ("저장 프로시저 (SP)", "DB 안에 저장된 프로그램. 여러 SQL을 묶어 업무 로직을 수행합니다 (예: 원가 계산, BOM 전개)"),
        ("트리거", "테이블에 데이터가 입력/수정/삭제될 때 자동으로 실행되는 프로그램 (예: 출하 시 재고 자동 차감)"),
        ("내장 SQL (임베디드 SQL)", "Java, C# 등 애플리케이션 코드 안에 직접 작성된 SQL 문장"),
        ("배치 스크립트 (셸 스크립트)", "야간·주기적으로 자동 실행되는 스크립트 (예: 매일 밤 재고 동기화)"),
        ("호스트 코드", "SQL을 호출하는 애플리케이션 코드 (Java, C#, PHP 등). DB 변경 시 함께 수정 필요"),
        ("DB 드라이버", "애플리케이션이 DB에 접속하기 위해 사용하는 소프트웨어 부품 (JDBC, ADO.NET 등)"),
        ("Mimi", "AI 기반 마이그레이션 엔진. SQL 자동 변환, 신뢰도 점수 산출, 검증 스크립트 생성을 수행"),
        ("Cucu", "AI 기반 코드 수정 플랫폼. 프로시저 업무 로직 재작성, 호스트 코드 수정을 계획→실행→검토 루프로 수행"),
        ("EPAS", "EnterpriseDB Postgres Advanced Server — MSSQL/Oracle 호환 기능을 제공하는 상용 PostgreSQL"),
        ("Gate 검토", "다음 단계로 넘어가기 전에 품질을 확인하는 관문. Gate 1(범위), Gate 2(프로시저), Gate 3(단위 검증), Gate 4(최종 승인)"),
        ("PM (Person-Month)", "1명이 1개월 전담 투입하는 공수 단위. Man-Month와 동일. 프로젝트 매니저(Project Manager)와 다릅니다."),
        ("ORM", "Object-Relational Mapping — 애플리케이션에서 SQL을 직접 쓰지 않고 객체 단위로 DB를 다루는 프레임워크 (Hibernate, Entity Framework 등). ORM 사용 시 DB 교체가 훨씬 쉬워집니다."),
        ("신뢰도 점수", "Mimi가 자동 변환 결과에 매기는 0.0~1.0 점수. 0.8 이상이면 자동 승인, 0.6 미만이면 전문가 수동 검토 필요"),
        ("롤백", "문제 발생 시 변경 전 상태로 되돌리는 절차. 모든 마이그레이션 단계에 롤백 계획이 필요합니다"),
    ]
    for term, definition in glossary:
        ws3.cell(row=row, column=1, value=term).font = Font(name='맑은 고딕', size=10, bold=True)
        ws3.cell(row=row, column=1).alignment = desc_wrap
        ws3.cell(row=row, column=1).border = border
        ws3.merge_cells(start_row=row, start_column=2, end_row=row, end_column=4)
        ws3.cell(row=row, column=2, value=definition).font = desc_font
        ws3.cell(row=row, column=2).alignment = desc_wrap
        ws3.cell(row=row, column=2).border = border
        ws3.row_dimensions[row].height = 35
        row += 1

    out_xlsx = "docs/proposals/MSSQL_MySQL_to_EDB_WBS_Gantt.xlsx"
    wb.save(out_xlsx)
    print(f"Generated: {out_xlsx}")


# ═══════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    generate_chart()
    generate_excel()
