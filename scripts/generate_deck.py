#!/usr/bin/env python3
"""Generate Korean PowerPoint deck for MSSQL+MySQL→EDB feasibility proposal."""

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.dml.color import RGBColor

# Brand colors
DARK_BLUE = RGBColor(0x1A, 0x23, 0x5B)
ACCENT_BLUE = RGBColor(0x27, 0x5D, 0xAD)
LIGHT_BLUE = RGBColor(0xE8, 0xF0, 0xFE)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
DARK_GRAY = RGBColor(0x33, 0x33, 0x33)
MED_GRAY = RGBColor(0x66, 0x66, 0x66)
LIGHT_GRAY = RGBColor(0xF5, 0xF5, 0xF5)
RED = RGBColor(0xE8, 0x3E, 0x3E)
GREEN = RGBColor(0x2E, 0x7D, 0x32)
ORANGE = RGBColor(0xEF, 0x6C, 0x00)

prs = Presentation()
prs.slide_width = Inches(13.33)
prs.slide_height = Inches(7.5)

def add_slide():
    layout = prs.slide_layouts[6]  # blank
    return prs.slides.add_slide(layout)

def add_textbox(slide, left, top, width, height):
    return slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))

def set_text(tf, text, size=18, bold=False, color=DARK_GRAY, alignment=PP_ALIGN.LEFT):
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(size)
    p.font.bold = bold
    p.font.color.rgb = color
    p.alignment = alignment
    return p

def add_para(tf, text, size=16, bold=False, color=DARK_GRAY, alignment=PP_ALIGN.LEFT, space_before=Pt(6)):
    p = tf.add_paragraph()
    p.text = text
    p.font.size = Pt(size)
    p.font.bold = bold
    p.font.color.rgb = color
    p.alignment = alignment
    p.space_before = space_before
    return p

def add_header_bar(slide, title):
    """Dark blue header bar at top."""
    shape = slide.shapes.add_shape(
        1, Inches(0), Inches(0), prs.slide_width, Inches(1.1)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = DARK_BLUE
    shape.line.fill.background()
    tf = shape.text_frame
    tf.margin_left = Inches(0.6)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    set_text(tf, title, size=28, bold=True, color=WHITE)

def add_footer(slide, page_num, total=19):
    """Footer with page number and PM footnote."""
    tb = add_textbox(slide, 0.5, 7.0, 12, 0.4)
    set_text(tb.text_frame, f"MSSQL + MySQL → PostgreSQL EDB 마이그레이션 제안서  |  {page_num}/{total}          ※ PM: Person-Month (1인이 1개월 전담 투입하는 공수 단위)", size=10, color=MED_GRAY)

def add_table(slide, rows, cols, left, top, width, height):
    return slide.shapes.add_table(rows, cols, Inches(left), Inches(top), Inches(width), Inches(height)).table

# ═══════════════════════════════════════════════════════════════════
# SLIDE 1: Title
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
shape = s.shapes.add_shape(1, Inches(0), Inches(0), prs.slide_width, prs.slide_height)
shape.fill.solid()
shape.fill.fore_color.rgb = DARK_BLUE
shape.line.fill.background()

tb = add_textbox(s, 1.5, 2.0, 10, 1.5)
set_text(tb.text_frame, "MSSQL + MySQL → PostgreSQL EDB", size=40, bold=True, color=WHITE, alignment=PP_ALIGN.CENTER)
add_para(tb.text_frame, "AI 기반 데이터베이스 마이그레이션 제안서", size=28, color=RGBColor(0xBB, 0xDE, 0xFB), alignment=PP_ALIGN.CENTER)

tb2 = add_textbox(s, 1.5, 4.2, 10, 1.0)
set_text(tb2.text_frame, "22,000+ SQL 쿼리 · 내장 SQL · 저장 프로시저 · 트리거 · 셸 스크립트", size=20, color=RGBColor(0x90, 0xCA, 0xF9), alignment=PP_ALIGN.CENTER)
add_para(tb2.text_frame, "제조업 ERP/MES/WMS 환경 대상", size=18, color=RGBColor(0x90, 0xCA, 0xF9), alignment=PP_ALIGN.CENTER, space_before=Pt(12))

tb3 = add_textbox(s, 1.5, 5.8, 10, 0.6)
set_text(tb3.text_frame, "Mimi + Cucu  |  Confidential", size=16, color=RGBColor(0x64, 0xB5, 0xF6), alignment=PP_ALIGN.CENTER)

# ═══════════════════════════════════════════════════════════════════
# SLIDE 2: Executive Summary
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
add_header_bar(s, "Executive Summary")
add_footer(s, 2)

tb = add_textbox(s, 0.6, 1.4, 12, 5.5)
set_text(tb.text_frame, "이 마이그레이션은 실현 가능합니다", size=26, bold=True, color=DARK_BLUE)
add_para(tb.text_frame, "", size=8)
add_para(tb.text_frame, "Mimi는 결정론적(Deterministic), 설정 기반(Config-driven), 검증 우선(Validation-first) 파이프라인을 제공합니다.", size=18, color=DARK_GRAY)
add_para(tb.text_frame, "22,000+개 SQL 아티팩트 전수(全數) 변환 + 신뢰도 점수 + 검증 테스트 자동 생성.", size=18, color=DARK_GRAY)
add_para(tb.text_frame, "", size=8)
add_para(tb.text_frame, "핵심 수치", size=22, bold=True, color=ACCENT_BLUE)
add_para(tb.text_frame, "• 대상 아티팩트: 22,000+ (직접 쿼리 ~11,000 / 내장 SQL ~6,600 / SP ~3,300 / 셸 ~1,100 / 트리거 ~200-500)", size=16)
add_para(tb.text_frame, "• 수동 전환 시: 78 PM* (14-18개월, 5-6명)", size=16)
add_para(tb.text_frame, "• Mimi 단독: 48 PM (-39%, 12-14개월, 4-5명)", size=16)
add_para(tb.text_frame, "• Mimi + Cucu: 42 PM (-46%, 10-12개월, 3-4명)", size=16)
add_para(tb.text_frame, "", size=8)
add_para(tb.text_frame, "※ PM: Person-Month — 1인이 1개월 전담 투입하는 공수 단위 (Man-Month와 동일)", size=13, color=MED_GRAY)

# ═══════════════════════════════════════════════════════════════════
# SLIDE 3: Why Mimi
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
add_header_bar(s, "왜 Mimi인가 — 수동 전환의 한계")
add_footer(s, 3)

tbl = add_table(s, 8, 3, 0.6, 1.5, 12, 4.5)
headers = ["구분", "규모", "수동/Ad-hoc 방식의 문제"]
data = [
    ["SQL 쿼리", "22,000+", "개별 변환은 기계적이나, 규모에서 하나의 매핑 오류가 수천 건에 전파"],
    ["내장 SQL", "~6,600", "호스트 코드(Java/.NET) 안에 매몰 — 수동 추출 시 누락·불일치"],
    ["저장 프로시저", "~3,300", "T-SQL/MySQL → PL/pgSQL 1:1 매핑 불가 — 구문 분석+비즈니스 로직 이해 필요"],
    ["트리거", "~200-500", "발화(Firing) 모델 차이: MSSQL 문장 단위 vs PG 행 단위 — 은닉된 리스크"],
    ["셸 스크립트", "~1,100", "here-doc, sqlcmd, bcp 안에 숨은 SQL — 일정 지연의 주범"],
    ["검증", "전체", "22,000+ 아티팩트의 동등성 테스트를 수작업으로 작성하는 것이 일정 폭파 원인"],
]
for j, h in enumerate(headers):
    cell = tbl.cell(0, j)
    cell.text = h
    cell.fill.solid()
    cell.fill.fore_color.rgb = DARK_BLUE
    for p in cell.text_frame.paragraphs:
        p.font.size = Pt(14)
        p.font.bold = True
        p.font.color.rgb = WHITE
for i, row in enumerate(data):
    for j, val in enumerate(row):
        cell = tbl.cell(i+1, j)
        cell.text = val
        if i % 2 == 0:
            cell.fill.solid()
            cell.fill.fore_color.rgb = LIGHT_GRAY
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(13)
# Last row
cell = tbl.cell(7, 0)
cell.text = "2개 소스 방언"
cell.fill.solid()
cell.fill.fore_color.rgb = LIGHT_GRAY
tbl.cell(7, 1).text = "MSSQL + MySQL"
tbl.cell(7, 1).fill.solid()
tbl.cell(7, 1).fill.fore_color.rgb = LIGHT_GRAY
tbl.cell(7, 2).text = "파서/테스트 표면 2배 — [bracket] vs `backtick`, GETDATE() vs NOW()"
tbl.cell(7, 2).fill.solid()
tbl.cell(7, 2).fill.fore_color.rgb = LIGHT_GRAY
for j in range(3):
    for p in tbl.cell(7, j).text_frame.paragraphs:
        p.font.size = Pt(13)

# ═══════════════════════════════════════════════════════════════════
# SLIDE 4: Mimi Platform Architecture
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
add_header_bar(s, "Mimi 플랫폼 아키텍처")
add_footer(s, 4)

tb = add_textbox(s, 0.6, 1.4, 12, 1.0)
set_text(tb.text_frame, "소스/타겟 무관 설계 — 벤더별 로직은 설정 파일과 플러그인 파서에만 존재", size=18, bold=True, color=ACCENT_BLUE)

# Pipeline flow
tb2 = add_textbox(s, 0.6, 2.5, 12, 1.0)
set_text(tb2.text_frame, "파이프라인:  Parse → Map → Generate → Score → Validate", size=22, bold=True, color=DARK_BLUE, alignment=PP_ALIGN.CENTER)

tbl = add_table(s, 7, 3, 0.6, 3.6, 12, 3.2)
headers = ["엔진 모듈", "역할", "소스/타겟 추가 시"]
rows = [
    ["DDL Parser", "테이블/컬럼/타입/PK/FK 추출 (플러그인 파서)", "설정 파일 추가"],
    ["SQL Translator", "방언 변환 규칙 (TOML 설정)", "TOML 규칙 추가"],
    ["SP/Trigger Analyzer", "SP 패턴 분류, 트리거 발화 모델 변환", "패턴 설정 추가"],
    ["Validation Generator", "행 수/체크섬/샘플/동등성 검증 SQL 생성", "변경 없음"],
    ["Migration Graph", "스키마 매핑, 영향도 분석, 계보 추적", "변경 없음"],
    ["Orchestrator", "플랫폼별 자동 디스패치, Plan 기록", "변경 없음"],
]
for j, h in enumerate(headers):
    cell = tbl.cell(0, j)
    cell.text = h
    cell.fill.solid()
    cell.fill.fore_color.rgb = DARK_BLUE
    for p in cell.text_frame.paragraphs:
        p.font.size = Pt(13)
        p.font.bold = True
        p.font.color.rgb = WHITE
for i, row in enumerate(rows):
    for j, val in enumerate(row):
        cell = tbl.cell(i+1, j)
        cell.text = val
        if i % 2 == 0:
            cell.fill.solid()
            cell.fill.fore_color.rgb = LIGHT_GRAY
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(12)

# ═══════════════════════════════════════════════════════════════════
# SLIDE 5: Artifact Breakdown
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
add_header_bar(s, "아티팩트 분류 — 제조업 프로파일")
add_footer(s, 5)

tbl = add_table(s, 6, 5, 0.6, 1.5, 12, 4.0)
headers = ["유형", "추정 수량", "비율", "자동화율", "특성"]
data = [
    ["직접 SQL 쿼리", "~11,000", "50%", "~69%", "보고서/KPI/대시보드 — Mimi 최적 영역"],
    ["내장 SQL", "~6,600", "30%", "~63%", "ERP/MES/WMS CRUD — 호스트 코드 파급 리스크"],
    ["저장 프로시저", "~3,300", "15%", "~50%", "BOM 전개, MRP, 원가 계산 — 중-고 복잡도"],
    ["셸 스크립트", "~1,100", "5%", "~50%", "야간 배치, EDI, 재고 동기화"],
    ["트리거 (추가)", "~200-500", "—", "~33%", "재고 감소, BOM 연쇄, 감사 추적"],
]
for j, h in enumerate(headers):
    cell = tbl.cell(0, j)
    cell.text = h
    cell.fill.solid()
    cell.fill.fore_color.rgb = DARK_BLUE
    for p in cell.text_frame.paragraphs:
        p.font.size = Pt(13)
        p.font.bold = True
        p.font.color.rgb = WHITE
for i, row in enumerate(data):
    for j, val in enumerate(row):
        cell = tbl.cell(i+1, j)
        cell.text = val
        if i % 2 == 0:
            cell.fill.solid()
            cell.fill.fore_color.rgb = LIGHT_GRAY
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(12)

# ═══════════════════════════════════════════════════════════════════
# SLIDE 6-7: Conversion Examples (Direct SQL, SP)
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
add_header_bar(s, "변환 예시 ① — 직접 SQL 쿼리 (MSSQL → EDB)")
add_footer(s, 6)

tb = add_textbox(s, 0.3, 1.3, 6.2, 5.5)
set_text(tb.text_frame, "Before (T-SQL)", size=16, bold=True, color=RED)
add_para(tb.text_frame, "SELECT TOP 100\n  w.warehouse_name,\n  ISNULL(i.safety_stock, 0),\n  GETDATE() AS report_date\nFROM inventory i WITH (NOLOCK)\nJOIN parts p ON ...\nORDER BY i.qty_on_hand", size=13, color=DARK_GRAY, space_before=Pt(8))

tb2 = add_textbox(s, 6.8, 1.3, 6.2, 5.5)
set_text(tb2.text_frame, "After (PostgreSQL EDB)", size=16, bold=True, color=GREEN)
add_para(tb2.text_frame, "SELECT\n  w.warehouse_name,\n  COALESCE(i.safety_stock, 0),\n  NOW() AS report_date\nFROM inventory i\nJOIN parts p ON ...\nORDER BY i.qty_on_hand\nLIMIT 100", size=13, color=DARK_GRAY, space_before=Pt(8))

tb3 = add_textbox(s, 0.3, 4.8, 12.5, 2.0)
set_text(tb3.text_frame, "자동 적용 규칙:", size=14, bold=True, color=ACCENT_BLUE)
add_para(tb3.text_frame, "TOP n → LIMIT n (1.0)  |  ISNULL → COALESCE (1.0)  |  GETDATE() → NOW() (1.0)  |  WITH (NOLOCK) 제거 (0.9 ⚠ 격리 수준 확인)", size=13, color=MED_GRAY)

s = add_slide()
add_header_bar(s, "변환 예시 ② — 저장 프로시저: BOM 전개 (MSSQL → EDB)")
add_footer(s, 7)

tb = add_textbox(s, 0.3, 1.3, 6.2, 5.5)
set_text(tb.text_frame, "Before (T-SQL)", size=16, bold=True, color=RED)
add_para(tb.text_frame, "CREATE PROCEDURE sp_explode_bom\n  @parent_part_id INT\nAS BEGIN\n  ;WITH bom_tree AS (\n    SELECT child_part_id, ...\n    UNION ALL\n    SELECT bd.child_part_id, ...\n  )\n  SELECT ... FROM bom_tree\n  OPTION (MAXRECURSION 100)\nEND", size=12, color=DARK_GRAY, space_before=Pt(8))

tb2 = add_textbox(s, 6.8, 1.3, 6.2, 5.5)
set_text(tb2.text_frame, "After (PL/pgSQL)", size=16, bold=True, color=GREEN)
add_para(tb2.text_frame, "CREATE FUNCTION sp_explode_bom(\n  p_parent_part_id INTEGER\n) RETURNS TABLE (...)\nAS $$\nBEGIN\n  RETURN QUERY\n  WITH RECURSIVE bom_tree AS (\n    SELECT child_part_id, ...\n    UNION ALL\n    SELECT bd.child_part_id, ...\n  )\n  SELECT ... FROM bom_tree;\nEND; $$ LANGUAGE plpgsql;", size=12, color=DARK_GRAY, space_before=Pt(8))

tb3 = add_textbox(s, 0.3, 5.0, 12.5, 1.8)
set_text(tb3.text_frame, "주요 변환 + 은닉 리스크:", size=14, bold=True, color=ACCENT_BLUE)
add_para(tb3.text_frame, "PROCEDURE → FUNCTION RETURNS TABLE (0.7 ⚠ EPAS는 PROCEDURE 지원)  |  ;WITH → WITH RECURSIVE (0.95)  |  MAXRECURSION 제거 (0.7 ⚠ 무한 재귀 방지 필요)", size=12, color=MED_GRAY)

# ═══════════════════════════════════════════════════════════════════
# SLIDE 8: Trigger conversion
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
add_header_bar(s, "변환 예시 ③ — 트리거: 가장 어려운 변환 클래스")
add_footer(s, 8)

tb = add_textbox(s, 0.6, 1.4, 12, 5.5)
set_text(tb.text_frame, "MSSQL 트리거 = 문장(Statement) 단위  →  PG 트리거 = 행(Row) 단위", size=20, bold=True, color=RED)
add_para(tb.text_frame, "", size=6)
add_para(tb.text_frame, "핵심 차이: MSSQL inserted 의사 테이블 (전체 행 집합) → PG NEW 레코드 (단일 행)", size=16, bold=True, color=DARK_GRAY)
add_para(tb.text_frame, "", size=6)
add_para(tb.text_frame, "은닉 리스크 (Confidence: 0.5-0.6):", size=16, bold=True, color=ORANGE)
add_para(tb.text_frame, "① 1,000행 INSERT 시: MSSQL = 1회 UPDATE (집합 기반) vs PG = 1,000회 개별 UPDATE → 성능 차이", size=14)
add_para(tb.text_frame, "② 동시 삽입 시 Race Condition — PG에서 FOR UPDATE 잠금 또는 문장 단위 트리거 필요", size=14)
add_para(tb.text_frame, "③ 중복 알림 — 행 단위 반복 실행으로 동일 부품/창고에 중복 알림 삽입 가능", size=14)
add_para(tb.text_frame, "", size=6)
add_para(tb.text_frame, "해결: PG 10+ REFERENCING NEW TABLE AS 문장 단위 트리거 + 트리거 함수 분리", size=16, bold=True, color=GREEN)
add_para(tb.text_frame, "→ 기계적 변환은 가능하나 동작 동등성은 반드시 인간 검토 필요 (§5.1)", size=14, color=MED_GRAY)

# ═══════════════════════════════════════════════════════════════════
# SLIDE 9: Embedded SQL ripple
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
add_header_bar(s, "내장 SQL — 호스트 코드 파급 효과 (§5.3)")
add_footer(s, 9)

tbl = add_table(s, 7, 4, 0.6, 1.5, 12, 4.5)
headers = ["계층", "변경 내용", "Mimi 자동화", "신뢰도"]
data = [
    ["SQL 방언", "GETDATE()→NOW(), TOP→LIMIT, ISNULL→COALESCE", "Yes", "0.85"],
    ["드라이버/접속", "jdbc:sqlserver:// → jdbc:edb://", "Yes (ConnectionConfig)", "0.95"],
    ["Import 교체", "SQLServerDriver → org.postgresql.Driver", "부분 (패턴 치환)", "0.9"],
    ["파라미터 바인딩", "@param → $N, setNString → setString", "No — 수동", "—"],
    ["결과셋 매핑", "getInt → getDouble (타입 변경)", "No — 수동", "—"],
    ["에러 처리", "SQLServerException → PSQLException, SQL 상태 코드", "No — 수동", "—"],
]
for j, h in enumerate(headers):
    cell = tbl.cell(0, j)
    cell.text = h
    cell.fill.solid()
    cell.fill.fore_color.rgb = DARK_BLUE
    for p in cell.text_frame.paragraphs:
        p.font.size = Pt(13)
        p.font.bold = True
        p.font.color.rgb = WHITE
for i, row in enumerate(data):
    for j, val in enumerate(row):
        cell = tbl.cell(i+1, j)
        cell.text = val
        if i % 2 == 0:
            cell.fill.solid()
            cell.fill.fore_color.rgb = LIGHT_GRAY
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(12)

tb = add_textbox(s, 0.6, 6.2, 12, 0.6)
set_text(tb.text_frame, "~6,600건 중 30-40% (~2,000-2,600건)가 SQL 변환 외에 호스트 코드 수정 필요  |  ORM 사용 시 50-70% 감소", size=14, bold=True, color=ACCENT_BLUE)

# ═══════════════════════════════════════════════════════════════════
# SLIDE 10: Non-standard SQL
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
add_header_bar(s, "비표준 SQL 확장 — 9대 변환 패턴 (§3a.9)")
add_footer(s, 10)

tbl = add_table(s, 10, 4, 0.6, 1.4, 12, 5.2)
headers = ["패턴", "제조업 용도", "PG 변환 대상", "신뢰도"]
data = [
    ["MERGE / UPSERT", "재고 Upsert", "INSERT ON CONFLICT", "0.7 ⚠"],
    ["다중 테이블 UPDATE+JOIN", "BOM 일괄 갱신", "UPDATE FROM / CTE", "0.75"],
    ["비표준 GROUP BY", "생산 리포트", "엄격한 PG GROUP BY", "0.6-0.85"],
    ["메타데이터/DMV 쿼리", "스키마 조회 스크립트", "pg_catalog 재매핑", "0.4-0.6 ⚠"],
    ["커서 (FAST_FORWARD/DYNAMIC)", "작업지시 순회", "FOR 루프 / 집합 변환", "0.4-0.85"],
    ["Window + STRING_AGG", "라인별 집계", "string_agg / ROWS↔RANGE", "0.85-0.95"],
    ["임시 테이블 / 테이블 변수", "ETL 스테이징", "PG TEMPORARY TABLE", "0.6-0.8"],
    ["PIVOT / UNPIVOT", "생산 매트릭스", "crosstab() / FILTER", "0.5 ⚠"],
    ["CTE + TOP/ORDER BY", "그룹별 Top-N", "CTE + LIMIT", "0.85"],
]
for j, h in enumerate(headers):
    cell = tbl.cell(0, j)
    cell.text = h
    cell.fill.solid()
    cell.fill.fore_color.rgb = DARK_BLUE
    for p in cell.text_frame.paragraphs:
        p.font.size = Pt(12)
        p.font.bold = True
        p.font.color.rgb = WHITE
for i, row in enumerate(data):
    for j, val in enumerate(row):
        cell = tbl.cell(i+1, j)
        cell.text = val
        if i % 2 == 0:
            cell.fill.solid()
            cell.fill.fore_color.rgb = LIGHT_GRAY
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(11)

# ═══════════════════════════════════════════════════════════════════
# SLIDE 11: Risk matrix
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
add_header_bar(s, "리스크 매트릭스 — 상위 5대 리스크")
add_footer(s, 11)

tbl = add_table(s, 6, 4, 0.6, 1.5, 12, 4.5)
headers = ["리스크", "가능성", "영향", "완화 방안"]
data = [
    ["트리거 발화 모델 불일치\n→ 데이터 무결성 훼손", "중", "높음", "Phase A 첫 산출물로 트리거 인벤토리\n행/문장 단위 분류 후 변환"],
    ["SP 고복잡도 (동적 SQL,\n중첩 프로시저, BOM 재귀)", "중", "높음", "Phase A에서 규모 파악\n전담 SP 서브팀 + EPAS EDB-SPL"],
    ["내장 SQL 호스트 코드 파급\n(드라이버/바인딩/결과 매핑)", "높음", "높음", "Phase A에서 ORM vs Raw 분류\nORM이면 50-70% 공수 감소"],
    ["소스 DBMS 버전 격차\n(MSSQL 2008 구형 타입)", "중", "중-높", "정확한 소스 버전 파악\n버전별 방언 규칙 적용"],
    ["비표준 SQL 확장\n(MERGE/PIVOT/DMV 등)", "중", "중", "Phase A 패턴 프로파일링\n자동/반자동/수동 3단계 분류"],
]
for j, h in enumerate(headers):
    cell = tbl.cell(0, j)
    cell.text = h
    cell.fill.solid()
    cell.fill.fore_color.rgb = DARK_BLUE
    for p in cell.text_frame.paragraphs:
        p.font.size = Pt(13)
        p.font.bold = True
        p.font.color.rgb = WHITE
for i, row in enumerate(data):
    for j, val in enumerate(row):
        cell = tbl.cell(i+1, j)
        cell.text = val
        if i % 2 == 0:
            cell.fill.solid()
            cell.fill.fore_color.rgb = LIGHT_GRAY
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(11)

# ═══════════════════════════════════════════════════════════════════
# SLIDE 12: WBS Overview
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
add_header_bar(s, "프로젝트 계획 — 6단계 WBS")
add_footer(s, 12)

tbl = add_table(s, 7, 4, 0.6, 1.5, 12, 4.5)
headers = ["단계", "주요 활동", "산출물", "게이트"]
data = [
    ["A. 분석", "소스 추출, 인벤토리,\n복잡도 프로파일링", "소스 인벤토리 리포트\n리스크 레지스터", "Scope Q1-Q5 해소"],
    ["B. 계획", "역량 구축 백로그\n이관 순서/환경 계획", "승인된 백로그\n웨이브 계획", "소스 읽기 전용 접근 확인"],
    ["C. 이관 실행", "DDL/쿼리/SP/트리거/셸\n전수 변환 + 신뢰도 점수", "변환된 전체 아티팩트\n감사 기록", "100% 변환 완료\n<0.6 항목 수동 전환"],
    ["D. 단위 테스트", "검증 SQL 자동 생성\n실행 및 분류", "단위 테스트 스위트\n불일치 분류", "아티팩트별 ≥1 검증"],
    ["E. 통합 테스트", "SP→트리거→테이블 체인\n영향도 기반 커버리지", "통합 테스트 결과\n영향도 리포트", "graph unmapped = 0"],
    ["F. UAT", "비즈니스 검증\n절체/롤백 준비", "UAT 리포트\n절체 런북", "비즈니스 사인오프 (Gate 4)"],
]
for j, h in enumerate(headers):
    cell = tbl.cell(0, j)
    cell.text = h
    cell.fill.solid()
    cell.fill.fore_color.rgb = DARK_BLUE
    for p in cell.text_frame.paragraphs:
        p.font.size = Pt(13)
        p.font.bold = True
        p.font.color.rgb = WHITE
for i, row in enumerate(data):
    for j, val in enumerate(row):
        cell = tbl.cell(i+1, j)
        cell.text = val
        if i % 2 == 0:
            cell.fill.solid()
            cell.fill.fore_color.rgb = LIGHT_GRAY
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(11)

# ═══════════════════════════════════════════════════════════════════
# SLIDE 13: Cucu introduction
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
add_header_bar(s, "Cucu — AI 기반 코드 수정 플랫폼")
add_footer(s, 13)

tb = add_textbox(s, 0.6, 1.4, 12, 5.5)
set_text(tb.text_frame, "SP와 글루 코드는 SQL 번역이 아니라 프로그램 수정 문제입니다", size=20, bold=True, color=ACCENT_BLUE)
add_para(tb.text_frame, "", size=6)
add_para(tb.text_frame, "Cucu는 거버넌스 기반 멀티 에이전트 코드 수정 플랫폼입니다:", size=16, bold=True)
add_para(tb.text_frame, "  ① Planner — SP/글루 코드 변경을 단계로 분해 (BOM 재귀, MRP 넷팅 등 비즈니스 로직 인식)", size=14)
add_para(tb.text_frame, "  ② Executor — PL/pgSQL 재작성 / 호스트 코드 드라이버·바인딩 수정 실행", size=14)
add_para(tb.text_frame, "  ③ Reviewer — 동작 동등성 검증 (독립 인스턴스, 승인 게이트)", size=14)
add_para(tb.text_frame, "", size=6)
add_para(tb.text_frame, "Mimi → Cucu 핸드오프", size=18, bold=True, color=DARK_BLUE)
add_para(tb.text_frame, "Mimi가 변환 매니페스트 생성 (원본 SQL, 변환 SQL, 신뢰도, 호스트 코드 영향 플래그)", size=14)
add_para(tb.text_frame, "→ Cucu가 매니페스트를 입력으로 받아 계획→실행→검토 루프 수행", size=14)
add_para(tb.text_frame, "→ 신뢰도 낮은 항목은 자동 승인 대신 인간 SME로 라우팅", size=14)
add_para(tb.text_frame, "", size=6)
add_para(tb.text_frame, "에어갭 환경 지원 — 온프레미스 LLM (Ollama/vLLM)으로 3개 페르소나 모두 동작", size=14, bold=True, color=GREEN)

# ═══════════════════════════════════════════════════════════════════
# SLIDE 14: Mimi vs Cucu scope
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
add_header_bar(s, "Mimi + Cucu 역할 분담")
add_footer(s, 14)

tbl = add_table(s, 8, 3, 0.6, 1.5, 12, 4.8)
headers = ["관심사", "Mimi", "Cucu"]
data = [
    ["SQL 방언 변환", "✅ 규칙 기반 자동", "—"],
    ["비즈니스 로직 이해", "—", "✅ Planner가 SP 분석"],
    ["호스트 코드 드라이버/바인딩", "—", "✅ Executor가 수정"],
    ["에러 처리 적응", "—", "✅ Executor가 수정"],
    ["트랜잭션 시맨틱 변경", "부분", "✅ + SME 검토"],
    ["신뢰도 점수", "✅ 산출", "입력으로 활용"],
    ["동작 동등성 검증", "신뢰도 점수", "✅ Reviewer 거버넌스"],
]
for j, h in enumerate(headers):
    cell = tbl.cell(0, j)
    cell.text = h
    cell.fill.solid()
    cell.fill.fore_color.rgb = DARK_BLUE
    for p in cell.text_frame.paragraphs:
        p.font.size = Pt(14)
        p.font.bold = True
        p.font.color.rgb = WHITE
for i, row in enumerate(data):
    for j, val in enumerate(row):
        cell = tbl.cell(i+1, j)
        cell.text = val
        if i % 2 == 0:
            cell.fill.solid()
            cell.fill.fore_color.rgb = LIGHT_GRAY
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(13)

# ═══════════════════════════════════════════════════════════════════
# SLIDE 15: Budget (4 scenarios) + scenario selection guide (merged)
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
add_header_bar(s, "예산 모델 — 4개 시나리오 + 선택 가이드")
add_footer(s, 15)

tbl = add_table(s, 9, 5, 0.5, 1.25, 7.2, 3.6)
headers = ["항목", "(A) 수동", "(B) Mimi", "(C) +Cucu", "(D) 압축"]
data = [
    ["Mimi 역량 구축 (§4)", "—", "7", "7", "사전구축"],
    ["Cucu 통합", "—", "—", "2", "사전구축"],
    ["A. 분석", "5", "3", "3", "2"],
    ["B. 계획", "3", "2", "2", "1"],
    ["C. 이관 실행", "46", "21.5", "16", "11"],
    ["D/E. 테스트", "20", "11", "9", "7"],
    ["F. UAT", "4", "3", "3", "3"],
    ["합계 (PM)", "78", "47.5", "42", "24"],
]
for j, h in enumerate(headers):
    cell = tbl.cell(0, j)
    cell.text = h
    cell.fill.solid()
    cell.fill.fore_color.rgb = DARK_BLUE
    for p in cell.text_frame.paragraphs:
        p.font.size = Pt(12)
        p.font.bold = True
        p.font.color.rgb = WHITE
for i, row in enumerate(data):
    for j, val in enumerate(row):
        cell = tbl.cell(i+1, j)
        cell.text = val
        if i == len(data)-1:  # total row
            cell.fill.solid()
            cell.fill.fore_color.rgb = ACCENT_BLUE
            for p in cell.text_frame.paragraphs:
                p.font.size = Pt(12)
                p.font.bold = True
                p.font.color.rgb = WHITE
        else:
            if i % 2 == 0:
                cell.fill.solid()
                cell.fill.fore_color.rgb = LIGHT_GRAY
            for p in cell.text_frame.paragraphs:
                p.font.size = Pt(11)

# Savings + timeline summary (right of table)
tb = add_textbox(s, 8.0, 1.25, 5.0, 3.6)
set_text(tb.text_frame, "절감 효과", size=15, bold=True, color=ACCENT_BLUE)
add_para(tb.text_frame, "(B) vs 수동: -39% (30.5 PM)", size=13)
add_para(tb.text_frame, "(C) vs 수동: -46% (36 PM)", size=13)
add_para(tb.text_frame, "(D) vs 수동: -69% (54 PM)", size=13, bold=True, color=GREEN)
add_para(tb.text_frame, "", size=6)
add_para(tb.text_frame, "일정 / 팀 규모", size=15, bold=True, color=ACCENT_BLUE)
add_para(tb.text_frame, "(A) 14-18개월 · 5-6명", size=13)
add_para(tb.text_frame, "(B) 12-14개월 · 4-5명", size=13)
add_para(tb.text_frame, "(C) 10-12개월 · 3-4명", size=13)
add_para(tb.text_frame, "(D) 6개월 · 3-5명 (압축)", size=13, bold=True, color=GREEN)
add_para(tb.text_frame, "", size=4)
add_para(tb.text_frame, "※ (D)의 24 PM은 순수 이관 공수 — 역량구축/Cucu통합은 사전 구축 전제", size=10, color=MED_GRAY)

# Scenario selection guide (compact block, bottom)
tb2 = add_textbox(s, 0.5, 5.05, 12.5, 2.0)
set_text(tb2.text_frame, "시나리오 선택 가이드", size=15, bold=True, color=DARK_BLUE)
add_para(tb2.text_frame, "• 예산 제약 / 팀 확보 가능 → (B) Mimi 단독 (48 PM, 검증된 파이프라인)", size=12)
add_para(tb2.text_frame, "• 일정 제약 (12개월 내) / SP 복잡도 높음 → (C) Mimi + Cucu (42 PM, SP·글루코드 가속)", size=12)
add_para(tb2.text_frame, "• 일정이 강한 제약 (≤6개월) AND §10.4.1 전제 충족 → (D) 압축 (24 PM, 배치 AI 실행)", size=12, bold=True, color=GREEN)
add_para(tb2.text_frame, "• 에어갭 소형 LLM(7B-14B) / SP 대부분 CRUD → (B) Mimi 단독 (Cucu 오버헤드 불필요)", size=12)

# ═══════════════════════════════════════════════════════════════════
# SLIDE 16: Scenario D — compressed 6-month timeline
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
add_header_bar(s, "시나리오 D — 압축 일정 (6개월)")
add_footer(s, 16)

tb = add_textbox(s, 0.6, 1.3, 12, 0.9)
set_text(tb.text_frame, "배치 AI 실행 — 직렬 인간 검토가 아닌 일괄 변환으로 6개월 압축  |  ~24 PM · 3-5명", size=17, bold=True, color=ACCENT_BLUE)

tbl = add_table(s, 7, 3, 0.6, 2.3, 12, 2.9)
headers = ["기간", "단계 / 활동", "게이팅 제약"]
data = [
    ["M1 (1개월)", "분석 + 계획 — Mimi가 며칠 만에 전수 스캔, 복잡도 분류", "Scope Q1-Q5 해소 (고객 응답 속도)"],
    ["M2", "변환: DDL + 직접 쿼리 ~11,000건 배치 실행", "배치 수시간 완료, 고신뢰 항목 자동 수용"],
    ["M3", "변환: SP + 트리거 — Cucu 병렬 거버넌스 변경", "SP 복잡도 中이하, <0.6 항목 SME 라우팅"],
    ["M4", "변환: 내장 SQL + 셸 + 호스트 코드 터치포인트", "ORM vs Raw (Scope Q2)가 공수 결정"],
    ["M5", "테스트: 검증 SQL 자동 생성 + 단위·통합 실행/분류", "검증 처리량(인간 페이스)이 하한"],
    ["M6", "테스트: UAT, 의미 동등성 사인오프, 절체/롤백 런북", "비즈니스 사인오프 (Gate 4)"],
]
for j, h in enumerate(headers):
    cell = tbl.cell(0, j)
    cell.text = h
    cell.fill.solid()
    cell.fill.fore_color.rgb = DARK_BLUE
    for p in cell.text_frame.paragraphs:
        p.font.size = Pt(12)
        p.font.bold = True
        p.font.color.rgb = WHITE
for i, row in enumerate(data):
    for j, val in enumerate(row):
        cell = tbl.cell(i+1, j)
        cell.text = val
        if i % 2 == 0:
            cell.fill.solid()
            cell.fill.fore_color.rgb = LIGHT_GRAY
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(11)

tb2 = add_textbox(s, 0.6, 5.4, 12, 1.5)
set_text(tb2.text_frame, "전제 조건 (모두 충족해야 적용 — 하나라도 불충족 시 10-12개월 시나리오 C):", size=13, bold=True, color=ORANGE)
add_para(tb2.text_frame, "① Mimi 역량(파서/설정/모듈/EDB 프리셋) 사전 구축 또는 진행 중   ② EDB 환경 M1까지 프로비저닝", size=12)
add_para(tb2.text_frame, "③ 고객의 신속한 Scope Q 해소 약속   ④ SP 복잡도 中이하 (고복잡 SP는 압축 불가)", size=12)

# ═══════════════════════════════════════════════════════════════════
# SLIDE 17: Confidence distribution
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
add_header_bar(s, "신뢰도 분포 — 낙관 / 기본 / 비관")
add_footer(s, 17)

tb = add_textbox(s, 0.6, 1.3, 12, 0.7)
set_text(tb.text_frame, "기본(Base) 추정치는 약 60백분위 — 비관 측으로 가중된 보수적 값", size=17, bold=True, color=ACCENT_BLUE)

tbl = add_table(s, 5, 4, 1.2, 2.3, 10, 2.9)
headers = ["시나리오", "낙관 (Optimistic)", "기본 (Base)", "비관 (Pessimistic)"]
data = [
    ["(A) 수동", "60 PM", "78 PM", "95 PM"],
    ["(B) Mimi 단독", "38 PM", "48 PM", "60 PM"],
    ["(C) Mimi + Cucu", "33 PM", "42 PM", "54 PM"],
    ["(D) Mimi + Cucu 압축", "20 PM", "24 PM", "30 PM"],
]
for j, h in enumerate(headers):
    cell = tbl.cell(0, j)
    cell.text = h
    cell.fill.solid()
    cell.fill.fore_color.rgb = DARK_BLUE
    for p in cell.text_frame.paragraphs:
        p.font.size = Pt(13)
        p.font.bold = True
        p.font.color.rgb = WHITE
for i, row in enumerate(data):
    for j, val in enumerate(row):
        cell = tbl.cell(i+1, j)
        cell.text = val
        if j == 2:  # base column highlight
            cell.fill.solid()
            cell.fill.fore_color.rgb = LIGHT_BLUE
            for p in cell.text_frame.paragraphs:
                p.font.size = Pt(13)
                p.font.bold = True
                p.font.color.rgb = DARK_BLUE
        else:
            if i % 2 == 0:
                cell.fill.solid()
                cell.fill.fore_color.rgb = LIGHT_GRAY
            for p in cell.text_frame.paragraphs:
                p.font.size = Pt(13)

tb2 = add_textbox(s, 0.6, 5.5, 12, 1.3)
set_text(tb2.text_frame, "유료 파일럿 이후 밴드는 ±5-10%로 수렴 (B·C·D 모두)", size=15, bold=True, color=GREEN)
add_para(tb2.text_frame, "※ (B) 기본 48 PM은 반올림값 — §10.4 라인 합계는 47.5 PM. 파일럿이 실측 클래스별 자동화율로 기본값을 재교정.", size=12, color=MED_GRAY)

# ═══════════════════════════════════════════════════════════════════
# SLIDE 18: Team & logistics
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
add_header_bar(s, "팀 구성 및 환경")
add_footer(s, 18)

tbl = add_table(s, 7, 3, 0.6, 1.4, 6, 3.5)
headers = ["역할", "인원", "담당"]
data = [
    ["마이그레이션 엔지니어 (Rust)", "1-2", "Mimi 파서/설정 구축, 파이프라인 운영"],
    ["T-SQL + MySQL SME", "1", "SP/트리거 변환 비즈니스 검증 (Gate 2)"],
    ["EDB/PG DBA", "1", "EPAS 환경, DDL 검토, 성능 튜닝"],
    ["QA 엔지니어", "1", "검증 실행, 불일치 분류, UAT 조율"],
    ["PM", "1", "게이트 관리, 웨이브 조율, 리스크 리뷰"],
    ["호스트 언어 개발자", "0-1", "내장 SQL 호스트 코드 수정 (ORM이면 불필요)"],
]
for j, h in enumerate(headers):
    cell = tbl.cell(0, j)
    cell.text = h
    cell.fill.solid()
    cell.fill.fore_color.rgb = DARK_BLUE
    for p in cell.text_frame.paragraphs:
        p.font.size = Pt(12)
        p.font.bold = True
        p.font.color.rgb = WHITE
for i, row in enumerate(data):
    for j, val in enumerate(row):
        cell = tbl.cell(i+1, j)
        cell.text = val
        if i % 2 == 0:
            cell.fill.solid()
            cell.fill.fore_color.rgb = LIGHT_GRAY
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(11)

tbl2 = add_table(s, 5, 3, 6.8, 1.4, 5.8, 3.5)
headers = ["환경", "용도", "접근"]
data = [
    ["Dev", "역량 구축 + 1차 변환", "소스 읽기 전용; EDB 쓰기"],
    ["Test", "통합 테스트", "소스 읽기 전용; EDB 시드"],
    ["UAT", "비즈니스 검증", "소스 읽기 전용; 운영 형상"],
    ["소스 (읽기 전용)", "추출 + 검증 쿼리만", "DDL/DML 절대 불가"],
]
for j, h in enumerate(headers):
    cell = tbl2.cell(0, j)
    cell.text = h
    cell.fill.solid()
    cell.fill.fore_color.rgb = DARK_BLUE
    for p in cell.text_frame.paragraphs:
        p.font.size = Pt(12)
        p.font.bold = True
        p.font.color.rgb = WHITE
for i, row in enumerate(data):
    for j, val in enumerate(row):
        cell = tbl2.cell(i+1, j)
        cell.text = val
        if i % 2 == 0:
            cell.fill.solid()
            cell.fill.fore_color.rgb = LIGHT_GRAY
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(11)

# ═══════════════════════════════════════════════════════════════════
# SLIDE 19: Next steps + closing
# ═══════════════════════════════════════════════════════════════════
s = add_slide()
add_header_bar(s, "권장 후속 조치")
add_footer(s, 19)

tb = add_textbox(s, 0.6, 1.5, 12, 5.0)
set_text(tb.text_frame, "① 범위 질문 해소 (Scope Q1-Q5)", size=22, bold=True, color=DARK_BLUE)
add_para(tb.text_frame, "   특히 EDB 버전 (EPAS vs 커뮤니티 PG) — SP/트리거 전략이 갈림", size=16)
add_para(tb.text_frame, "", size=8)
add_para(tb.text_frame, "② 온프레미스 LLM 역량 평가", size=22, bold=True, color=DARK_BLUE)
add_para(tb.text_frame, "   에어갭 환경일 경우 모델 크기(7B/14B/34B/70B+) → 시나리오 C 가용 여부 결정", size=16)
add_para(tb.text_frame, "", size=8)
add_para(tb.text_frame, "③ 유료 파일럿 실행", size=22, bold=True, color=DARK_BLUE)
add_para(tb.text_frame, "   샘플 코퍼스 (테이블, 쿼리, SP 1+, 트리거 1+, 셸 1+) 대상", size=16)
add_para(tb.text_frame, "   실제 클래스별 자동화율 측정 → 추정 밴드 ±25% → ±5-10%로 축소", size=16)
add_para(tb.text_frame, "   시나리오 C 시 SP 5-10건 Cucu 거버넌스 재작성 시범 포함", size=16)
add_para(tb.text_frame, "", size=8)
add_para(tb.text_frame, "④ 역량 구축 백로그 승인", size=22, bold=True, color=DARK_BLUE)
add_para(tb.text_frame, "   Phase A 디스커버리와 병행하여 파서/설정 개발 착수", size=16)

# ═══════════════════════════════════════════════════════════════════
# Save
# ═══════════════════════════════════════════════════════════════════
output_path = "docs/proposals/MSSQL_MySQL_to_EDB_제안서.pptx"
prs.save(output_path)
print(f"Generated: {output_path} ({len(prs.slides)} slides)")
