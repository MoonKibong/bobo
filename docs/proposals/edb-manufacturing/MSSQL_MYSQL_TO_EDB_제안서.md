# MSSQL + MySQL → PostgreSQL EDB 마이그레이션 — 타당성 분석 및 프로젝트 계획

> **상태**: 초안 v1.0 | **일자**: 2026-06-24 | **분류**: 상업 제안서

---

**이 마이그레이션은 명시된 규모에서 충분히 실현 가능합니다. Mimi는 이미 해당 작업에 필요한 결정론적·구성 기반·검증 우선 파이프라인을 제공하고 있으며, 남은 격차는 범위가 명확한 일회성 기능 구축(소스 파서 2개, 트리거 지원, 셸 스크립트 SQL 스캐너, EDB 타깃 프리셋)에 한정됩니다. 엔진 아키텍처를 새로 설계할 필요가 없습니다.**

전환 대상 코퍼스는 규모가 크지만 *형태*는 동일합니다: SQL 쿼리 22,000건 이상, 임베디드 SQL, 저장 프로시저, 트리거, 그리고 SQL을 감싸는 셸 스크립트. 이 형태는 Mimi의 파싱 → 매핑 → 생성 → 점수 산정 → 검증 파이프라인에 깔끔하게 들어맞습니다([`../architecture/MIGRATION_ARCHITECTURE.md`](../architecture/MIGRATION_ARCHITECTURE.md) §5 참조). MSSQL·MySQL 소스 지원 및 EDB/EPAS 타깃 프리셋은 구성 파일과 플러그형 파서 모듈로 제공되며 — 엔진 코어는 변경되지 않습니다.

이 프로젝트의 가치는 모든 Mimi 도입 사례와 동일합니다: **커버리지를 통한 리스크 제거**. 22,000건 이상의 쿼리 전체에 결정론적 변환과 신뢰도 점수가 부여되고, 변환된 모든 프로시저와 트리거에는 검증 테스트가 생성됩니다. "믿고 넘어가는" 방식으로 타깃에 도달하는 산출물은 단 하나도 없습니다.

---

## 범위 모호성 — 착수 전 확인 필요 사항

네 가지 사항이 공수에 실질적인 영향을 미치므로, 제안서를 확정하기 전에 반드시 답변을 받아야 합니다. 본 보고서는 문서화된 가정(본문에 명시)을 전제로 진행하며, 각 미확인 사항을 명시적 리스크 항목으로 처리합니다.

1. **EDB 버전 확인.** 타깃이 **EnterpriseDB Postgres Advanced Server (EPAS)** — Oracle/`EDB-SPL` 호환 레이어와 `edb_redwood_*` 동작이 포함된 버전 — 인지, 아니면 EnterpriseDB가 패키징·지원하는 **커뮤니티 PostgreSQL**인지 확인이 필요합니다. EPAS 여부에 따라 SP 및 트리거 전략이 크게 달라집니다(EPAS는 풍부한 절차형 호환성을 지원하는 반면, 커뮤니티 PG는 PL/pgSQL 재작성을 강제합니다). *가정: EPAS. 확인 요망.*
2. **쿼리 분포, 호스트 언어, 접근 패턴.** 22,000건 이상의 SQL 쿼리가 MSSQL과 MySQL 간에 어떻게 나뉘는지 확인이 필요합니다. **임베디드 SQL**이 사용되는 호스트 언어는 무엇인지(Java/JDBC, C#/.NET, PHP, Python), 특히 다음 두 가지가 중요합니다: (a) **ORM 사용 여부 또는 로우 드라이버 사용 여부** — ORM(Hibernate/EF/MyBatis)은 호스트 코드 수정 작업을 50~70% 줄여 주는 반면, 로우 JDBC/ADO.NET은 전면 수동 수정이 필요합니다. (b) **소스 DBMS 버전** — MSSQL 2008/2012는 더 이상 사용되지 않는 타입을 사용하여 격차를 넓힐 수 있습니다(§5.3.2). 이는 임베디드 SQL 스캐너의 범위, 호스트 코드 공수, 호스트 언어 어댑터 수량에 영향을 미칩니다.
3. **셸 스크립트 프로파일.** 셸 스크립트의 수, 사용 쉘 종류(bash/ksh/sh), SQL 실행 방식 — `sqlcmd`/`osql`(MSSQL), `mysql` 클라이언트, `isql`, `bcp`, 또는 클라이언트로 파이핑되는 히어닥(here-document) — 을 확인해야 합니다. 이는 셸 스캐너의 추출 규칙 범위를 결정합니다.
4. **트리거 현황.** 소스별 트리거 수와 절차형 복잡도가 현재 파악되지 않았습니다. 트리거는 1급 리스크 항목으로 처리됩니다(§5 참조).

---

## 1. 이 마이그레이션이 Mimi에 적합한 이유

"AI가 도움이 될 수 있다"는 수준의 이야기가 아닙니다. 코퍼스의 특성 — 대용량, 두 개의 이기종 소스 방언, 절차형 코드와 셸 접착 코드 속에 묻혀 있는 비즈니스 로직, 모든 산출물에 비례하여 증가하는 검증 부담 — 이야말로 결정론적 마이그레이션 파이프라인이 수동 변환과 프롬프트 기반 채팅 모두를 압도하는 조건입니다.

| 요소 | 규모 | 수동/임기응변 방식의 한계 |
|------|------|---------------------------|
| SQL 쿼리 | **22,000건 이상** | 기계적이나 규모에서 치명적 — 매핑 오류 1건이 수천 건 결과를 오염 |
| 임베디드 SQL | 수량 미파악 | 호스트 코드에 매립됨; 수동 추출은 누락이 발생하고 파일 간 일관성이 없음 |
| 저장 프로시저 | 수량 미파악 | T-SQL/MySQL 절차형 로직은 PG와 1:1 매핑 불가 — 파싱·이해 필요 |
| **트리거** | **수량 미파악** | 부작용에 인코딩된 비즈니스 로직; 발화 의미론 상이 — §5 참조 |
| SQL 포함 셸 스크립트 | 수량 미파악 | 히어닥과 CLI 호출에 숨겨진 SQL; 일정을 무너뜨리는 조용한 작업 흐름 |
| 소스 방언 2종 | MSSQL + MySQL | 소스 방언 2종; 브래킷/백틱 인용, `GETDATE()`/`TOP` vs `NOW()`/`LIMIT` |
| 검증 | 전 항목 해당 | 22,000건 이상의 산출물에 대해 수작업으로 동등성 테스트를 작성하는 것이 일정을 망가뜨리는 병목 |

**Mimi는 이 마이그레이션을 커버 가능하게 만듭니다.** 모든 산출물이 변환되고 *동시에* 검증됩니다 — 샘플링 없음, 피로 없음, 금요일 오후의 지름길 없음. 결정론적 파이프라인은 동일한 입력이 항상 동일한 출력을 낸다는 것을 보장하며, 이것이 감사 추적과 신뢰도 점수를 의미 있게 만드는 기반입니다.

---

## 2. 범위 요약

이중 소스 → 단일 타깃: **Microsoft SQL Server + MySQL → PostgreSQL EDB (EPAS 가정)**.

### 2.1 산출물 분류 — 예상 분포

제조업 도메인 패턴(중견·대형 제조사에서 흔히 볼 수 있는 ERP/MES/WMS/SCM 시스템)을 기반으로 추정:

| # | 산출물 분류 | 예상 건수 | 비율 | 소스 | 특성 |
|---|------------|-----------|------|------|------|
| 1 | 직접 SQL 쿼리 | **~11,000건** | 50% | MSSQL + MySQL | 보고서·대시보드·분석; `GROUP BY`/윈도 함수 중심. **난이도 최하.** |
| 2 | 임베디드 SQL | **~6,600건** | 30% | MSSQL + MySQL | Java/.NET CRUD; 쿼리 변경이 호스트 코드 파급. **리스크** (§5.3) |
| 3 | 저장 프로시저 | **~3,300건** | 15% | MSSQL + MySQL | BOM 전개·MRP·원가 롤업; **리스크** — 중~고 절차형 복잡도 (§5.2) |
| 4 | SQL 포함 셸 스크립트 | **~1,100건** | 5% | 해당 없음(양쪽 감쌈) | 야간 배치(ETL·EDI·재고 동기화); 건수 적으나 장애 파급 넓음 |
| 5 | 트리거 | **~200~500건** (별도 추가) | — | MSSQL + MySQL | 감사·재고 차감·BOM 연쇄·로트 추적. **리스크** (§5.1) |

**이 분포의 근거**: 제조업 보고 비중(50% 직접 쿼리)은 Mimi의 강점 영역 — 기계적·패턴 기반·자동화 비율 높음. SP 15%와 임베디드 SQL 30%가 리스크 동인입니다.

**추가 스키마 오브젝트** (별도 행 아님 — 아무것도 조용히 가정되지 않도록 명시적 처리 방침 기재):

| 오브젝트 | 처리 방침 | 근거 |
|----------|-----------|------|
| **뷰** | **범위 내** | 뷰 본문 = 쿼리 → §3a 방언 변환 적용. 구체화 뷰 갱신 전략 플래그. |
| **시퀀스 / identity** | **범위 내** | §4 프리셋: `IDENTITY`/`AUTO_INCREMENT` → `SERIAL`. 기계적. |
| **스칼라 및 테이블 반환 함수** | **부분** | §5.2 복잡도 적용. 인라인 TVF → PG SQL 함수. 다중 구문/UDF → SP 재작성. |
| **사용자 정의 타입 (UDT)** | **사례별 처리 (Phase A)** | `ENUM`/`SET` → PG `enum`/`CHECK`; CLR 범위 외. Phase A 평가. |

Phase A 평가 중 범위 외로 결정된 오브젝트는 §2.4에 기록됩니다.

### 2.2 타깃

| 항목 | 내용 |
|------|------|
| 타깃 플랫폼 | **EDB EPAS** (EnterpriseDB Postgres Advanced Server) — Q1 |
| 호환성 모드 | EPAS Oracle 호환 레이어 사용 가능 — 실제 활성화 여부 확인 필요 |
| 배포 환경 | 온프레미스/고객 격리 환경; 에어갭 LLM(Ollama/vLLM) 사용 |

### 2.3 확인이 필요한 범위 질문

위의 모호성 항목을 이어받아 착수 당일 체크리스트로 재정리:

1. EDB 버전 — EPAS vs 커뮤니티 PostgreSQL (범위 Q1).
2. MSSQL/MySQL 쿼리 분포 + 임베디드 SQL 호스트 언어 (범위 Q2).
3. 셸 스크립트 수, 쉘 종류, SQL 실행 방식 (범위 Q3).
4. 소스별 트리거 수 및 복잡도 (범위 Q4).
5. MSSQL과 MySQL이 EDB 단일 인스턴스로 **통합**되는지, 아니면 별도 EDB 데이터베이스로 각각 마이그레이션되는지? (크로스 데이터베이스 참조 처리 및 스키마 충돌 리스크에 영향.)

### 2.4 범위 외 — 데이터 이동

이 프로젝트는 **스키마 + 코드 변환**이며 데이터 전송이 아닙니다. 다음 항목은 명시적으로 제외되며 EDB 기본 도구가 처리한다고 가정합니다:

| 제외 항목 | 이유 / 담당 |
|----------|------------|
| **대용량 데이터 로드 / 실제 행 데이터 ETL** | EDB Toolkit/`pg_dump`/`COPY` 담당. Mimi = DDL·코드 변환, 데이터 미이동. |
| **이동된 행 데이터의 데이터 검증/정합성 확인** | 이동 도구 검증 단계 담당. Mimi `validate` = **변환 정확성**; 행 복사 여부 아님. |
| **임베디드 SQL 접점 이상의 애플리케이션 리팩터링** | 임베디드 SQL 접점(§5.3)만 범위 내. 앱 재설계·UI·프레임워크는 제외. |
| **CLR / 독점 런타임 오브젝트** | CLR 어셈블리/UDT/UDF(§2.1) — 동일 언어 대체 없으면 범위 외 플래그. |

**Mimi의 하드 룰이 이 경계를 강제합니다**: 소스 접근은 **읽기 전용** — 추출 및 검증 쿼리만 허용, **소스에 대한 DDL/DML 실행 절대 금지** (CLAUDE.md 우선 규칙 #2). Mimi는 데이터를 이동하지 않으며, 데이터를 둘러싼 스키마와 코드를 변환합니다.

---

## 3. Mimi 플랫폼 기능

Mimi 엔진은 **설계상 소스/타깃 불가지론적** — 벤더 특화 로직은 구성 파일(타입 맵, 방언 규칙)과 플러그형 파서 모듈에 존재하며 엔진 코어에는 없습니다. 엔진은 실프로덕션 규모 마이그레이션에서 검증되었으며, 신규 소스/타깃 조합은 구성 + 어댑터 추가만 필요하고 엔진 변경이 불필요합니다.

| 기능 | 엔진 모듈 | MSSQL+MySQL→EDB 커버리지 |
|------|-----------|--------------------------|
| DDL 파싱 | `parse` 모듈 — 소스별 플러그형 파서; 테이블/컬럼/타입/PK/제약 추출 | MSSQL(`[bracket]`/`GO`) + MySQL(백틱/`AUTO_INCREMENT`) |
| 타입 매핑 | 구성 기반(`config/type_maps/*.toml`); 소스→타깃 쌍별 확장 가능 | MSSQL→EDB + MySQL→EDB 구성 |
| SQL 방언 규칙 | 구성 기반(`config/dialect_rules/*.toml`); 소스→타깃 쌍별 확장 가능 | MSSQL→EDB + MySQL→EDB 구성 |
| SP 분석 | `sp` 모듈 + `SpPatternConfig` — 플랫폼별 패턴 집합 확장 가능 | MSSQL + MySQL 패턴 집합 |
| 트리거 | `trigger` 모듈 — 파싱, 발화 모델 분류, 타깃 트리거+함수 쌍 생성 | MSSQL + MySQL 트리거 구성 |
| ETL / 셸 스캔 | `etl` 모듈 — 셸 스크립트 SQL 추출, 연결 감지, CLI 인식 | MSSQL + MySQL 연결 프리셋 |
| 타깃 DDL 옵션 | `convert.rs` — 플랫폼 프리셋(PG/Snowflake/MySQL/EDB) | EDB/EPAS 프리셋 |
| 검증 생성기 | `validate` 모듈 — 파라미터화된 방언 (구성 기반) | **변경 없음** (구성 기반) |
| 마이그레이션 그래프 | `graph.rs` — 벤더 중립 노드(Table/View/SP/Trigger/Etl) | **변경 없음** (벤더 중립) |
| 오케스트레이션 | `orchestrate` 모듈 — 플랫폼 디스패치, `plan.json` 저장 | **변경 없음** |
| 임베디드 SQL | `embedded` 모듈 — Java/C#/PHP SQL 추출·변환·재삽입 | MSSQL + MySQL 호스트 언어 추출기 |

모든 엔진 모듈(graph, validate, orchestrate)은 플랫폼 불가지론적입니다. 소스/타깃 추가는 구성 파일 + 플러그형 파서로 이루어지며 엔진 재작성이 불필요합니다.

---

## 3a. 산출물 분류별 변환 예시

청중이 난이도를 가늠하고 숨겨진 리스크를 이해할 수 있도록 구체적인 변환 전/후 예시를 제공합니다. 각 예시는 제조 도메인(재고, BOM, 생산, 품질)을 대표합니다. 예시는 가장 기계적인 것부터 가장 리스크가 높은 것 순으로 나열됩니다: 직접 쿼리(§3a.1~§3a.2), 저장 프로시저(§3a.3), 트리거(§3a.4), 임베디드 SQL(§3a.5), 셸 스크립트(§3a.6), **커서/동적 커서(§3a.7)** — 저장 프로시저를 중간/고위 복잡도로 밀어 올리는 구문(§5.2, §5.4) — 그리고 마지막으로 **비표준 SQL 확장(§3a.9)**, 즉 `MERGE`, 다중 테이블 `UPDATE`, `PIVOT`, 시스템 카탈로그(`sys.*`) 쿼리처럼 PostgreSQL 동등 구문이 없거나 결과 의미론이 조용히 달라지는 가장 이질적인 분류(§5.5 리스크 매트릭스, §7 R11로 추적).

### 3a.1 직접 SQL 쿼리 — 재고 보고서 (MSSQL → EDB)

**소스 (MSSQL T-SQL):**
```sql
SELECT TOP 100
    w.warehouse_name,
    p.part_number,
    i.qty_on_hand,
    i.last_receipt_date,
    ISNULL(i.safety_stock, 0) AS safety_stock,
    CASE WHEN i.qty_on_hand < ISNULL(i.safety_stock, 0)
         THEN 'REORDER' ELSE 'OK' END AS stock_status,
    GETDATE() AS report_date
FROM inventory i WITH (NOLOCK)
JOIN parts p ON p.part_id = i.part_id
JOIN warehouses w ON w.warehouse_id = i.warehouse_id
WHERE i.qty_on_hand > 0
ORDER BY i.qty_on_hand ASC
```

**타깃 (EDB PostgreSQL):**
```sql
SELECT
    w.warehouse_name,
    p.part_number,
    i.qty_on_hand,
    i.last_receipt_date,
    COALESCE(i.safety_stock, 0) AS safety_stock,
    CASE WHEN i.qty_on_hand < COALESCE(i.safety_stock, 0)
         THEN 'REORDER' ELSE 'OK' END AS stock_status,
    NOW() AS report_date
FROM inventory i
JOIN parts p ON p.part_id = i.part_id
JOIN warehouses w ON w.warehouse_id = i.warehouse_id
WHERE i.qty_on_hand > 0
ORDER BY i.qty_on_hand ASC
LIMIT 100
```

**적용된 변환** (모두 Mimi가 자동화 가능):
| 변경 사항 | 규칙 | 신뢰도 |
|----------|------|--------|
| `TOP 100` → `LIMIT 100` (끝으로 이동) | 방언 규칙 | 1.0 |
| `ISNULL(a,b)` → `COALESCE(a,b)` | 방언 규칙 | 1.0 |
| `GETDATE()` → `NOW()` | 방언 규칙 | 1.0 |
| `WITH (NOLOCK)` → 제거 | 절 제거 (PG는 테이블 힌트 없음) | 0.9 — 플래그: 격리 수준 확인 필요 |

**숨겨진 리스크**: `WITH (NOLOCK)` 제거는 읽기 일관성을 변경합니다. MSSQL `NOLOCK`은 성능을 위해 더티 읽기를 허용하는 반면, PG 동등 구문은 `SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED`(거의 사용되지 않음)입니다. 해당 쿼리는 이제 동시 쓰기에서 블로킹이 발생합니다. **허용 가능한 동작 변화인지 확인을 위해 인간 검토가 필요합니다.**

---

### 3a.2 직접 SQL 쿼리 — 생산 수율 (MySQL → EDB)

**소스 (MySQL):**
```sql
SELECT
    `production_line`,
    DATE_FORMAT(`shift_date`, '%Y-%m-%d') AS shift_day,
    COUNT(*) AS total_units,
    SUM(IF(`quality_status` = 'PASS', 1, 0)) AS passed,
    ROUND(SUM(IF(`quality_status` = 'PASS', 1, 0)) / COUNT(*) * 100, 2) AS yield_pct
FROM `production_output`
WHERE `shift_date` BETWEEN '2026-01-01' AND '2026-06-30'
GROUP BY `production_line`, DATE_FORMAT(`shift_date`, '%Y-%m-%d')
HAVING yield_pct < 95.0
ORDER BY yield_pct ASC
LIMIT 50 OFFSET 10;
```

**타깃 (EDB PostgreSQL):**
```sql
SELECT
    production_line,
    TO_CHAR(shift_date, 'YYYY-MM-DD') AS shift_day,
    COUNT(*) AS total_units,
    SUM(CASE WHEN quality_status = 'PASS' THEN 1 ELSE 0 END) AS passed,
    ROUND(SUM(CASE WHEN quality_status = 'PASS' THEN 1 ELSE 0 END)::NUMERIC / COUNT(*) * 100, 2) AS yield_pct
FROM production_output
WHERE shift_date BETWEEN '2026-01-01' AND '2026-06-30'
GROUP BY production_line, TO_CHAR(shift_date, 'YYYY-MM-DD')
HAVING ROUND(SUM(CASE WHEN quality_status = 'PASS' THEN 1 ELSE 0 END)::NUMERIC / COUNT(*) * 100, 2) < 95.0
ORDER BY yield_pct ASC
LIMIT 50 OFFSET 10;
```

**적용된 변환**:
| 변경 사항 | 규칙 | 신뢰도 |
|----------|------|--------|
| 백틱 인용 제거 | 방언 규칙 (백틱 제거) | 1.0 |
| `DATE_FORMAT(d, '%Y-%m-%d')` → `TO_CHAR(d, 'YYYY-MM-DD')` | 방언 규칙 | 1.0 |
| `IF(cond, a, b)` → `CASE WHEN cond THEN a ELSE b END` | 방언 규칙 | 1.0 |
| 정수 나눗셈 → `::NUMERIC` 캐스트 | 방언 규칙 (PG 정수 나눗셈은 절삭) | 0.9 |
| `HAVING yield_pct` → 전체 표현식으로 확장 (PG는 HAVING에서 별칭 불허) | 방언 규칙 | 0.85 — 플래그: 별칭 확장 확인 필요 |
| `LIMIT 50 OFFSET 10` | 변경 없음 (구문 호환) | 1.0 |

**숨겨진 리스크**: `HAVING` 절 별칭 확장은 MySQL→PG에서 자주 발생하는 함정입니다. MySQL은 `HAVING yield_pct < 95.0`에서 SELECT 별칭을 허용하지만, PG는 전체 표현식을 요구합니다. Mimi는 별칭을 확장해야 하며, 이는 HAVING 절을 SELECT 목록과 연관 짓는 작업이 필요합니다 — 단순한 정규식 치환이 아닙니다.

---

### 3a.3 저장 프로시저 — BOM 전개 (MSSQL → EDB)

**소스 (T-SQL):**
```sql
CREATE PROCEDURE dbo.sp_explode_bom
    @parent_part_id INT,
    @quantity DECIMAL(18,4) = 1.0
AS
BEGIN
    SET NOCOUNT ON;

    -- Recursive BOM explosion with cumulative quantity
    ;WITH bom_tree AS (
        SELECT
            child_part_id, parent_part_id,
            qty_per_assembly * @quantity AS total_qty,
            1 AS level
        FROM bom_details
        WHERE parent_part_id = @parent_part_id

        UNION ALL

        SELECT
            bd.child_part_id, bd.parent_part_id,
            bd.qty_per_assembly * bt.total_qty,
            bt.level + 1
        FROM bom_details bd
        JOIN bom_tree bt ON bd.parent_part_id = bt.child_part_id
        WHERE bt.level < 20  -- prevent infinite recursion
    )
    SELECT
        bt.child_part_id, p.part_number, p.description,
        bt.total_qty, bt.level,
        CASE WHEN i.qty_on_hand < bt.total_qty
             THEN 'SHORTAGE' ELSE 'OK' END AS availability
    FROM bom_tree bt
    JOIN parts p ON p.part_id = bt.child_part_id
    LEFT JOIN inventory i ON i.part_id = bt.child_part_id
    ORDER BY bt.level, p.part_number
    OPTION (MAXRECURSION 100);
END
```

**타깃 (EDB PL/pgSQL):**
```sql
CREATE OR REPLACE FUNCTION sp_explode_bom(
    p_parent_part_id INTEGER,
    p_quantity NUMERIC(18,4) DEFAULT 1.0
) RETURNS TABLE (
    child_part_id INTEGER,
    part_number VARCHAR,
    description TEXT,
    total_qty NUMERIC,
    bom_level INTEGER,
    availability VARCHAR
) AS $$
BEGIN
    RETURN QUERY
    WITH RECURSIVE bom_tree AS (
        SELECT
            bd.child_part_id, bd.parent_part_id,
            bd.qty_per_assembly * p_quantity AS total_qty,
            1 AS level
        FROM bom_details bd
        WHERE bd.parent_part_id = p_parent_part_id

        UNION ALL

        SELECT
            bd.child_part_id, bd.parent_part_id,
            bd.qty_per_assembly * bt.total_qty,
            bt.level + 1
        FROM bom_details bd
        JOIN bom_tree bt ON bd.parent_part_id = bt.child_part_id
        WHERE bt.level < 20
    )
    SELECT
        bt.child_part_id, p.part_number, p.description,
        bt.total_qty, bt.level,
        CASE WHEN i.qty_on_hand < bt.total_qty
             THEN 'SHORTAGE'::VARCHAR ELSE 'OK'::VARCHAR END
    FROM bom_tree bt
    JOIN parts p ON p.part_id = bt.child_part_id
    LEFT JOIN inventory i ON i.part_id = bt.child_part_id
    ORDER BY bt.level, p.part_number;
END;
$$ LANGUAGE plpgsql;
```

**적용된 변환**:
| 변경 사항 | 규칙 | 신뢰도 |
|----------|------|--------|
| `CREATE PROCEDURE` → `CREATE OR REPLACE FUNCTION` | SP 템플릿 (PG v11 이전 결과 집합) | 0.7 — EPAS는 `PROCEDURE` 직접 지원 가능 |
| `@param` → `p_param` (명명) + 위치 바인딩 | SP 템플릿 | 0.9 |
| `DECIMAL(18,4)` → `NUMERIC(18,4)` | 타입 맵 | 1.0 |
| `SET NOCOUNT ON` → 제거 | 제거 (PG에 동등 구문 없음) | 1.0 |
| `;WITH` → `WITH RECURSIVE` | 방언 규칙 | 0.95 |
| `OPTION (MAXRECURSION 100)` → 제거 | 제거 (PG는 쿼리별 재귀 제한 없음; `max_recursive_iterations` GUC 사용) | 0.7 — **플래그: 재귀 제한 동작 변화** |
| `BEGIN...END` → `$$ ... $$ LANGUAGE plpgsql` | SP 템플릿 | 1.0 |

**숨겨진 리스크**:
1. **PROCEDURE vs FUNCTION**: MSSQL 프로시저는 `SELECT`로 결과 집합을 반환하지만, PG는 `RETURNS TABLE` 함수 또는 `RETURNS SETOF`가 필요합니다. EPAS는 암묵적 결과 집합을 포함한 `CREATE PROCEDURE`를 지원합니다 — 이것이 범위 Q1(EPAS vs 커뮤니티 PG)이 중요한 이유입니다.
2. **MAXRECURSION 제거**: MSSQL의 `OPTION (MAXRECURSION 100)`은 CTE 깊이를 제한합니다. PG에는 쿼리별 동등 구문이 없습니다. BOM 데이터에 순환이 있으면 쿼리가 무한 실행됩니다. 애플리케이션 수준의 깊이 검사를 추가하거나 `max_recursive_iterations`(PG 16+)를 설정해야 합니다.
3. **CASE의 VARCHAR 캐스트**: PG는 CASE 표현식에서 타입 추론이 MSSQL보다 엄격합니다. 명시적 `::VARCHAR` 캐스트가 필요할 수 있습니다.

---

### 3a.4 트리거 — 출하 시 재고 자동 차감 (MSSQL → EDB)

**소스 (T-SQL — 문장 수준 트리거):**
```sql
CREATE TRIGGER trg_shipment_decrement_inventory
ON shipments
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;

    -- Decrement inventory for all shipped items (set-based)
    UPDATE i
    SET i.qty_on_hand = i.qty_on_hand - ins.shipped_qty,
        i.last_issue_date = GETDATE()
    FROM inventory i
    JOIN inserted ins ON ins.part_id = i.part_id
                     AND ins.warehouse_id = i.warehouse_id;

    -- Flag shortages
    INSERT INTO inventory_alerts (part_id, warehouse_id, alert_type, created_at)
    SELECT i.part_id, i.warehouse_id, 'SHORTAGE', GETDATE()
    FROM inventory i
    JOIN inserted ins ON ins.part_id = i.part_id
                     AND ins.warehouse_id = i.warehouse_id
    WHERE i.qty_on_hand < ISNULL(i.safety_stock, 0);
END;
```

**타깃 (EDB PostgreSQL — 행 수준 트리거 + 함수):**
```sql
CREATE OR REPLACE FUNCTION fn_shipment_decrement_inventory()
RETURNS TRIGGER AS $$
BEGIN
    -- Decrement inventory for this shipped item (row-level, called per row)
    UPDATE inventory
    SET qty_on_hand = qty_on_hand - NEW.shipped_qty,
        last_issue_date = NOW()
    WHERE part_id = NEW.part_id
      AND warehouse_id = NEW.warehouse_id;

    -- Flag shortage if below safety stock
    IF (SELECT qty_on_hand FROM inventory
        WHERE part_id = NEW.part_id AND warehouse_id = NEW.warehouse_id)
       < COALESCE((SELECT safety_stock FROM inventory
                   WHERE part_id = NEW.part_id AND warehouse_id = NEW.warehouse_id), 0)
    THEN
        INSERT INTO inventory_alerts (part_id, warehouse_id, alert_type, created_at)
        VALUES (NEW.part_id, NEW.warehouse_id, 'SHORTAGE', NOW());
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_shipment_decrement_inventory
    AFTER INSERT ON shipments
    FOR EACH ROW
    EXECUTE FUNCTION fn_shipment_decrement_inventory();
```

**적용된 변환**:
| 변경 사항 | 규칙 | 신뢰도 |
<!-- Lines 400–800 of MSSQL_MYSQL_TO_EDB_FEASIBILITY.md — Korean translation -->

| 변경 사항 | 규칙 | 신뢰도 |
|--------|------|------------|
| 모놀리식 트리거 → 함수 + 트리거 쌍 | 트리거 템플릿 (PG는 별도 함수 필요) | 0.8 |
| `inserted` 의사(pseudo) 테이블 → `NEW` 레코드 | 트리거 템플릿 (구조적 모델 변경) | 0.6 — **주의: 집합 기반 → 행 기반 동작 변경** |
| `UPDATE ... FROM ... JOIN` → 단일 행 `UPDATE ... WHERE` | 트리거 템플릿 | 0.5 — **수동 검증 필요** |
| `GETDATE()` → `NOW()` | 방언(Dialect) 규칙 | 1.0 |
| `ISNULL` → `COALESCE` | 방언 규칙 | 1.0 |

**숨겨진 위험 — 이것이 가장 어려운 변환 클래스입니다**:
1. **문장 수준 → 행 수준 의미론**: MSSQL 트리거는 INSERT 문 한 번에 한 번 실행되며, `inserted`(삽입된 모든 행을 담은 테이블)를 사용합니다. PG 트리거는 **행마다** 한 번씩 실행됩니다. 단일 `INSERT ... SELECT`로 출하 행 1,000개가 삽입되면, MSSQL 트리거는 재고 행 1,000개를 UPDATE 1회로 처리하지만, PG 트리거는 1,000번의 개별 UPDATE를 실행합니다. **성능 및 트랜잭션 동작이 근본적으로 다릅니다.**
2. **경쟁 조건(Race condition)**: 행 수준 실행은 동일 part_id에 대한 동시 삽입이 서로 끼어들 수 있어, `qty_on_hand`의 오래된 값을 읽을 가능성이 있습니다. MSSQL의 집합 기반 방식은 `inserted` 테이블에서 자연스럽게 직렬화됩니다. PG에서는 명시적 `FOR UPDATE` 잠금 또는 `STATEMENT` 수준 트리거(PG 10+에서 `REFERENCING NEW TABLE AS`를 통한 전이 테이블 지원)가 필요합니다.
3. **경고 중복**: PG에서는 부족 검사가 행마다 실행되므로, 다중 행 삽입 시 동일 part/warehouse 조합에 대한 중복 경고가 삽입될 수 있습니다. MSSQL의 집합 기반 방식은 이를 자연스럽게 중복 제거합니다.

**자동화 한계**: `inserted`/`deleted` 의사 테이블을 사용하는 트리거는 기계적으로 행 수준 `NEW`/`OLD`로 변환할 수 있지만, 집합 기반 대 행 기반 의미론에 대한 인간 검토 없이는 **동작 동등성이 보장되지 않습니다**. 복잡한 트리거의 신뢰도: **0.5–0.6**. 이것이 §5.1에서 트리거를 1등급 위험 범주로 분류하는 이유입니다.

**EPAS 문장 수준 트리거 대안 (권장 — 집합 기반 의미론 보존):**

위의 행 수준 형태는 MSSQL의 집합 기반 동작을 잃게 됩니다. PostgreSQL 10+/EPAS는 **전이 테이블(`REFERENCING NEW TABLE AS ...`)을 사용하는 문장 수준 트리거**를 지원하여, 영향 받은 모든 행을 관계(relation)로 노출합니다 — MSSQL `inserted` 의사 테이블의 직접적인 유사체입니다. 이를 통해 충실한 집합 기반 변환이 가능하며 위의 숨겨진 위험 #1–#3을 해소합니다:

```sql
CREATE OR REPLACE FUNCTION fn_shipment_decrement_inventory()
RETURNS TRIGGER AS $$
BEGIN
    -- Set-based: one UPDATE over ALL inserted rows (mirrors MSSQL's `inserted`)
    UPDATE inventory i
    SET qty_on_hand = i.qty_on_hand - nr.shipped_qty,
        last_issue_date = NOW()
    FROM new_rows nr
    WHERE nr.part_id = i.part_id
      AND nr.warehouse_id = i.warehouse_id;

    -- Set-based shortage flagging; DISTINCT avoids the per-row alert duplication
    INSERT INTO inventory_alerts (part_id, warehouse_id, alert_type, created_at)
    SELECT DISTINCT i.part_id, i.warehouse_id, 'SHORTAGE', NOW()
    FROM inventory i
    JOIN new_rows nr ON nr.part_id = i.part_id
                    AND nr.warehouse_id = i.warehouse_id
    WHERE i.qty_on_hand < COALESCE(i.safety_stock, 0);

    RETURN NULL;   -- AFTER STATEMENT triggers ignore the return value
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_shipment_decrement_inventory
    AFTER INSERT ON shipments
    REFERENCING NEW TABLE AS new_rows
    FOR EACH STATEMENT
    EXECUTE FUNCTION fn_shipment_decrement_inventory();
```

**이 방식이 권장되는 이유**: MSSQL과 마찬가지로 **문장당 한 번** 실행되고(숨겨진 위험 #1, 성능 해소), 집합 기반 `UPDATE ... FROM new_rows`가 소스의 `UPDATE ... FROM inserted`와 행 단위로 일치하며(#2, 경쟁 조건 해소), `SELECT DISTINCT`가 중복 부족 경고를 축약합니다(#3, 경고 중복 해소). 전이 테이블은 **PostgreSQL 10+ / EPAS**가 필요합니다; 대상 버전을 확인하십시오(범위 Q1). 이 형태의 신뢰도: **0.75–0.85** — 소스와 구조적으로 일치하므로 행 수준 포팅보다 실질적으로 높습니다. 행 수준 `FOR EACH ROW` 형태는 로직이 진정으로 행 단위인 경우(예: 집합 컨텍스트 없이 `OLD`/`NEW` 스칼라 값을 참조해야 하는 경우)에만 사용하십시오.

---

### 3a.5 임베디드 SQL — 작업지시 화면 (Java/JDBC, MSSQL → EDB)

**소스 (Java with MSSQL JDBC):**
```java
import com.microsoft.sqlserver.jdbc.SQLServerDataSource;
String connUrl = "jdbc:sqlserver://mfg-db01:1433;databaseName=MES;encrypt=true";
Connection conn = DriverManager.getConnection(connUrl, user, pass);

String sql = "SELECT TOP 50 wo.work_order_id, wo.part_number, " +
    "wo.qty_ordered, wo.qty_completed, " +
    "DATEDIFF(HOUR, wo.start_time, GETDATE()) AS elapsed_hours, " +
    "ISNULL(wo.priority, 'NORMAL') AS priority " +
    "FROM work_orders wo WITH (NOLOCK) " +
    "WHERE wo.status = ? AND wo.production_line = ? " +
    "ORDER BY wo.start_time DESC";

PreparedStatement ps = conn.prepareStatement(sql);
ps.setNString(1, status);        // nvarchar parameter
ps.setString(2, lineId);
ResultSet rs = ps.executeQuery();
while (rs.next()) {
    int woId = rs.getInt("work_order_id");
    BigDecimal qty = rs.getBigDecimal("qty_ordered");
    int hours = rs.getInt("elapsed_hours");
    String prio = rs.getNString("priority");  // nvarchar result
}
```

**대상 (Java with PostgreSQL JDBC):**
```java
import org.postgresql.ds.PGSimpleDataSource;
String connUrl = "jdbc:postgresql://edb-prod:5444/MES";   // or jdbc:edb://
Connection conn = DriverManager.getConnection(connUrl, user, pass);

String sql = "SELECT wo.work_order_id, wo.part_number, " +
    "wo.qty_ordered, wo.qty_completed, " +
    "EXTRACT(EPOCH FROM (NOW() - wo.start_time)) / 3600 AS elapsed_hours, " +
    "COALESCE(wo.priority, 'NORMAL') AS priority " +
    "FROM work_orders wo " +
    "WHERE wo.status = ? AND wo.production_line = ? " +
    "ORDER BY wo.start_time DESC " +
    "LIMIT 50";

PreparedStatement ps = conn.prepareStatement(sql);
ps.setString(1, status);          // no nvarchar distinction in PG
ps.setString(2, lineId);
ResultSet rs = ps.executeQuery();
while (rs.next()) {
    int woId = rs.getInt("work_order_id");
    BigDecimal qty = rs.getBigDecimal("qty_ordered");
    double hours = rs.getDouble("elapsed_hours");  // EXTRACT returns double, not int
    String prio = rs.getString("priority");          // no getNString in PG
}
```

**4개 계층에 걸쳐 필요한 변경 사항**:

| 계층 | 변경 사항 | Mimi 자동화 여부 | 신뢰도 |
|-------|--------|---------------------|------------|
| **Import** | `com.microsoft.sqlserver.jdbc.*` → `org.postgresql.*` | 패턴 기반 치환 | 0.9 |
| **연결 URL** | `jdbc:sqlserver://...` → `jdbc:postgresql://...` | `ConnectionConfig` 프리셋 | 0.95 |
| **SQL 문자열** | TOP→LIMIT; DATEDIFF→EXTRACT; ISNULL→COALESCE; NOLOCK 제거 | 방언 규칙 (추출 + 번역) | 0.85 |
| **드라이버 API** | `setNString`/`getNString` → base API; `getInt`→`getDouble` | **불가 — 수동** | — |

**숨겨진 위험**:
1. **`DATEDIFF` → `EXTRACT`**: MSSQL `DATEDIFF(HOUR, start, end)`는 정수(잘라냄)를 반환합니다. PG `EXTRACT(EPOCH FROM interval) / 3600`은 `double precision`을 반환합니다. 호스트 코드의 `rs.getInt("elapsed_hours")`는 타입 불일치 예외가 발생하거나 묵시적으로 잘릴 수 있습니다. **호스트 코드를 `getDouble()`로 변경하거나, SQL에서 `FLOOR()`로 감싸야 합니다.**
2. **`nvarchar` → `varchar`**: PG에는 `nvarchar`/`nchar` 구분이 없으며, 모든 문자열은 UTF-8 `varchar`/`text`입니다. JDBC의 `setNString`/`getNString` 메서드는 PG 드라이버에 존재하지 않습니다. 호스트 코드를 `setString`/`getString`으로 변경해야 합니다.
3. **연결 문자열 구조**: MSSQL은 세미콜론으로 구분된 속성(`databaseName=X;encrypt=true`)을 사용하지만, PG는 경로 형식(`/dbname`)과 쿼리 문자열 속성(`?ssl=true`)을 사용합니다. 단순 찾기/바꾸기가 아닙니다.

**이것이 임베디드 SQL이 가장 겉으로 보기에 복잡한 범주인 이유입니다** (§5.3). Mimi는 SQL 추출 및 번역(~60–70%)을 자동화하지만, 4개 계층 중 3개는 언어별·드라이버별로 특수한 호스트 코드 변경이 필요합니다.

---

### 3a.6 셸 스크립트 — 야간 재고 동기화 (MSSQL → EDB)

**소스 (bash + sqlcmd):**
```bash
#!/bin/bash
# Nightly inventory snapshot → CSV export for warehouse system
EXPORT_DIR="/data/exports/inventory"
LOG="/var/log/mfg/inv_sync.log"

echo "[$(date)] Starting inventory sync" >> "$LOG"

sqlcmd -S mfg-db01 -U sa -P "${MSSQL_PWD}" -d MES -Q "
    SET NOCOUNT ON;
    SELECT part_number, warehouse_code, qty_on_hand, safety_stock,
           CONVERT(VARCHAR(10), last_receipt_date, 120) AS last_receipt
    FROM inventory
    WHERE qty_on_hand > 0
    ORDER BY warehouse_code, part_number
" -s "," -W -o "${EXPORT_DIR}/inv_$(date +%Y%m%d).csv"

if [ $? -ne 0 ]; then
    echo "[$(date)] ERROR: sqlcmd failed" >> "$LOG"
    exit 1
fi

# BCP bulk export of production history
bcp "SELECT * FROM production_output WHERE shift_date = CAST(GETDATE()-1 AS DATE)" \
    queryout "${EXPORT_DIR}/prod_$(date +%Y%m%d).csv" \
    -S mfg-db01 -U sa -P "${MSSQL_PWD}" -d MES -c -t ","

echo "[$(date)] Inventory sync complete" >> "$LOG"
```

**대상 (bash + psql):**
```bash
#!/bin/bash
# Nightly inventory snapshot → CSV export for warehouse system
EXPORT_DIR="/data/exports/inventory"
LOG="/var/log/mfg/inv_sync.log"

echo "[$(date)] Starting inventory sync" >> "$LOG"

PGPASSWORD="${EDB_PWD}" psql -h edb-prod -p 5444 -U app_user -d MES -c "
    COPY (
        SELECT part_number, warehouse_code, qty_on_hand, safety_stock,
               TO_CHAR(last_receipt_date, 'YYYY-MM-DD') AS last_receipt
        FROM inventory
        WHERE qty_on_hand > 0
        ORDER BY warehouse_code, part_number
    ) TO STDOUT WITH (FORMAT csv, HEADER)
" > "${EXPORT_DIR}/inv_$(date +%Y%m%d).csv"

if [ $? -ne 0 ]; then
    echo "[$(date)] ERROR: psql failed" >> "$LOG"
    exit 1
fi

# COPY export of production history (replaces bcp)
PGPASSWORD="${EDB_PWD}" psql -h edb-prod -p 5444 -U app_user -d MES -c "
    COPY (
        SELECT * FROM production_output
        WHERE shift_date = CURRENT_DATE - INTERVAL '1 day'
    ) TO STDOUT WITH (FORMAT csv)
" > "${EXPORT_DIR}/prod_$(date +%Y%m%d).csv"

echo "[$(date)] Inventory sync complete" >> "$LOG"
```

**적용된 변환**:
| 변경 사항 | 규칙 | 신뢰도 |
|--------|------|------------|
| `sqlcmd -Q "..."` → `PGPASSWORD=... psql -c "..."` | 셸 스캐너 + 연결 프리셋 | 0.8 |
| `bcp ... queryout` → `psql -c "COPY (...) TO STDOUT"` | 셸 스캐너 (BCP 패턴) | 0.7 — **주의: bcp 의미론은 COPY와 다름** |
| `CONVERT(date, 120)` → `TO_CHAR(date, 'YYYY-MM-DD')` | 방언 규칙 | 1.0 |
| `GETDATE()-1` → `CURRENT_DATE - INTERVAL '1 day'` | 방언 규칙 | 0.95 |
| `SET NOCOUNT ON` → 제거 | 제거 규칙 | 1.0 |
| `-s "," -W -o file` → `WITH (FORMAT csv, HEADER)` | 셸 스캐너 | 0.7 |
| `sa` 사용자 → `app_user` | **수동** — 보안 검토 필요 | — |

**숨겨진 위험**:
1. **`bcp` → `COPY`**: `bcp`는 인증 플래그를 포함한 queryout을 지원하지만, PG `COPY TO STDOUT`은 쿼리를 `COPY(...)`로 감싸야 합니다. 행 형식, 인용(quoting), NULL 처리 방식이 다릅니다. CSV 출력이 바이트 단위로 동일하지 않을 수 있습니다.
2. **인증**: MSSQL은 `-U sa -P pwd` (SQL 인증)를 사용하지만, PG는 `PGPASSWORD` 환경 변수 또는 `.pgpass` 파일을 사용합니다. `sa` 슈퍼유저는 그대로 이전해서는 안 되며, 보안 검토가 필요합니다.
3. **종료 코드**: `sqlcmd`와 `psql`은 부분 실패에 대한 종료 코드 의미론이 다릅니다. `$?` 확인 로직을 조정해야 할 수 있습니다.

---

### 3a.7 저장 프로시저 커서 — 원가 롤업 루프 (MSSQL → EDB)

커서는 SP가 낮은 복잡도 티어에서 중간/높은 복잡도 티어로 떨어지는 가장 흔한 이유입니다(§5.2). 이 예제는 작업지시별 가중 평균 원가를 갱신하는 T-SQL `FAST_FORWARD` 커서를 두 가지 방식으로 변환합니다: (a) 커서를 완전히 제거하는 **권장 집합 기반 재작성** 방식과, (b) 루프 본문이 진정으로 행 단위로 실행되어야 할 때의 **충실한 행별 PG 형태**. 커서 타입 위험 분류(FAST_FORWARD / SCROLL / KEYSET / DYNAMIC)는 §5.4에 있습니다.

**소스 (T-SQL — `LOCAL FAST_FORWARD` 커서):**
```sql
CREATE PROCEDURE dbo.sp_rollup_workorder_cost
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @wo_id INT, @part_id INT, @qty DECIMAL(18,4), @unit_cost DECIMAL(18,6);

    DECLARE wo_cursor CURSOR LOCAL FAST_FORWARD FOR
        SELECT wo.work_order_id, wo.part_id, wo.qty_completed
        FROM work_orders wo
        WHERE wo.status = 'COMPLETE' AND wo.cost_posted = 0;

    OPEN wo_cursor;
    FETCH NEXT FROM wo_cursor INTO @wo_id, @part_id, @qty;

    WHILE @@FETCH_STATUS = 0
    BEGIN
        -- weighted-average unit cost for the part
        SELECT @unit_cost = AVG(unit_cost)
        FROM cost_history
        WHERE part_id = @part_id;

        UPDATE work_orders
        SET total_cost = @qty * @unit_cost, cost_posted = 1
        WHERE work_order_id = @wo_id;

        FETCH NEXT FROM wo_cursor INTO @wo_id, @part_id, @qty;
    END

    CLOSE wo_cursor;
    DEALLOCATE wo_cursor;
END
```

**대상 (a) — 권장 집합 기반 재작성 (커서 없음):**
```sql
CREATE OR REPLACE PROCEDURE sp_rollup_workorder_cost()
LANGUAGE plpgsql AS $$
BEGIN
    UPDATE work_orders wo
    SET total_cost = wo.qty_completed * ch.avg_cost,
        cost_posted = 1
    FROM (
        SELECT part_id, AVG(unit_cost) AS avg_cost
        FROM cost_history
        GROUP BY part_id
    ) ch
    WHERE wo.part_id = ch.part_id
      AND wo.status = 'COMPLETE'
      AND wo.cost_posted = 0;
END;
$$;
```

**대상 (b) — 행별 로직이 반드시 필요한 경우의 충실한 행별 형태 (`FOR ... IN` 루프):**
```sql
CREATE OR REPLACE PROCEDURE sp_rollup_workorder_cost()
LANGUAGE plpgsql AS $$
DECLARE
    rec        RECORD;
    v_unit_cost NUMERIC(18,6);
BEGIN
    -- FOR ... IN <query> LOOP replaces DECLARE/OPEN/FETCH/CLOSE/DEALLOCATE;
    -- the implicit cursor is forward-only read-only — the exact FAST_FORWARD semantics.
    FOR rec IN
        SELECT wo.work_order_id, wo.part_id, wo.qty_completed
        FROM work_orders wo
        WHERE wo.status = 'COMPLETE' AND wo.cost_posted = 0
    LOOP
        SELECT AVG(unit_cost) INTO v_unit_cost
        FROM cost_history
        WHERE part_id = rec.part_id;

        UPDATE work_orders
        SET total_cost = rec.qty_completed * v_unit_cost, cost_posted = 1
        WHERE work_order_id = rec.work_order_id;
    END LOOP;
END;
$$;
```

루프가 호출자(예: 행을 스트리밍하는 애플리케이션)에게 커서를 반환해야 한다면, 명시적 바운드 커서(`DECLARE cur CURSOR FOR ...` / `OPEN cur`) 또는 `RETURNS refcursor` 함수를 사용하십시오.

**적용된 변환**:
| 변경 사항 | 규칙 | 신뢰도 |
|--------|------|------------|
| T-SQL `CURSOR FAST_FORWARD` → `FOR rec IN ... LOOP` | 커서 템플릿 (형태 b) | 0.85 — 전진 전용 읽기 전용은 명확하게 대응 |
| 커서 루프 → 단일 집합 기반 `UPDATE ... FROM` | 집합 기반 재작성 (형태 a) | 0.6 — **주의: 권장 방식이나, 행별 순서/부작용에 의존하지 않음을 SME 확인 필요** |
| `@@FETCH_STATUS = 0` 루프 조건 → 묵시적 루프 종료 | 커서 템플릿 | 1.0 |
| `@var` 지역 변수 → `DECLARE ... ; SELECT ... INTO` | SP 템플릿 | 0.9 |
| `CREATE PROCEDURE` → `CREATE OR REPLACE PROCEDURE` | SP 템플릿 (EPAS/PG 11+ 프로시저) | 0.8 |

**숨겨진 위험**:
1. **집합 기반 대 행별 동등성**: 형태 (a)는 더 빠르고 깔끔하지만, 루프 본문에 **순서 의존적 부작용이 없는 경우**에만 유효합니다(예: 누적 합계, 순서 의존적 삽입, 행별 트리거 실행). 부작용이 존재하면 형태 (b)만 안전합니다. **재작성 전에 반드시 분류하십시오.**
2. **`FAST_FORWARD`는 쉬운 케이스입니다**: 전진 전용이고 읽기 전용이므로 `FOR` 루프가 충실하게 매핑됩니다. 더 어려운 T-SQL 커서 변형인 `SCROLL`, `KEYSET`, `DYNAMIC`은 `FOR` 루프에 매핑되지 않으며 의미론적 불일치가 있습니다(§5.4).
3. **위치 지정 업데이트(Positioned update)**: T-SQL `UPDATE ... WHERE CURRENT OF <cursor>`는 PG의 **바운드** 커서(`DECLARE ... CURSOR` + `UPDATE ... WHERE CURRENT OF`)가 필요하며, `FOR` 루프로는 처리할 수 없습니다. 이러한 패턴을 별도로 감지하여 처리하십시오.
4. **커서 누수 동등성**: T-SQL은 명시적 `CLOSE`/`DEALLOCATE`가 필요하지만, PG `FOR` 루프는 묵시적 커서를 자동으로 닫습니다. 명시적 PG 커서는 여전히 닫아야 합니다(또는 트랜잭션 종료에 의존) — 소스에서 닫히지 않은 열기(open)가 있으면 주의 표시를 하십시오.

**자동화 한계**: 전진 전용 `FAST_FORWARD`/기본 커서 → **0.85** (기계적으로 `FOR` 루프로 변환). 집합 기반 재작성이 권장되지만 동등성이 비즈니스 의미론에 달려 있어 신뢰도 상한선은 **~0.6**입니다. `SCROLL`/`KEYSET`/`DYNAMIC` 커서는 신뢰도가 0.5 미만으로 떨어지며 SME 검토가 필요합니다 — §5.4 참고.

---

### 3a.8 복잡한 조인 (MSSQL → EDB)

조인 문법은 T-SQL이 ANSI SQL에서 가장 많이 벗어나는 영역이며, 기계적 번역이 **결과의 의미론을 조용히 바꿀 수** 있는 곳입니다. 제조 스키마(작업지시 ↔ 공정 ↔ 재고 ↔ 로트)에서 네 가지 패턴이 반복적으로 나타납니다. MSSQL은 비ANSI `*=`/`=*` 외부 조인 연산자를 폐기했고(호환성 수준 ≥ 90 / SQL Server 2005+에서 미지원), `APPLY`는 MySQL에 해당 기능이 없습니다(MySQL은 파생 테이블 또는 8.0.14+의 `LATERAL` 사용).

**(1) `CROSS APPLY` → `CROSS JOIN LATERAL`** — 행별 상관 서브쿼리 (예: 작업지시당 최근 공정 3개):

```sql
-- MSSQL
SELECT wo.work_order_id, op.operation_seq, op.machine_id
FROM work_orders wo
CROSS APPLY (
    SELECT TOP 3 o.operation_seq, o.machine_id
    FROM operations o
    WHERE o.work_order_id = wo.work_order_id
    ORDER BY o.operation_seq DESC
) op;
```
```sql
-- EDB PostgreSQL
SELECT wo.work_order_id, op.operation_seq, op.machine_id
FROM work_orders wo
CROSS JOIN LATERAL (
    SELECT o.operation_seq, o.machine_id
    FROM operations o
    WHERE o.work_order_id = wo.work_order_id
    ORDER BY o.operation_seq DESC
    LIMIT 3
) op;
```

**(2) `OUTER APPLY` → `LEFT JOIN LATERAL ... ON true`** — 상관 서브쿼리에 결과가 없더라도 구동(driving) 행을 유지:

```sql
-- MSSQL
SELECT wo.work_order_id, inv.qty_on_hand
FROM work_orders wo
OUTER APPLY (
    SELECT i.qty_on_hand
    FROM inventory i
    WHERE i.part_id = wo.part_id
      AND i.warehouse_id = wo.warehouse_id
) inv;
```
```sql
-- EDB PostgreSQL
SELECT wo.work_order_id, inv.qty_on_hand
FROM work_orders wo
LEFT JOIN LATERAL (
    SELECT i.qty_on_hand
    FROM inventory i
    WHERE i.part_id = wo.part_id
      AND i.warehouse_id = wo.warehouse_id
) inv ON true;     -- ON true is mandatory: it preserves OUTER APPLY's keep-left semantics
```

**(3) 레거시 비ANSI 외부 조인 `*=` / `=*` → ANSI `LEFT`/`RIGHT OUTER JOIN ... ON`**:

```sql
-- MSSQL (deprecated, compat level < 90 only)
SELECT wo.work_order_id, i.qty_on_hand
FROM work_orders wo, inventory i
WHERE wo.part_id *= i.part_id        -- left outer join
  AND wo.qty_completed > 0;          -- this filter is on the LEFT table — stays a filter
```
```sql
-- EDB PostgreSQL (ANSI)
SELECT wo.work_order_id, i.qty_on_hand
FROM work_orders wo
LEFT OUTER JOIN inventory i ON wo.part_id = i.part_id
WHERE wo.qty_completed > 0;
```
`*=`/`=*` 연산자는 조인 조건을 `WHERE` 절에 묻어버립니다. **어떤 조건이 조인 조건**(`ON`으로 이동)이고 **어떤 것이 필터**(`WHERE`에 유지)인지 구분하는 것이 핵심 위험입니다 — 그리고 이것이 외부 조인이 조용히 내부 조인으로 변환되는 바로 그 지점입니다(패턴 4 참고). `=*`는 `RIGHT OUTER JOIN`이 됩니다.

**(4) 다중 테이블 외부 조인 체인 — 외부 조인이 내부 조인으로 붕괴되는 함정** (작업지시 → 공정 → 재고):

```sql
-- MSSQL — intent: keep every work order, even with no operations / no inventory
SELECT wo.work_order_id, op.operation_seq, i.qty_on_hand
FROM work_orders wo
LEFT JOIN operations op ON op.work_order_id = wo.work_order_id
LEFT JOIN inventory  i  ON i.part_id = op.part_id
WHERE i.qty_on_hand > 0;     -- BUG: predicate on the right table of a LEFT JOIN
```
```sql
-- EDB PostgreSQL — two correct readings; the converter must NOT guess silently
-- (a) if the filter was intended, the LEFT JOINs are effectively INNER — make it explicit:
SELECT wo.work_order_id, op.operation_seq, i.qty_on_hand
FROM work_orders wo
JOIN operations op ON op.work_order_id = wo.work_order_id
JOIN inventory  i  ON i.part_id = op.part_id
WHERE i.qty_on_hand > 0;

-- (b) if "keep every work order" was intended, move the predicate into the ON clause:
SELECT wo.work_order_id, op.operation_seq, i.qty_on_hand
FROM work_orders wo
LEFT JOIN operations op ON op.work_order_id = wo.work_order_id
LEFT JOIN inventory  i  ON i.part_id = op.part_id AND i.qty_on_hand > 0;
```

**함정을 명확히 기술하면**: **`LEFT JOIN`의 오른쪽(NULL 가능) 테이블에 대한 조건이 `WHERE` 절에 있으면, 해당 외부 조인이 조용히 내부 조인으로 변환됩니다** — `NULL > 0`은 절대 참이 아니므로, 외부 조인이 보존하려 했던 모든 행이 걸러집니다. T-SQL과 PG는 이 부분에서 **동일하게 동작**하므로, 버그가 그대로 이전됩니다 — 누군가 알아채지 않는 한. 변환기는 원 작성자가 필터(a)를 의도했는지 유지 조건(b)을 의도했는지 알 수 없으며, 둘 다 사람의 판단을 위해 주의 표시됩니다. NULL 전파는 **체인 순서**에도 의존합니다: `A LEFT JOIN B LEFT JOIN C`에서 `B`가 일치하지 않으면 `C`의 `ON` 컬럼이 `NULL`이 되므로, 이후 `C` 조건은 `A` 행이 제거되지 않으려면 반드시 `C`의 `ON` 절에 있어야 합니다.

**적용된 변환**:
| 변경 사항 | 규칙 | 신뢰도 |
|--------|------|------------|
| `CROSS APPLY` → `CROSS JOIN LATERAL`; 내부 `TOP n` → `LIMIT n` | 방언 규칙 | 0.9 |
| `OUTER APPLY` → `LEFT JOIN LATERAL ... ON true` | 방언 규칙 | 0.85 — 주의: `ON true` 보존 여부 확인 |
| `*=` / `=*` → `LEFT` / `RIGHT OUTER JOIN ... ON` | 방언 규칙 + 조건 분석 | 0.6 — WHERE 조인/필터 구분 필요 |
| 다중 테이블 외부 조인 체인 | 통과 (문법은 이미 ANSI) | 문법 1.0 / **의미론 0.5 — 오른쪽 테이블의 WHERE 조건 주의 표시** |

**숨겨진 위험 / 함정**:
1. **외부 조인 → 내부 조인 붕괴**: `LEFT JOIN`의 오른쪽 테이블에 대한 `WHERE` 조건이 있으면 내부 조인으로 전환됩니다(패턴 4). Mimi는 외부/좌측 조인 테이블의 컬럼을 참조하는 `WHERE` 조건 모두에 주의 표시를 하며, 필터/유지 의도를 자동으로 결정할 수 없습니다.
2. **`*=`/`=*` 조건 분리**: 변환기는 각 `WHERE` 항목이 조인 조건(`ON`으로 이동)인지 잔여 필터(`WHERE` 유지)인지 분류해야 합니다. 잘못 분류하면 내부/외부 결과가 뒤바뀝니다. SQL Server 2005 이후 폐기되었으므로 레거시 코드에만 나타나지만, 존재할 경우 고위험입니다.
3. **`OUTER APPLY`에서 `ON true` 누락**: `ON true`를 생략하거나 `ON false`를 작성하면 좌측 유지 의미론이 조용히 제거되어 크로스/내부 동작으로 변합니다.
4. **MySQL에는 APPLY 없음**: `CROSS APPLY`/`OUTER APPLY` 형태를 사용하는 MySQL 소스는 상관 파생 테이블 또는 (8.0.14+) `LATERAL`로 표현됩니다; MySQL 프론트엔드가 동일한 PG `LATERAL` 출력 전에 이를 정규화합니다.
5. **`LATERAL` 성능**: `JOIN LATERAL`은 구동 행마다 서브쿼리를 실행하므로, 작업지시 세트가 클 경우 플래너 동작이 MSSQL의 `APPLY`와 다를 수 있습니다. 성능은 Phase E에서 검증되며, 가정하지 않습니다.

---

#### Pattern 1 — MERGE / UPSERT (재고 평가, 재고 upsert)

**Source (MSSQL `MERGE`):**
```sql
MERGE inventory AS tgt
USING staging_receipts AS src
   ON tgt.part_id = src.part_id AND tgt.warehouse_id = src.warehouse_id
WHEN MATCHED THEN
    UPDATE SET tgt.qty_on_hand = tgt.qty_on_hand + src.received_qty,
               tgt.last_receipt_date = GETDATE()
WHEN NOT MATCHED BY TARGET THEN
    INSERT (part_id, warehouse_id, qty_on_hand, last_receipt_date)
    VALUES (src.part_id, src.warehouse_id, src.received_qty, GETDATE())
WHEN NOT MATCHED BY SOURCE AND tgt.warehouse_id = @wh THEN
    DELETE;
```

**Target (EDB PostgreSQL):**
```sql
-- WHEN MATCHED + WHEN NOT MATCHED BY TARGET → INSERT ... ON CONFLICT
INSERT INTO inventory (part_id, warehouse_id, qty_on_hand, last_receipt_date)
SELECT src.part_id, src.warehouse_id, src.received_qty, NOW()
FROM staging_receipts src
ON CONFLICT (part_id, warehouse_id) DO UPDATE
    SET qty_on_hand = inventory.qty_on_hand + EXCLUDED.qty_on_hand,
        last_receipt_date = NOW();

-- WHEN NOT MATCHED BY SOURCE THEN DELETE → ON CONFLICT에 동등한 구문 없음; 별도 statement 필요
DELETE FROM inventory tgt
WHERE tgt.warehouse_id = :wh
  AND NOT EXISTS (SELECT 1 FROM staging_receipts src
                  WHERE src.part_id = tgt.part_id
                    AND src.warehouse_id = tgt.warehouse_id);
```

**Source (MySQL `INSERT ... ON DUPLICATE KEY UPDATE`):**
```sql
INSERT INTO inventory (part_id, warehouse_id, qty_on_hand, last_receipt_date)
VALUES (101, 5, 40, NOW())
ON DUPLICATE KEY UPDATE
    qty_on_hand = qty_on_hand + VALUES(qty_on_hand),
    last_receipt_date = NOW();
```

**Target (EDB PostgreSQL):**
```sql
INSERT INTO inventory (part_id, warehouse_id, qty_on_hand, last_receipt_date)
VALUES (101, 5, 40, NOW())
ON CONFLICT (part_id, warehouse_id) DO UPDATE
    SET qty_on_hand = inventory.qty_on_hand + EXCLUDED.qty_on_hand,
        last_receipt_date = NOW();
```

**적용된 변환**:
| 변경 내용 | 규칙 | Confidence |
|-----------|------|------------|
| MySQL `ON DUPLICATE KEY UPDATE` → `ON CONFLICT DO UPDATE` | Dialect rule | 0.9 |
| MySQL `VALUES(col)` → `EXCLUDED.col` | Dialect rule | 0.9 |
| `MERGE WHEN MATCHED/NOT MATCHED` → `ON CONFLICT DO UPDATE` | MERGE 분해 | 0.6 — conflict target 추론 필요 |
| MSSQL `WHEN NOT MATCHED BY SOURCE` → 별도 DELETE/UPDATE | **`ON CONFLICT` 동등 없음** | 0.45 — **수동**; 원자성 달라짐 |

**숨겨진 위험**:
1. **`WHEN NOT MATCHED BY SOURCE`에 대응하는 `ON CONFLICT` 구문이 존재하지 않는다.** `INSERT ... ON CONFLICT`는 삽입 대상 행만 처리하며, 소스에 없는 target 행에는 접근할 수 없다. DELETE/UPDATE 처리를 별도 `DELETE`/`UPDATE ... WHERE NOT EXISTS`로 분리하면 MSSQL `MERGE`가 보장하던 단일 statement 원자성이 깨진다. **수동 처리 필요.**
2. **Conflict-target 추론.** `ON CONFLICT`에는 unique index / PK 컬럼 목록을 명시해야 하므로, 변환기가 `MERGE ... ON` 조건에서 이를 도출하고 해당 constraint가 실제로 존재하는지 확인해야 한다. 잘못되거나 누락된 constraint는 어떤 행이 UPDATE되고 INSERT되는지를 조용히 바꿔버린다.
3. **MySQL 다중 행 `VALUES()` + `LAST_INSERT_ID()` 상호작용** 및 MSSQL `MERGE`의 `OUTPUT` 절은 PG에 직접 대응이 없다(`RETURNING`은 statement 단위이며 branch 단위가 아니다).
4. **MSSQL `MERGE`의 동시성 버그** (잘 알려진 race condition / `HOLDLOCK` 필요 문제)는 그대로 이식되지 않는다. PG `ON CONFLICT`는 행 단위로 원자적이지만, 분해된 다중 statement 형태는 그렇지 않다.

*제조 업무 맥락: staging 입고 데이터로부터 재고 수량을 upsert하는 재고 평가 처리.*

#### Pattern 2 — JOIN을 포함한 다중 테이블 UPDATE (BOM 업데이트)

**Source (MSSQL `UPDATE ... FROM ... JOIN`):**
```sql
UPDATE bom
SET bom.std_cost = pc.unit_cost * bom.qty_per_assembly
FROM bom
JOIN part_costs pc ON pc.part_id = bom.child_part_id
WHERE bom.parent_part_id = @assembly_id;
```

**Target (EDB PostgreSQL — `UPDATE ... FROM`, 단일 target):**
```sql
UPDATE bom
SET std_cost = pc.unit_cost * bom.qty_per_assembly
FROM part_costs pc
WHERE pc.part_id = bom.child_part_id
  AND bom.parent_part_id = :assembly_id;
```

**Source (MySQL 다중 target UPDATE — 두 테이블을 동시에 업데이트):**
```sql
UPDATE bom b
JOIN part_costs pc ON pc.part_id = b.child_part_id
SET b.std_cost   = pc.unit_cost * b.qty_per_assembly,
    pc.last_used = NOW()
WHERE b.parent_part_id = 42;
```

**Target (EDB PostgreSQL — 반드시 분리해야 함; PG는 statement당 하나의 테이블만 업데이트):**
```sql
-- PG는 bom과 part_costs를 하나의 statement로 업데이트할 수 없음 → 두 개의 statement로 분리 (트랜잭션으로 묶기)
UPDATE bom b
SET std_cost = pc.unit_cost * b.qty_per_assembly
FROM part_costs pc
WHERE pc.part_id = b.child_part_id
  AND b.parent_part_id = 42;

UPDATE part_costs pc
SET last_used = NOW()
FROM bom b
WHERE pc.part_id = b.child_part_id
  AND b.parent_part_id = 42;
```

**적용된 변환**:
| 변경 내용 | 규칙 | Confidence |
|-----------|------|------------|
| MSSQL `UPDATE...FROM t JOIN u` → `UPDATE...FROM u WHERE` | Dialect rule | 0.8 — PG `FROM`에 target 중복 불가 |
| MySQL 단일 target `UPDATE t1 JOIN t2` → `UPDATE t1...FROM t2` | Dialect rule | 0.8 |
| MySQL **다중 target** UPDATE → 복수 PG `UPDATE` 분리 | UPDATE 분해 | 0.55 — **수동**; 원자성 깨짐 |

**숨겨진 위험**:
1. **`FROM`에 target 테이블 중복 기재.** MSSQL에서는 target 테이블이 `UPDATE`와 `FROM` 양쪽에 등장하는데, 이를 그대로 PG에 적용하면 의도치 않은 self-join(카르테시안 곱에 가까운 중복)이 발생해 결과가 조용히 틀려진다. 변환기는 PG `FROM` 목록에서 target 테이블을 반드시 제거해야 한다.
2. **MySQL 다중 target UPDATE는 PG에서 단일 statement로 표현할 수 없다.** 복수의 `UPDATE`로 분리하면 원자성이 달라지고(각 statement가 독립적으로 row lock을 커밋), 실행 순서도 바뀐다. 동시 접속 reader는 테이블 1은 업데이트됐지만 테이블 2는 아직인 중간 상태를 볼 수 있다. 명시적 트랜잭션으로 묶어야 하며, 그렇게 해도 visibility 모델은 다르다. **수동 검토 필요.**
3. **Join 다중성.** Join이 target 행 하나에 여러 source 행을 매칭할 경우, MSSQL은 임의로 하나를 선택하며(non-deterministic), PG도 `FROM`을 통해 임의로 선택하나 오류는 발생시키지 않는다. Join이 1:1임이 보장되지 않으면 결과가 달라질 수 있다.

*제조 업무 맥락: BOM 원가 전개 / 부품 원가 변경을 조립품 전체에 전파하는 처리.*

#### Pattern 3 — 비표준 GROUP BY (생산 리포팅)

**Source (MySQL — bare `GROUP BY`, `ONLY_FULL_GROUP_BY` 없는 `sql_mode`):**
```sql
SELECT production_line, shift_code, part_number, SUM(units_produced) AS total
FROM production_output
GROUP BY production_line;   -- shift_code, part_number이 GROUP BY에 없음 (레거시 MySQL에서는 허용)
```

**Target (EDB PostgreSQL):**
```sql
-- PG는 집계되지 않은 SELECT 컬럼을 모두 GROUP BY에 포함해야 함...
SELECT production_line, shift_code, part_number, SUM(units_produced) AS total
FROM production_output
GROUP BY production_line, shift_code, part_number;

-- ...또는, "라인별 대표 행 하나"가 의도였다면 DISTINCT ON 사용:
SELECT DISTINCT ON (production_line)
       production_line, shift_code, part_number,
       SUM(units_produced) OVER (PARTITION BY production_line) AS total
FROM production_output
ORDER BY production_line;
```

**Source (MSSQL 레거시 `GROUP BY ALL`):**
```sql
SELECT production_line, SUM(units_produced) AS total
FROM production_output
WHERE shift_date >= '2026-01-01'
GROUP BY ALL production_line;   -- 비권장; WHERE로 필터된 행에 대해서도 그룹을 출력함
```

**Target (EDB PostgreSQL):**
```sql
SELECT production_line, SUM(units_produced) AS total
FROM production_output
WHERE shift_date >= '2026-01-01'
GROUP BY production_line;   -- GROUP BY ALL은 PG에 없음; "빈 그룹" 행은 제거됨
```

**적용된 변환**:
| 변경 내용 | 규칙 | Confidence |
|-----------|------|------------|
| MySQL bare `GROUP BY` → 비집계 컬럼 전체로 `GROUP BY` 확장 | GROUP BY 완성 | 0.6 — **주의: grain 변경; SME 그룹화 확인 필수** |
| MySQL bare `GROUP BY` → `DISTINCT ON` (대표 행 의도) | 대안 재작성 | 0.5 — **주의: "그룹당 하나의 행"이 의도였을 때만 적용** |
| MSSQL `GROUP BY ALL` → `GROUP BY` (`ALL` 제거) | Dialect rule | 0.55 — PG에서 `GROUP BY ALL`의 빈 그룹 포함 동작 제거됨; 확인 필요 |

**숨겨진 위험**:
1. **Bare GROUP BY는 의미적으로 모호하다.** MySQL은 비그룹화 컬럼에 임의 값을 반환한다. PG는 이를 아예 금지한다. 변환기는 해당 컬럼들을 grouping key에 추가(행 수 변경)해야 할지, 아니면 대표 값(`DISTINCT ON` / `MIN`/`MAX`)으로 처리해야 할지 알 수 없다. **SME 판단 필요** — 잘못된 선택은 보고서 집계값을 조용히 바꾼다.
2. **`GROUP BY ALL`은 no-op가 아니다.** `WHERE`로 제외된 키에 대해서도 그룹(`NULL`/빈 집계 포함)을 출력했다. PG에는 동등한 기능이 없으며 해당 행들은 사라진다. 빈 그룹 행을 기대하는 다운스트림 리포트는 깨진다.
3. **함수 종속성 허용 범위.** `ONLY_FULL_GROUP_BY`가 있어도 MySQL은 PK에 함수 종속인 컬럼을 허용하지만 PG는 더 엄격하다. MySQL에서 합법인 컬럼도 PG에서는 명시적으로 GROUP BY에 추가하거나 집계 함수로 감싸야 할 수 있다.

*제조 업무 맥락: 레거시 쿼리가 느슨한 그룹화를 사용하던 라인·시프트별 생산 리포팅 롤업.*

#### Pattern 4 — Metadata / system-catalog 쿼리 (스키마 인트로스펙션 스크립트)

**Source (MSSQL `INFORMATION_SCHEMA` + `sys.*` DMV):**
```sql
-- INFORMATION_SCHEMA (이식 가능)
SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = 'dbo';

-- sys.* DMV (MSSQL 전용)
SELECT t.name AS table_name, c.name AS column_name, ty.name AS type_name
FROM sys.tables t
JOIN sys.columns c ON c.object_id = t.object_id
JOIN sys.types  ty ON ty.user_type_id = c.user_type_id;

SELECT name FROM sys.procedures;
SELECT name FROM sys.triggers WHERE is_disabled = 0;
```

**Target (EDB PostgreSQL):**
```sql
-- INFORMATION_SCHEMA는 기계적으로 매핑됨 (참고: 스키마 'dbo' → 'public')
SELECT table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'public';

-- sys.tables/sys.columns/sys.types → pg_catalog (컬럼 대 컬럼 1:1 매핑 없음; 수동 재매핑 필요)
SELECT c.relname AS table_name, a.attname AS column_name,
       format_type(a.atttypid, a.atttypmod) AS type_name
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
WHERE c.relkind = 'r' AND n.nspname = 'public';

SELECT proname FROM pg_proc p
  JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'public';
SELECT tgname FROM pg_trigger WHERE NOT tgisinternal;   -- sys.triggers → pg_trigger
```

**Source (MySQL `INFORMATION_SCHEMA`):**
```sql
SELECT TABLE_NAME, AUTO_INCREMENT, ENGINE
FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_SCHEMA = DATABASE();
```

**Target (EDB PostgreSQL):**
```sql
-- ENGINE / AUTO_INCREMENT은 PG에 대응 개념 없음; sequence 값은 pg_sequences로 확인
SELECT table_name FROM information_schema.tables
WHERE table_schema = current_schema();
-- AUTO_INCREMENT 다음 값 → SELECT last_value FROM <table>_<col>_seq;  (테이블별 수동 처리)
```

**적용된 변환**:
| 변경 내용 | 규칙 | Confidence |
|-----------|------|------------|
| `INFORMATION_SCHEMA.x` → `information_schema.x` (소문자) | Dialect rule | 0.85 — `dbo`/`DATABASE()` → `public`/`current_schema()` |
| `sys.tables`/`sys.columns` → `pg_class`/`pg_attribute` | Catalog 재매핑 | 0.45 — **수동**; OID 기반 join |
| `sys.procedures`/`sys.triggers` → `pg_proc`/`pg_trigger` | Catalog 재매핑 | 0.5 — **수동**; 내부 행 필터 필수 |
| MySQL `ENGINE`/`AUTO_INCREMENT` catalog 컬럼 → PG에 동등 개념 없음 | — | 0.3 — **주의: 수동 처리 — 개념 자체가 PG에 존재하지 않음** |

**숨겨진 위험**:
1. **`sys.*` DMV는 MSSQL 전용이다.** OID/object_id 기반 메타데이터를 노출하며 PG와 컬럼 대 컬럼 대응이 없다. `pg_catalog`로의 재작성은 단순 치환이 아니라 수동 재매핑이다. Join 기준이 `object_id`에서 `oid`/`attrelid`로 바뀌고, 타입 정보는 `name` 컬럼 대신 `format_type()`으로 가져온다.
2. **`pg_catalog`는 내부 객체를 노출한다.** `pg_trigger`에는 FK 적용용 내부 트리거(`tgisinternal`)가 포함되고, `pg_proc`에는 내장 함수가 포함된다. MSSQL에서는 불필요했던 필터를 추가하지 않으면 인트로스펙션 스크립트가 과잉 보고한다.
3. **MySQL 엔진 개념이 사라진다.** `ENGINE=InnoDB`, 테이블 속성으로서의 `AUTO_INCREMENT`, `INFORMATION_SCHEMA.STATISTICS`의 인덱스 레이아웃은 PG에 동등 개념이 없다. 이를 기반으로 분기하는 인트로스펙션 로직은 전면 재설계해야 한다.
4. **대소문자 구분.** MSSQL `INFORMATION_SCHEMA`는 대소문자를 구분하지 않지만, PG는 인용부호 없는 식별자를 소문자로 fold하며 `information_schema` 컬럼명도 소문자다. `TABLE_NAME`을 문자 그대로 비교하는 스크립트는 행을 찾지 못할 수 있다.

*제조 업무 맥락: MES/ERP 테이블, 컬럼, 프로시저를 감사하는 데이터 딕셔너리 / 스키마 인트로스펙션 스크립트.*

#### Pattern 5 — 중첩/상관 서브쿼리에서 MSSQL 특유의 동작 (정리 작업)

**소스 (MSSQL — 서브쿼리 내 `TOP`, 상관 `DELETE`):**
```sql
-- 서브쿼리 안의 TOP n (부품별 최신 원가 행 선택)
SELECT p.part_id,
       (SELECT TOP 1 ch.unit_cost
        FROM cost_history ch
        WHERE ch.part_id = p.part_id
        ORDER BY ch.effective_date DESC) AS latest_cost
FROM parts p;

-- DELETE ... FROM ... JOIN 방식의 상관 DELETE
DELETE wo
FROM work_orders wo
JOIN closed_periods cp ON cp.period_id = wo.period_id
WHERE cp.is_locked = 1;
```

**대상 (EDB PostgreSQL):**
```sql
-- TOP 1 → LIMIT 1 (결정론적 결과를 위해 ORDER BY 필수)
SELECT p.part_id,
       (SELECT ch.unit_cost
        FROM cost_history ch
        WHERE ch.part_id = p.part_id
        ORDER BY ch.effective_date DESC
        LIMIT 1) AS latest_cost
FROM parts p;

-- 상관 DELETE → DELETE ... USING ...
DELETE FROM work_orders wo
USING closed_periods cp
WHERE cp.period_id = wo.period_id
  AND cp.is_locked = true;
```

**적용된 변환**:
| 변경 사항 | 규칙 | Confidence |
|-----------|------|------------|
| 서브쿼리 내 `TOP n` → `LIMIT n` (`ORDER BY` 뒤에 위치) | Dialect rule | 0.9 — 플래그: `ORDER BY` 없는 `TOP`은 두 방언 모두 비결정적 |
| `DELETE t FROM t JOIN u` → `DELETE FROM t USING u WHERE` | Dialect rule | 0.7 — 대상 테이블을 `USING`에 중복 금지 (self-join 함정) |
| `EXISTS (...)` 상관 조건 | Pass-through (호환) | 0.95 |
| 부작용/`OUTPUT`을 포함하는 서브쿼리에 대한 `EXISTS` | — | 0.4 — **드문 경우**; PG는 `EXISTS` 내 DML 부작용 불가 |

**숨겨진 위험**:
1. **`ORDER BY` 없는 `TOP`.** MSSQL `TOP 1`에 `ORDER BY`가 없으면 임의의 행을 반환한다. `LIMIT 1`로 변환해도 임의성은 유지되지만, 검토자가 결정론적 결과라고 잘못 판단할 수 있다. 명시적 `ORDER BY` 추가를 플래그로 표시해야 한다.
2. **상관 DELETE 자기 참조.** 다중 테이블 UPDATE(Pattern 2)와 마찬가지로, 대상 테이블은 `DELETE FROM`에만 나타나야 하며 `USING`에 반복되면 self-join이 발생해 과도한 삭제가 일어난다.
3. **부작용이 있는 `EXISTS`.** T-SQL에서는 DML/`OUTPUT`을 서브쿼리 안에 넣는 경우가 간혹 있으나, PG는 `EXISTS` 안에 데이터 변경 서브쿼리를 허용하지 않는다. 이 경우 CTE(`WITH ... AS (DELETE ... RETURNING ...)`)나 별도 구문으로 분리해야 하며, 동작 수준의 재설계가 필요하다.

*제조업 맥락: 잠긴 기간의 작업 지시를 정리하고 최신 원가 조회를 해소하는 기간 마감 정리 작업.*

#### Pattern 6 — MSSQL/MySQL 확장 윈도우 함수 (생산 보고서, 누적 합계)

**소스 (MSSQL — 암묵적 frame + `STRING_AGG`):**
```sql
SELECT part_id, shift_date, units_produced,
       SUM(units_produced) OVER (PARTITION BY part_id ORDER BY shift_date)
           AS running_total,                       -- 기본 frame = RANGE ... CURRENT ROW
       STRING_AGG(operator_code, ',')
           WITHIN GROUP (ORDER BY operator_code) AS operators
FROM production_output
GROUP BY part_id, shift_date, units_produced;
```

**소스 (MySQL — `GROUP_CONCAT`):**
```sql
SELECT part_id,
       GROUP_CONCAT(DISTINCT operator_code ORDER BY operator_code SEPARATOR ',') AS operators
FROM production_output
GROUP BY part_id;
```

**대상 (EDB PostgreSQL):**
```sql
SELECT part_id, shift_date, units_produced,
       SUM(units_produced) OVER (PARTITION BY part_id ORDER BY shift_date
                                 ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
           AS running_total,                       -- frame을 명시적으로 지정 (위험 1 참조)
       string_agg(operator_code, ',' ORDER BY operator_code) AS operators
FROM production_output
GROUP BY part_id, shift_date, units_produced;

-- GROUP_CONCAT(DISTINCT ... ORDER BY ... SEPARATOR ',') → string_agg(DISTINCT ...)
SELECT part_id,
       string_agg(DISTINCT operator_code, ',' ORDER BY operator_code) AS operators
FROM production_output
GROUP BY part_id;
```

**적용된 변환**:
| 변경 사항 | 규칙 | Confidence |
|-----------|------|------------|
| `STRING_AGG WITHIN GROUP(ORDER BY)` → `string_agg(ORDER BY)` | Dialect rule | 0.9 — `ORDER BY` 위치 이동 |
| `GROUP_CONCAT(x SEP s)` → `string_agg(x,s ORDER BY y)` | Dialect rule | 0.85 — `GROUP_CONCAT` 1024B 절단 |
| `OVER(ORDER BY)`의 frame → 명시적 `ROWS/RANGE` 절 추가 | Frame normalization | 0.8 — frame 기본=`RANGE`; peer 행 포함 시 `ROWS`와 결과 상이 |

**숨겨진 위험**:
1. **암묵적 frame 기본값 = `RANGE`, `ROWS`가 아님.** `ORDER BY`가 있고 frame 절이 없으면, MSSQL과 PG 모두 `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`를 기본값으로 사용한다. 이는 *동일한 ORDER BY 값을 가진 peer 행 전체*를 현재 행의 합계에 포함시킨다. `shift_date` 중복값이 있는 경우 `RANGE`와 `ROWS`의 누적 합계가 달라진다. 작성자의 의도(`ROWS` vs `RANGE`)가 코드에서 드러나지 않으므로 frame을 명시적으로 지정하는 것이 필수이며, 반드시 플래그로 표시해야 한다.
2. **`GROUP_CONCAT` 묵시적 절단.** MySQL은 연결 결과를 `group_concat_max_len`(기본 1024바이트)에서 자동으로 절단하지만, `string_agg`는 상한이 없다. 변환 후 쿼리가 원본보다 *더 긴* 문자열을 반환할 수 있어 다운스트림 파싱이나 컬럼 크기에 영향을 줄 수 있다.
3. **`STRING_AGG` 구분자와 NULL.** MSSQL `STRING_AGG`는 NULL을 무시하고, `GROUP_CONCAT`도 NULL을 무시하며, `string_agg`도 NULL을 건너뛴다 — 대체로 일치하지만, `WITHIN GROUP` 대 인라인 `ORDER BY`의 위치가 잘못 이동되면 쿼리가 오류를 일으키는 구문 함정이 된다.

*제조업 맥락: 생산 보고서의 누적 합계 및 부품별 작업자/로트 연결.*

#### Pattern 7 — 임시 테이블과 테이블 변수 (ETL 스테이징)

**소스 (MSSQL — `#temp`, `##global`, `@table_variable`):**
```sql
-- 세션/연결 범위의 로컬 임시 테이블
SELECT part_id, SUM(received_qty) AS qty
INTO #stage_receipts
FROM raw_receipts
GROUP BY part_id;

-- 글로벌 임시 테이블 (모든 세션에 표시)
CREATE TABLE ##nightly_batch_status (batch_id INT, status VARCHAR(20));

-- 테이블 변수 (구문 범위, 통계 없음)
DECLARE @line_totals TABLE (line_id INT, total INT);
INSERT INTO @line_totals SELECT line_id, COUNT(*) FROM production_output GROUP BY line_id;
```

**대상 (EDB PostgreSQL):**
```sql
-- #temp → TEMPORARY TABLE (세션 범위; 기본값 ON COMMIT PRESERVE ROWS)
CREATE TEMPORARY TABLE stage_receipts AS
SELECT part_id, SUM(received_qty) AS qty
FROM raw_receipts
GROUP BY part_id;

-- ##global → PG에 동등한 기능 없음; 가장 유사한 방법은 일반/unlogged 테이블 + 수동 생명주기 관리
CREATE UNLOGGED TABLE nightly_batch_status (batch_id INT, status VARCHAR(20));
-- (명시적으로 DROP 해야 하며, 모든 세션에서 보이지만 ##global처럼 자동 정리되지 않음)

-- @table_variable → TEMPORARY TABLE (소규모 집합은 array/CTE 활용 가능)
CREATE TEMPORARY TABLE line_totals (line_id INT, total INT) ON COMMIT DROP;
INSERT INTO line_totals SELECT line_id, COUNT(*) FROM production_output GROUP BY line_id;
```

**적용된 변환**:
| 변경 사항 | 규칙 | Confidence |
|-----------|------|------------|
| MSSQL `#temp` → `CREATE TEMPORARY TABLE` | Dialect rule | 0.8 — 기본 `ON COMMIT PRESERVE ROWS` |
| `@table_variable` → `CREATE TEMP TABLE ON COMMIT DROP` | Temp-table template | 0.6 — **플래그**: 범위·통계·가시성 차이 |
| `##global_temp` → unlogged/regular 테이블 + 수동 drop | — | 0.4 — **PG 동등 기능 없음; 수동 생명주기 필요** |

**숨겨진 위험**:
1. **`##global` 임시 테이블의 PG 동등 기능 없음.** MSSQL 글로벌 임시 테이블은 마지막 참조 세션이 종료될 때 자동으로 삭제되지만, PG에는 세션 간 자동 정리되는 임시 테이블이 없다. 일반/unlogged 테이블로 대체하면 명시적인 DROP/정리 작업을 추가하지 않는 한 잔존한다. **수동 생명주기 관리가 필요하다.**
2. **테이블 변수의 범위와 통계.** `@table_variable`은 구문/배치 범위를 가지며 옵티마이저가 1행으로 가정한다(통계 없음). 이 특성이 *소스*의 쿼리 플랜에 영향을 줄 수 있다. PG 임시 테이블은 세션 범위이며 통계를 수집한다 — 트랜잭션 내부에서 플랜 동작과 결과 가시성도 달라진다. `ON COMMIT DROP` vs `PRESERVE ROWS` 선택은 단순한 스타일 문제가 아닌 의미론적 결정이다.
3. **`ON COMMIT` 기본값 불일치.** PG `CREATE TEMPORARY TABLE` 기본값은 `PRESERVE ROWS`이므로, MSSQL의 배치마다 새로 초기화되는 `#temp`를 기대하는 ETL 단계는 `ON COMMIT DELETE ROWS`/`DROP`을 명시하지 않으면 트랜잭션 간에 이전 행이 누적된다.
4. **MSSQL ETL의 `tempdb` 경합 가정**은 그대로 이전되지 않는다. PG 임시 테이블은 세션의 temp tablespace를 사용하며 성능 특성이 다르다.

*제조업 맥락: 야간 ETL 스테이징 — 현장 입고, 배치 상태 추적, 라인별 집계.*

#### Pattern 8 — PIVOT / UNPIVOT (생산 보고 매트릭스)

**소스 (MSSQL `PIVOT`):**
```sql
SELECT part_number, [Morning], [Afternoon], [Night]
FROM (
    SELECT part_number, shift_code, units_produced
    FROM production_output
) src
PIVOT (
    SUM(units_produced) FOR shift_code IN ([Morning], [Afternoon], [Night])
) pvt;
```

**대상 (EDB PostgreSQL — 옵션 A, `FILTER` 집계 — 이식성 높음):**
```sql
SELECT part_number,
       SUM(units_produced) FILTER (WHERE shift_code = 'Morning')   AS "Morning",
       SUM(units_produced) FILTER (WHERE shift_code = 'Afternoon') AS "Afternoon",
       SUM(units_produced) FILTER (WHERE shift_code = 'Night')     AS "Night"
FROM production_output
GROUP BY part_number;
```

**대상 (EDB PostgreSQL — 옵션 B, `crosstab()` — `tablefunc` 확장 필요):**
```sql
-- 필수 조건: CREATE EXTENSION tablefunc;  (에어갭 환경: contrib 모듈 설치 여부 확인)
SELECT * FROM crosstab(
    'SELECT part_number, shift_code, SUM(units_produced)
     FROM production_output GROUP BY part_number, shift_code ORDER BY 1,2',
    'SELECT unnest(ARRAY[''Morning'',''Afternoon'',''Night''])'
) AS ct(part_number TEXT, "Morning" INT, "Afternoon" INT, "Night" INT);
```

**적용된 변환**:
| 변경 사항 | 규칙 | Confidence |
|-----------|------|------------|
| `PIVOT (agg FOR col IN (...))` → `FILTER (WHERE col = v)` | Pivot rewrite (FILTER) | 0.6 — pivot 값 목록이 정적/알려진 상태여야 함 |
| MSSQL `PIVOT` → `crosstab()` | Pivot rewrite (crosstab) | 0.5 — `tablefunc` 확장 필요 + 고정 컬럼 목록; 에어갭 주의 |
| MSSQL `UNPIVOT` → `LATERAL (VALUES ...)` / `unnest` | Unpivot rewrite | 0.6 — 플래그: 컬럼 집합을 열거해야 함 |

**숨겨진 위험**:
1. **동적 pivot은 자동 변환 불가.** MSSQL `IN (...)` 컬럼 목록이 동적 SQL(`sp_executesql`)로 구성된 경우, 변환 시점에 `FILTER`나 `crosstab` 모두 컬럼을 열거할 수 없다 — PG는 단일 정적 쿼리에서 가변 컬럼 집합을 반환할 수 없다. **SME 수준의 재설계** 필요 (애플리케이션 측 pivot 또는 2단계 동적 SQL).
2. **`crosstab()` 확장 의존성.** `crosstab`은 `tablefunc` contrib 확장에 포함되어 있으며, 이 확장이 설치되어 있어야 한다. **에어갭** EPAS 배포 환경에서는 실제 제약이 된다(CLAUDE.md 우선순위 #1). `FILTER` 집계 방식이 확장 없이 사용 가능하고 이식성이 높지만, 코드가 장황해진다.
3. **`crosstab` 컬럼 정의 목록.** `crosstab`은 pivot 값과 타입이 정확히 일치하는 명시적 `AS ct(...)` 출력 정의가 필요하다. 불일치는 변환 시점이 아닌 런타임에 오류가 발생한다.
4. **NULL vs 0 의미론.** MSSQL `PIVOT`은 해당 조합이 없을 때 `NULL`을 반환하고, `SUM(...) FILTER`도 `NULL`을 반환한다 — 일치하지만, 0을 가정하는 보고서는 `COALESCE`가 필요하다.

*제조업 맥락: 생산 보고 매트릭스 (부품 × 교대, 라인 × 불량 코드).*

#### Pattern 9 — 내부에 `TOP`/`ORDER BY`가 있는 Common Table Expression (보고서, 순위 스테이징)

**소스 (MSSQL — CTE 본문에 `TOP` + `ORDER BY`가 있는 비재귀 CTE):**
```sql
WITH top_parts AS (
    SELECT TOP 10 part_id, SUM(units_produced) AS total
    FROM production_output
    GROUP BY part_id
    ORDER BY total DESC          -- MSSQL CTE에서는 TOP이 있어 합법적
)
SELECT tp.part_id, tp.total, p.part_number
FROM top_parts tp
JOIN parts p ON p.part_id = tp.part_id;
```

**대상 (EDB PostgreSQL):**
```sql
WITH top_parts AS (
    SELECT part_id, SUM(units_produced) AS total
    FROM production_output
    GROUP BY part_id
    ORDER BY total DESC
    LIMIT 10                      -- TOP 10 → LIMIT 10; LIMIT이 있어야 ORDER BY가 의미를 가짐
)
SELECT tp.part_id, tp.total, p.part_number
FROM top_parts tp
JOIN parts p ON p.part_id = tp.part_id;
```

**적용된 변환**:
| 변경 사항 | 규칙 | Confidence |
|-----------|------|------------|
| CTE 본문의 `TOP n` → `LIMIT n` | Dialect rule | 0.85 |
| `TOP`이 **있는** CTE 내부의 `ORDER BY` → `ORDER BY ... LIMIT n` | Dialect rule | 0.8 |
| `TOP`/`LIMIT` **없는** CTE 내부의 `ORDER BY` → `LIMIT` 추가 또는 제거 | CTE normalization | 0.7 — PG CTE의 단순 `ORDER BY`는 순서 비보장; 의도 손실 주의 |

**숨겨진 위험**:
1. **PG CTE에서 `LIMIT` 없는 `ORDER BY`는 묵시적으로 무의미하다.** MSSQL은 `TOP`/`OFFSET` 없이 CTE 안에 `ORDER BY`를 허용하지 않으므로, 레거시 코드는 항상 이 둘을 함께 사용한다. 그러나 작성자가 단순 `ORDER BY`를 작성한 경우(예: 뷰가 CTE에 인라인된 경우), PG는 이를 허용하면서도 **순서를 보장하지 않는다** — 외부 쿼리가 자유롭게 재정렬할 수 있다. 작성자의 정렬 의도가 손실된다. `LIMIT`을 추가하거나(진정한 top-N으로 만들기), 정렬을 외부 쿼리로 이동시켜야 한다.
2. **`TOP` 동점 처리.** MSSQL `TOP n`은 `WITH TIES` 없이 동점을 임의로 처리하며, `LIMIT n`도 마찬가지다. 그러나 소스에서 `TOP n WITH TIES`를 사용했다면, PG에서는 `LIMIT`이 아닌 `RANK()`/`FETCH FIRST n ROWS WITH TIES`(PG 13+)가 필요하다. 잘못 변환하면 반환 행 수가 달라진다.
3. **CTE 구체화 차이.** PG는 CTE를 인라인하거나 구체화할 수 있으며(`MATERIALIZED`/`NOT MATERIALIZED`, PG 12+), MSSQL CTE는 항상 인라인된다. 성능이나, volatile 함수를 사용하는 경우 결과도 달라질 수 있다.

*제조업 맥락: 대시보드에 공급되는 top-N 생산 / 순위 스테이징 쿼리.*

**자동화 한계**: 아홉 가지 패턴은 세 계층으로 나뉜다. **자동화 가능 (≥ 0.85, 기계적 처리):** MySQL `ON DUPLICATE KEY UPDATE`(P1), 단일 대상 UPDATE 재작성(P2), 서브쿼리 내 `TOP` 및 `string_agg`/`GROUP_CONCAT` 변환(P5, P6), 공통 `INFORMATION_SCHEMA` 컬럼(P4), `#temp` 테이블(P7), CTE `TOP`→`LIMIT`(P9). **검토 플래그 필요 (~0.5–0.8, 변환 후 사람이 확인):** MSSQL `MERGE` matched/not-matched 분기(P1), `UPDATE ... FROM` 자기 참조(P2), 누락/`ALL` GROUP BY(P3), 상관 DELETE(P5), 암묵적 윈도우 frame(P6), `@table_variable`(P7), `PIVOT`→`FILTER`/`crosstab`(P8), `LIMIT` 없는 CTE `ORDER BY`(P9). **SME 재설계 필요 (< 0.5, PG에 동등 기능 없음):** `MERGE ... WHEN NOT MATCHED BY SOURCE`(P1), MySQL 다중 대상 UPDATE(P2), `sys.*` DMV / MySQL 엔진 카탈로그 컬럼(P4), `##global` temp(P7), 동적 `PIVOT`(P8). 각 패턴의 처리 방침은 §5.5 위험 매트릭스에 통합되어 있으며, 잔존 항목은 R11(§7)로 추적된다.

---

## 4. 기능 격차 분석 (Deliverable 1)

각 행은 아키텍처 §9의 `{source}_to_{target}` / `parse/{source}.rs` 명명 규칙에 따라 **새로 생성할 파일(들)**을 명시한다. 공수 태그: **S** ≤ 0.5 PM, **M** 0.5–1.5 PM, **L** 1.5–3 PM.

| # | 기능 | 현재 상태 | 신규 파일 (핵심) | 유형·공수·신뢰도 |
|---|------|-----------|-----------------|-----------------|
| 1 | **MSSQL 소스 파서** | `parse.rs` 범용; MSSQL 구조 미지원 | `parse/mssql.rs`; `mssql_to_edb.toml` (타입 맵·방언 규칙) | 신규 모듈·L·Med-High |
| 2 | **MySQL 소스 파서** | `parse.rs` 범용; MySQL 소스 파서 없음 (타깃만) | `parse/mysql.rs`; `mysql_to_edb.toml` (타입 맵·방언 규칙) | 신규 모듈·M-L·Med-High |
| 3 | **트리거 지원** | `mimi-core` 트리거 처리 로직 없음 | `trigger.rs`; `NodeKind::Trigger`; `sp_patterns/*.toml` | 신규 모듈+열거형·L·Low-Med |
| 4 | **SP 패턴 셋** | `SpPatternConfig` 코드 내 프리셋만; `sp_patterns/` 없음 | `sp_patterns/mssql.toml` + `mysql.toml`; EPAS SP 템플릿 | 설정+템플릿·M·Low-Med |
| 5 | **셸 SQL 스캐너** | `etl.rs` DB2 커넥션만; CLI/히어독 SQL 추출 없음 | `etl/shell.rs` — sqlcmd/mysql/bcp/히어독 감지+EPAS 변환 | 신규 서브모듈·M-L·Med |
| 6 | **EDB/EPAS 타깃 설정** | EDB 프리셋 없음 (RedShift/PG/Snowflake/MySQL만) | `TargetDdlOptions::edb()`; EPAS `ConnectionConfig` 프리셋 | 신규 프리셋·S-M·High |
| 7 | **내장 SQL 커버리지** | 내장 SQL 추출 없음; `sql.rs`는 독립 SQL만 | `embedded.rs` — Java/C#/PHP SQL 추출+변환+재삽입 | 신규 모듈·M-L·Med |

### 4.1 변경되지 않는 항목

아키텍처 §9에 따라 아래 엔진 모듈은 **구조적 변경 없이** 설정 및 등록을 통해 새 소스를 수용한다. 유일한 예외는 위에 명시한 `NodeKind::Trigger` 열거형 변형 추가뿐이다:

- `sql.rs` (다이얼렉트 번역기) — 런타임에 새 TOML 규칙 셋을 읽음.
- `graph.rs` (마이그레이션 그래프) — 기존 노드 종류(`Table`/`Column`/`View`/`StoredProcedure`/`Metric`/`Report`/`Etl`/`Screen`)는 이미 벤더 중립적이며, 테이블·컬럼·프로시저를 변경 없이 커버한다; 수집·순회·영향 분석·Cypher 내보내기는 수정 없음. **한 가지 추가 예외:** 크로스 오브젝트 콜 그래프(§5.1, §7)에서 트리거를 1급 노드로 표현하기 위해 `NodeKind::Trigger` 열거형 변형 하나를 추가한다 — 이는 §4 행-3의 트리거 모듈에 포함되는 추가적 변경이며 구조적 재작성이 아니다.
- `orchestrate.rs` (파이프라인) — `project.toml`의 플랫폼 이름으로 새 파서/생성기에 디스패치.
- `validate.rs` (테스트 생성기) — 파라미터화된 SQL 출력; `ValidationDialect` 설정으로 EPAS 다이얼렉트 선택.

모든 추가 사항은 기존 레지스트리에 연결되는 신규 파일(파서, 설정, 모듈)이다. 이것이 §9 계약의 설계대로 작동하는 방식이다.

### 4.2 기능 구축 요약

| 구분 | 파일 | 공수 (PM) |
|------|------|-----------|
| 소스 파서 (MSSQL, MySQL) + 설정 4개 | 행 1–2 | 3.0 |
| 트리거 + SP 패턴 + EPAS SP 템플릿 | 행 3–4 | 2.0 |
| 셸 스캐너 + 내장 SQL | 행 5, 7 | 1.5 |
| EDB 타깃 프리셋 | 행 6 | 0.5 |
| **기능 구축 합계** | | **7.0** |

이는 일회성 플랫폼 투자로, 이번 및 향후 MSSQL/MySQL→EDB 프로젝트 전반에 걸쳐 상각된다. 예산의 **Mimi 기능 구축** 항목에 반영된다(§9).

---

## 5. 리스크 범주 — 트리거 및 절차적 복잡도

과거 Mimi 프로젝트 경험을 바탕으로, 다음 두 범주는 이 프로젝트를 통제 가능한 범위에서 임계 경로 문제로 전환시킬 수 있다. 두 범주 모두 현재 규모가 미확정 상태다.

### 5.1 트리거

트리거는 단순한 작업 항목이 아니라 리스크 범주다. 소스와 타깃 간 발화 시맨틱이 다르기 때문이다:

- **MSSQL 트리거는 문장 단위**이며 `inserted`/`deleted` 의사 테이블(집합 기반)을 사용한다. **PostgreSQL/EPAS 트리거는 행 단위 또는 문장 단위**이며 `NEW`/`OLD` 레코드와 별도의 트리거 *함수*를 사용한다. 1:1 단순 변환은 한 문장이 여러 행을 건드릴 때 동작을 묵시적으로 변경한다.
- **MySQL 트리거는 행 단위**(`FOR EACH ROW`, `NEW`/`OLD`)로 PG에 더 가깝지만, `BEFORE`/`AFTER` 순서와 이벤트당 다중 트리거 규칙이 다르다.
- 트리거 본문에는 **비즈니스 규칙의 유일한 정본**이 담겨 있는 경우가 많다(캐스케이드, 감사 기록, 비정규화).

**권고 사항:** 트리거 인벤토리(수량, 발화 모델, 본문 LOC, 트리거 간/SP 간 호출 엣지)는 분석 단계의 첫 번째 산출물이 되어야 한다.

### 5.2 저장 프로시저 절차적 복잡도

| 시나리오 | SP/트리거 프로파일 | AI 기여도 | 영향 |
|----------|--------------------|-----------|------|
| **낮음** | 주로 CRUD, 단순 파라미터 전달, 트리거 소수 | 40–50% 자동화 | 마이그레이션 실행 내에서 통제 가능 |
| **중간** | 커서, `TRY/CATCH`, 테이블 변수, 중간 수준 트리거 로직 | 20–30% 자동화 | 1–3 PM 추가; 전담 SP/트리거 서브팀 필요 |
| **높음** | 동적 SQL/중첩 SP/복잡 트랜잭션/트리거 캐스케이드 | 10–20% 자동화 | **임계 경로.** 3–6 PM 추가; 조기 발견 필요 |

EPAS는 이 부분에서 실질적인 도움을 준다. `EDB-SPL` 호환성이 커뮤니티 PostgreSQL의 순수 PL/pgSQL 대비 Oracle/T-SQL 방식 절차적 코드의 격차를 좁혀 주기 때문이다 — Scope Q1을 조기에 해결해야 하는 또 다른 이유다.

**제조업 프로파일 예상:** BOM 재귀, MRP 네팅, 다단계 원가 계산을 커버하는 SP 약 3,300개를 감안하면 **중간** 복잡도(20–30% 자동화)가 예상된다. 동적 SQL이나 중첩 프로시저가 많으면 높음으로 이동하여 3–5 PM이 추가된다. 커서는 주요 티어 결정 요인이다: 순방향 전용 커서는 자동화 가능 상태를 유지하지만, `SCROLL`/`KEYSET`/`DYNAMIC` 커서는 의미상 불일치를 수반하여 해당 SP를 높음 수준으로 밀어 올린다 — 분류 체계는 §5.4를, 실제 변환 예시는 §3a.7을 참조한다.

### 5.3 내장 SQL — 호스트 코드 파급 효과

내장 SQL(~6,600개 쿼리, 전체의 30%)은 **겉보기에 가장 복잡한** 범주다. Mimi가 SQL을 독립적으로 번역하는 직접 쿼리와 달리, 내장 SQL은 호스트 언어 코드(Java, C#, PHP) 안에 존재한다. 쿼리를 변경하면 감싸고 있는 코드가 여러 계층에서 깨질 수 있다.

#### 5.3.1 쿼리 번역만으로는 불충분한 이유

| 계층 | 변경 내용 | 예시 |
|------|----------|------|
| **SQL 다이얼렉트** | 함수명, 문법, 쿼팅 | `GETDATE()`→`NOW()`; `TOP 10`→`LIMIT 10`; `[col]`→`"col"` |
| **드라이버 / 커넥션** | JDBC URL, 드라이버 클래스, 연결 API | SQLServerDriver→PGDriver; `jdbc:sqlserver://`→`jdbc:edb://` |
| **파라미터 바인딩** | 플레이스홀더 방식, 타입 매핑 | `@param`→`$1`(위치) 또는 이름 기반; `datetime2`→`timestamp` |
| **결과 셋 매핑** | 시스템 함수 컬럼명, 컬럼 순서, 타입 강제 변환 | SCOPE_IDENTITY DECIMAL vs RETURNING id BIGINT; 컬럼명 상이 |
| **오류 처리** | SQL 상태 코드, 예외 클래스, 재시도 로직 | SQLServerException→PSQLException; 데드락 코드 1205→40P01 |
| **트랜잭션 시맨틱** | 암묵적 커밋 동작, 세이브포인트 문법, 격리 수준 기본값 | MSSQL 기본 자동 커밋; PG는 아님. ISOLATION LEVEL 문법 상이 |

#### 5.3.2 버전 격차 요인

호스트 코드 파급 효과의 심각도는 소스와 타깃 DBMS의 **특정 버전 기준 의미적 거리**에 따라 달라진다:

| 격차 범주 | 거리 | 호스트 코드 영향 | 예시 |
|-----------|------|-----------------|------|
| **문법 전용** | 낮음 | 쿼리만 변경, 호스트 코드 유지 | `ISNULL(a,b)` → `COALESCE(a,b)` — 반환 타입 동일, 파라미터 수 동일 |
| **타입 강제 변환** | 중간 | 쿼리 + 결과 매핑 코드 변경 | `BIT`→`BOOLEAN`; `getInt("flag")==1`→`getBoolean("flag")` |
| **API 형태** | 높음 | 쿼리 + 드라이버 + 커넥션 + 바인딩 코드 변경 | `SqlCommand`→`NpgsqlCommand`; 생성자·파라미터·리더 API 변경 |
| **시맨틱** | 매우 높음 | 쿼리 + 호스트 로직 변경 | `@@IDENTITY` 스코프 시맨틱 vs `RETURNING`; 삽입 로직 재구성 가능 |

**구버전 소스는 격차를 확대한다**: MSSQL 2008/2012 코드는 직접적인 PG 대응값이 없는 deprecated 패턴(`datetime2` 대신 `datetime`, `varchar(max)` 대신 `TEXT`/`NTEXT`)을 자주 사용하여 쿼리와 호스트 코드 모두의 현대화가 필요하다.

#### 5.3.3 Mimi가 처리할 수 있는 것과 없는 것

| 범위 | Mimi 처리 | 수동 / SME 필요 |
|------|-----------|----------------|
| 호스트 파일에서 SQL 추출 | 가능 — `embedded.rs` 스캐너가 SQL 문자열 리터럴 추출 | — |
| SQL 다이얼렉트 번역 | 가능 — 직접 쿼리와 동일한 파이프라인 | — |
| 번역된 SQL에 confidence 점수 부여 | 가능 — 낮은 confidence 항목을 검토를 위해 플래그 처리 | — |
| 커넥션 문자열 변환 | 가능 — `ConnectionConfig` 프리셋 (sqlserver→edb) | — |
| 드라이버 클래스 교체 | 부분적 — 패턴 기반 (`s/SQLServerDriver/org.postgresql.Driver/`) | 비표준 패턴은 검토 필요 |
| 파라미터 바인딩 변경 | 불가 | **수동** — `@param` → `$N` 위치 기반 변환은 호스트 코드 재작성 필요 |
| 결과 셋 타입 매핑 | 불가 | **수동** — `getInt`→`getBoolean` 변환은 호스트 로직 수정 |
| 오류 처리 / SQL 상태 코드 | 불가 | **수동** — 예외 클래스 + 코드 변경은 호스트 언어별로 상이 |
| 트랜잭션 시맨틱 변경 | 불가 | **수동 / SME** — 암묵적 커밋, 격리 수준, 세이브포인트 차이 |

**결론**: Mimi는 SQL 추출 및 번역(내장 작업의 약 60-70%)을 자동화하지만, 그 주변 호스트 코드 적응은 수동이다. 약 6,600개의 내장 쿼리 중 **30-40%는 쿼리 자체 외에 호스트 코드 변경이 필요**할 것으로 추정되며, 이는 개발자 검토가 필요한 **약 2,000-2,600개의 접점**에 해당한다.

#### 5.3.4 완화 전략

1. **Phase A 프로파일링**: 내장 SQL을 호스트 언어 및 격차 범주(문법 전용 vs 타입 강제 변환 vs API 형태 vs 시맨틱)로 분류. 이를 통해 확약 전에 수동 작업 규모를 확정한다.
2. **프레임워크 감지**: 호스트 코드가 ORM(Hibernate, Entity Framework, MyBatis)을 사용한다면 마이그레이션 표면이 극적으로 줄어든다 — ORM이 드라이버/바인딩/매핑을 처리하기 때문이다. 순수 JDBC/ADO.NET이라면 전체 표면에 해당한다.
3. **계층적 접근**: Mimi가 SQL을 추출하고 번역하면서 호스트 파일별 **변경 매니페스트**를 출력한다. 매니페스트에는 원본 쿼리, 번역된 쿼리, confidence, 플래그 처리된 호스트 코드 영향(커넥션, 바인딩, 결과 타입)이 포함된다. 개발자는 raw diff가 아닌 매니페스트를 검토한다.
4. **버전 인식 규칙**: 소스 DBMS 버전을 `project.toml` 설정에 추가하여 다이얼렉트 규칙이 버전별 deprecated 패턴을 고려하도록 한다(예: MSSQL 2008 `TEXT` → PG `text`에 인코딩 문제 가능성 플래그 포함).

**권고 사항**: Scope Q2는 단순히 "어떤 호스트 언어를 사용하는가"뿐만 아니라 (a) ORM vs 순수 드라이버 사용 여부, (b) 소스 DBMS 버전, (c) 격차 프로파일링을 위한 내장 SQL 호스트 파일 샘플 50-100개를 포함해야 한다. 이를 통해 내장 SQL이 통제 가능한 서브팀 과제인지 임계 경로인지를 판단할 수 있다.

### 5.4 커서 및 동적 커서

커서는 저장 프로시저가 낮음 티어(§5.2)를 벗어나는 가장 흔한 원인이다. T-SQL에서 선언된 **커서 *타입***에 따라 동작이 달라지는 명시적 행 단위 구조이며, PostgreSQL/EPAS에는 타입별 직접 대응물이 없다. 실제 변환 예시는 §3a.7에 있다. 이 절은 리스크 분류 체계다. 선호하는 타깃은 거의 항상 **집합 기반 재작성**(커서 제거) 또는 **`FOR ... IN` 루프**이며, 행 단위 계약이 실제로 필요한 경우(위치 기반 업데이트, 호출자에게 커서 스트리밍)에만 명시적 PG `refcursor`를 사용한다.

| T-SQL 커서 유형 | 시맨틱 | PG/EPAS 변환 타깃 | Confidence / 리스크 |
|----------------|--------|-------------------|---------------------|
| **`FAST_FORWARD`** (및 기본 순방향 읽기 전용) | 순방향 전용, 읽기 전용, 단일 패스 | **집합 반환 함수 / `FOR ... IN` 루프** — 가능한 경우 커서 완전 제거 | **0.85** — 충실한 변환; 쉬운 케이스 (§3a.7) |
| **`SCROLL`** | 절대/상대 탐색 (`FETCH FIRST/LAST/ABSOLUTE n/RELATIVE n/PRIOR`) | **직접 대응 없음.** 스크롤 가능 refcursor 또는 앱 측 버퍼링 재설계 | **0.4–0.5** — 번역이 아닌 재설계 |
| **`KEYSET`** | 멤버십(키 셋)이 **`OPEN` 시점에 고정**; 비키 컬럼 변경은 보이지만 삽입은 보이지 않음 | **대응 없음.** PG는 스냅샷 방식; 키셋 모델 없음. **재설계 필요** | **< 0.4** — 시맨틱 불일치, SME 재설계 |
| **`DYNAMIC`** | 열린 상태에서 다른 트랜잭션의 **실시간** 삽입/수정/삭제를 반영 | **대응 없음.** PG는 무감응 스냅샷; 실시간 변경 미반영. **SME 재설계** | **< 0.4** — SME 플래그, 동작 재설계 |

**MySQL 커서**는 더 단순하다: 읽기 전용, 순방향 전용, 비감응형이며, SP 본문 안에 `DECLARE ... CURSOR` + `NOT FOUND` 핸들러로 선언된다. 동일한 PG `FOR ... IN` 루프(또는 집합 기반 재작성)에 **~0.85** confidence로 매핑된다 — T-SQL `FAST_FORWARD`와 비슷한 수준이다.

**자동화 상한선**: 순방향 전용 커서(T-SQL `FAST_FORWARD`, 기본값, 모든 MySQL 커서)는 ~0.85 수준에서 기계적으로 번역된다. `SCROLL`은 명시적 스크롤 가능 `refcursor` 또는 앱 측 버퍼링이 필요하다(0.4–0.5). `KEYSET`과 `DYNAMIC`은 **동작 등가물이 없으며** SME 재설계 플래그가 필요하다(< 0.4). 순방향 전용이 아닌 커서는 해당 SP를 §5.2의 **중간 또는 높음** 티어로 밀어 올리며 Phase A에서 그에 맞게 규모가 산정된다. Phase A는 모든 커서를 타입별로 분류해야 한다 — 행 수가 아니라 타입이 공수를 결정한다. 실제 예시와 위치 기반 업데이트(`WHERE CURRENT OF`) 케이스는 §3a.7에 있다.

### 5.5 비표준 SQL 복잡도

절차적 코드(SP, 트리거, 커서) 외에 세 번째 복잡도 요인은 **비표준 SQL 확장** — §3a.9에서 다룬 아홉 가지 패턴이다. 이들은 절차적 코드가 아니라 일반 쿼리, ETL 스테이징, 리포팅에 나타나기 때문에 과소평가하기 쉽다. 일부는 기계적으로 변환되지만, 일부는 **PostgreSQL 대응 없이 재설계가 불가피**하다. 아래 매트릭스는 패턴별 처리 방침을 정의하여 Phase A가 규모를 산정하고 Phase C에서 자동/플래그/SME 라우팅에 활용할 수 있도록 한다. 각 행은 §3a.9의 실제 예시와 연결된다.

| 패턴 (→ §3a.9) | 소스 | 자동화 가능? | Confidence 범위 | 처리 방침 |
|----------------|------|-------------|-----------------|-----------|
| **P1 MERGE — matched / not-matched-by-target** (재고 upsert) | MSSQL | 부분적 | 0.6 | **플래그 검토** — `INSERT ... ON CONFLICT`로 분해; 충돌 타깃 추론 |
| **P1 UPSERT** `ON DUPLICATE KEY UPDATE` | MySQL | 가능 | 0.9 | **자동** — 깔끔한 `ON CONFLICT DO UPDATE` |
| **P1 MERGE — `WHEN NOT MATCHED BY SOURCE`** | MSSQL | 불가 | 0.45 | **SME 재설계** — `ON CONFLICT` 유사 없음; 별도 `DELETE`/`UPDATE` |
| **P2 다중 테이블 UPDATE — 단일 타깃** (BOM 원가) | MSSQL + MySQL | 가능 | 0.8 | **플래그 검토** — `FROM`에서 타깃 자기 참조 제거 |
| **P2 다중 타깃 UPDATE** (한 문장에서 두 테이블) | MySQL | 불가 | 0.55 | **SME 재설계** — N개 문장으로 분리; 원자성 변경 |
| **P3 Bare GROUP BY / `GROUP BY ALL`** (생산 리포팅) | MySQL + MSSQL | 부분적 | 0.5–0.7 | **플래그 검토** — SME가 그룹핑/대표값 의도 확인 |
| **P4 `INFORMATION_SCHEMA` (공통 컬럼)** | MSSQL + MySQL | 가능 | 0.85 | **자동** — 소문자 + 스키마명 재매핑 |
| **P4 `sys.*` DMV / MySQL 엔진 카탈로그** (인트로스펙션) | MSSQL + MySQL | 불가 | 0.3–0.5 | **SME 재설계** — `pg_catalog` OID 재매핑; 일부 개념 부재 |
| **P5 서브쿼리 내 `TOP` / 상관 DELETE** (정리 잡) | MSSQL | 가능 | 0.7–0.9 | **자동/플래그** — `LIMIT` / `DELETE ... USING`; `EXISTS` 부작용 플래그 |
| **P6 윈도우 함수 — `STRING_AGG`/`GROUP_CONCAT`/`string_agg`** | MSSQL + MySQL | 가능 | 0.85 | **자동** — 번역; 잘림 + 프레임 주의 사항 플래그 |
| **P6 암묵적 윈도우 프레임 (`ROWS` vs `RANGE`)** | MSSQL + MySQL | 부분적 | 0.8 | **플래그 검토** — 프레임 명시화; 동점 처리 동작 확인 |
| **P7 `#temp` 테이블** (ETL 스테이징) | MSSQL | 가능 | 0.8 | **자동** — `TEMPORARY TABLE` + `ON COMMIT` 선택 |
| **P7 `@table_variable`** | MSSQL | 부분적 | 0.6 | **플래그 검토** — 스코프 / 통계 / 가시성 차이 |
| **P7 `##global` 임시 테이블** | MSSQL | 불가 | < 0.5 | **SME 재설계** — PG 대응 없음; 수동 생명주기 관리 |
| **P8 PIVOT/UNPIVOT (정적)** (리포팅 행렬) | MSSQL | 부분적 | 0.5–0.6 | **플래그 검토** — `FILTER` 집계 또는 `crosstab` (확장) |
| **P8 PIVOT (동적 컬럼 목록)** | MSSQL | 불가 | < 0.5 | **SME 재설계** — 가변 컬럼 셋; 앱 측 또는 2단계 처리 |
| **P9 CTE 내 `TOP`/`ORDER BY`** (순위 스테이징) | MSSQL | 가능 | 0.7–0.85 | **자동/플래그** — `LIMIT` 추가; 단순 `ORDER BY` 의도 플래그 |

**규칙 (§5.4와 일관): 패턴 *타입*이 발생 횟수가 아닌 공수를 결정한다.** `ON DUPLICATE KEY UPDATE` upsert 1,000개는 0.9 confidence로 자동 변환되지만, `MERGE ... WHEN NOT MATCHED BY SOURCE` 하나, 다중 타깃 UPDATE, 동적 PIVOT, `sys.*`/엔진 인트로스펙션 스크립트는 SME 재설계가 필요하다. Phase A는 각 비표준 구조를 단순히 세는 것이 아니라 패턴별로 분류하여 위의 처리 방침 컬럼에 따라 라우팅해야 한다.

---

## 6. 프로젝트 계획 및 WBS (Deliverable 2)

6개 단계로 구성된다. 각 단계는 Mimi의 4단계 게이트 프로세스(AI 생성 → 인간 검토 → AI 검증 → 인간 최종 승인)에 매핑되며, 게이트 통과 기반의 증거 있는 산출물을 생성한다.

### 6.1 Phase A — 분석

**작업 패키지**
- A1 — 소스 추출 및 인벤토리: DDL 내보내기(양쪽 소스), SP/트리거 카탈로그, 내장 SQL 호스트 파일 인벤토리, 호출 방식 분류를 포함한 셸 스크립트 인벤토리.
- A2 — 코퍼스 프로파일링: 22,000개 이상의 쿼리를 복잡도 티어별로 분류; SP/트리거 리스크 규모 산정(§5); 파서 튜닝을 위한 샘플 코퍼스 생성.

**산출물:** 소스 인벤토리 보고서; 복잡도 분포; 트리거 및 SP에 대한 규모 산정된 리스크 레지스터 항목.
**완료 기준:** 모든 아티팩트 클래스에 수량이 확정되었거나(또는 "미확정 + 발견 계획"으로 문서화); §4 파서 개발을 위한 샘플 코퍼스 확보; Scope Q1–Q5 답변 완료 또는 에스컬레이션.

### 6.2 Phase B — 계획

**작업 패키지**
- B1 — 기능 구축 계획: §4의 격차 항목을 Mimi 작업 계획으로 확정(파서, 설정, 트리거/셸/내장 모듈, EDB 프리셋); 각 항목에 레포 워크플로에 따른 작업 번호(`T#`) 부여.
- B2 — 마이그레이션 시퀀싱 및 환경 계획: 웨이브 계획 (DDL → 쿼리 → SP → 트리거 → 셸/내장), 검증 전략, 환경 토폴로지(§8), 전환 및 롤백 개요.

**산출물:** 승인된 기능 구축 백로그; 웨이브/시퀀싱 계획; 환경 및 접근 계획.
**완료 기준:** §4 추가 항목이 추정되고 일정에 배치됨; 소스 읽기 전용 접근 확인; 개발용 EDB 타깃 프로비저닝 완료.

### 6.3 Phase C — 마이그레이션 실행

**작업 패키지**
- C1 — 스키마 및 DDL: 신규 파서 + 타입 맵을 통해 양쪽 소스의 모든 테이블을 EPAS DDL로 일괄 변환.
- C2 — 쿼리 및 내장 SQL: 22,000개 이상의 쿼리와 내장 SQL을 신규 다이얼렉트 규칙 셋 + 내장 추출기를 통해 번역.
- C3 — 프로시저 및 트리거: SP와 트리거를 EPAS(`EDB-SPL`/PL/pgSQL)로 변환; 낮은 confidence 항목은 SME 검토(Gate 2)로 대기.
- C4 — 셸 스크립트: 셸 스캐너를 통해 추출된 SQL과 커넥션 문자열을 재작성하고 변환된 스크립트를 검토 큐로 출력.
- C5 — 내장 SQL 호스트 코드 적응: 번역된 내장 SQL 주변의 호스트 코드 접점 해소(§5.3.3 / §10.1에서 규모 산정된 약 2,000–2,600개 접점). **드라이버 교체**, **파라미터 바인딩 재작성** (`@param` → `$N`/이름 기반), **결과 셋 타입 매핑** (반환 타입 변경 시 `getInt` → `getBoolean`/`getDouble`), **오류 처리 변경** (예외 클래스 + SQL 상태 코드 재매핑) 포함. §5.3.4의 호스트 파일별 **변경 매니페스트**를 기반으로 수동 또는 Cucu 기반(§10.2)으로 진행. 범위는 ORM vs 순수 드라이버 사용 여부에 따라 조건부(Scope Q2, §5.3).

**산출물:** 변환된 DDL, 쿼리, SP, 트리거, 셸 스크립트 — 각각 confidence 점수 및 감사 기록 포함; 내장 SQL 접점별 검토/해소 상태가 포함된 **C5 호스트 코드 변경 매니페스트**.
**완료 기준:** 모든 아티팩트에 변환 결과 및 confidence 확보; 0.6 미만 항목 전체 수동 변환 플래그 처리; **모든 C5 호스트 코드 접점 해소 또는 명시적 이월, 변경 매니페스트 검토 완료**; 웨이브별 Gate 1 + Gate 2 완료.

### 6.4 Phase D — 단위 테스트

**작업 패키지**
- D1 — 아티팩트별 검증 생성: Mimi `validate`가 변환된 테이블별 행 수/체크섬/샘플 테스트와 SP/트리거별 동등성 하네스를 출력.
- D2 — 단위 실행 및 트리아지: 개발용 EDB에서 단위 검증 실행; 불일치를 분류(반올림 vs 로직 vs 범위)하여 담당자에게 라우팅.

**산출물:** 단위 테스트 스위트; 아티팩트별 합격/불합격 및 불일치 분류.
**완료 기준:** 변환된 모든 아티팩트에 최소 1회 실행된 검증 확보(Gate 3); 단위 합격률이 합의된 기준치 충족; 미분류 불일치 없음.

### 6.5 Phase E — 통합 테스트

**작업 패키지**
- E1 — 크로스 아티팩트 플로: 테스트 EDB에서 SP→트리거→테이블 체인과 셸→SQL 파이프라인을 엔드투엔드로 실행; 참조 무결성 및 부작용 동작 검증.
- E2 — 영향 기반 커버리지: Mimi의 마이그레이션 그래프(`graph impact`)를 사용하여 모든 의존성 엣지가 실행됨을 보장; 매핑되지 않은 소스가 남지 않도록 확인.

**산출물:** 통합 테스트 결과; 영향 커버리지 보고서; 업데이트된 불일치 로그.
**완료 기준:** 모든 핵심 의존성 체인 통과; 인스코프 오브젝트에 대해 `graph unmapped`가 빈 결과 반환; 성능이 합의된 기준 내에 있음.

### 6.6 Phase F — UAT

**작업 패키지**
- F1 — 비즈니스 검증: SME가 실제 비즈니스 쿼리를 소스 vs EPAS 대상으로 실행; 행 수준 의미 동등성 비교.
- F2 — 승인 및 전환 준비: 아티팩트별 검증 증거 수집; 런북 및 롤백 절차 확정.

**산출물:** 증거 포함 UAT 보고서; 워크스트림별 서명된 수락; 전환 + 롤백 런북.
**완료 기준:** 증거 첨부된 비즈니스 오너 서명(Gate 4); 모든 마이그레이션 단계에 대한 문서화된 롤백; go/no-go 결정 기록.

### 6.7 압축 변형 — 6개월 일정 (시나리오 D)

동일한 6단계(A–F)를 직렬 인간 검토 대신 **일괄 AI 실행** 방식으로 진행하면 **6개월 일정**으로 압축할 수 있다. 이는 예산 시나리오 D(§10.4.1, 약 24 PM, 3–5 FTE)의 기반이 되는 일정이다. 단계 순서는 동일하며 템포만 압축된다.

| 월 | 단계 | 활동 | 게이팅 제약 |
|----|------|------|------------|
| **M1** | A (분석) + B (계획) | Mimi가 수일 내에 전체 코퍼스를 스캔; 복잡도 분류, SP/트리거 리스크 규모 산정, 웨이브 계획 확정 | **Scope Q 해소 (Q1–Q5)** — 추출 작업이 아닌 고객 답변 속도에 따라 진행 |
| **M2** | C1–C2 (변환) | DDL + 약 11,000개 직접 쿼리를 **일괄** 변환 | 배치 실행은 수 시간 내 완료; 높은 confidence 항목은 감사 증거와 함께 수락 |
| **M3** | C3 (변환) | **Cucu 병렬** 기반 변경 오더로 SP + 트리거 재작성 | SP 복잡도가 중간 이하여야 함; 0.6 미만 항목은 SME로 라우팅 |
| **M4** | C4–C5 (변환) | 내장 SQL + 셸 스크립트 + 호스트 코드 접점 | ORM vs 순수 드라이버 프로파일(Scope Q2)이 호스트 코드 작업 규모를 결정 |
| **M5** | D + E (테스트) | Mimi가 검증 SQL 생성; 팀이 단위 및 통합 테스트를 **실행 + 트리아지** | 변환이 아닌 검증 처리량(인간 페이스)이 하한선을 결정 |
| **M6** | F (테스트 / UAT) | 비즈니스 검증, 의미 동등성 서명, 전환 + 롤백 런북 | 비즈니스 오너 서명(Gate 4) |

**합계:** 분석 1개월 + 변환 3개월(M2–M4) + 테스트 2개월(M5–M6) = **6개월**.

**적용 조건:** 이 압축 변형은 **모든** 시나리오 D 전제 조건(§10.4.1)이 충족된 경우에만 가능하다 — 시작 전 Mimi 기능 사전 구축/진행 중, M1 이전 EDB 환경 프로비저닝, 고객의 신속한 Scope Q 해소 확약, **SP 복잡도 중간 이하** 필요. 전제 조건 중 하나라도 충족되지 않으면(가장 흔한 경우는 높은 복잡도 SP), 표준 **10–12개월 계획(시나리오 C)**이 적용된다.

---

## 7. 리스크

| # | 리스크 | 발생 가능성 | 영향 | 완화 방안 |
|---|--------|------------|------|-----------|
| R1 | 트리거 수량/복잡도가 예상보다 높음; 발화 시맨틱 불일치로 데이터가 묵시적으로 오염됨 | 중간 | 높음 | Phase A에서 트리거 인벤토리; 문장/행 단위 분류; Phase D 동등성 테스트 |
| R2 | SP의 높은 절차적 복잡도(동적 SQL, 커서, 중첩 호출)가 임계 경로화 | 중간 | 높음 | Phase A 규모 산정; SP 전담팀; EPAS EDB-SPL 활용(Q1 후); 예산 반영 |
| R3 | EDB 플레이버가 EPAS가 아닌 커뮤니티 PG — 순수 PL/pgSQL 재작성 강제 | 중간 | 높음 | 계획 전 Scope Q1 해소; 답변에 따라 SP/트리거 전략 분기; 추정 범위에 반영 |
| R4 | 내장 SQL이 다수 호스트 언어에 분산 — 스캐너 범위 확대 | 중간 | 중간 | Phase A에서 Scope Q2 수행; 상위 1–2개 호스트 언어 우선; 언어별 추출기는 점진적으로 추가 |
| R4a | **내장 SQL 호스트 코드 파급** — 드라이버·바인딩·결과 매핑·오류 처리 변경(§5.3) | **높음** | **높음** | Phase A: ORM vs 순수드라이버 프로파일; ORM→50-70% 감소; 순수 JDBC→2,600접점 |
| R4b | **소스 버전 격차** — MSSQL 2008/2012 deprecated 타입; 현대화 필요 | 중간 | 중간-높음 | Q2: 소스 버전 파악; 버전 인식 다이얼렉트 규칙; Phase A에서 deprecated 타입 플래그 |
| R5 | 셸 스크립트가 이질적인 SQL 호출 방식 / 난독화된 히어독을 사용 | 중간 | 중간 | Q3 프로파일링; sqlcmd/mysql/isql/bcp/히어독 커버; 특이 케이스 수동 큐 |
| R6 | 두 개의 소스 다이얼렉트로 인해 파서/테스트 표면이 두 배로 증가; 크로스 다이얼렉트 엣지 케이스 발생 | 중간 | 중간 | 독립 parse/mssql.rs + parse/mysql.rs; 설정·테스트 코퍼스 분리 |
| R7 | MSSQL+MySQL을 하나의 EDB 인스턴스로 통합 시 스키마/이름 충돌 | 낮음-중간 | 중간 | Q5 해소; EDB 스키마 한정 프리셋; 마이그레이션 그래프 충돌 검사 |
| R8 | 에어갭 환경으로 인해 복잡한 SP에 대한 LLM 지원 제한 | 낮음 | 중간 | 결정론적 파이프라인 (네트워크 불필요); LLM은 온프레미스(Ollama/vLLM); 변환은 LLM 비의존 |
| R9 | **커서 시맨틱 불일치** — SCROLL/KEYSET/DYNAMIC 커서 PG 대응 없음(§5.4) | 중간 | 중간-높음 | Phase A 커서 분류; 집합 선호; KEYSET/DYNAMIC → SME 재설계; Phase D 테스트 |
| R11 | **비표준 SQL 확장** — MERGE/PIVOT/sys.*/테이블 변수 등 PG 대응 없음(§3a.9) | 중간 | 중간-높음 | §5.5 패턴별 분류; 고신뢰도 자동; MERGE/PIVOT/sys.* → SME; Phase D 테스트 |

*(R10은 의도적으로 비어 있음 — 리스크 레지스터는 R9에서 R11로 건너뛴다. 해당 항목이 원래 순서에서 이 식별자로 추가되었으며, 기존 R 번호는 소급하여 재번호 매기지 않는다.)*

---

## 8. 사전 요건

1. **두 소스의 DDL 내보내기** — MSSQL과 MySQL 각각의 전체 스키마 덤프.
2. **SP + 트리거 목록** — 개수, 본문 LOC, dynamic SQL/커서 사용 여부, 발화 모델, 객체 간 호출 그래프 (또는 Phase A에서 작성하겠다는 확약).
3. **셸 스크립트 목록** — 파일 목록, 셸 종류, 스크립트별 SQL 호출 방식 (범위 Q3).
4. **임베디드 SQL 호스트 파일 목록** — 호스트 언어 종류 및 대략적인 파일 수 (범위 Q2).
5. **EDB 버전/호환성 결정** — EPAS vs 커뮤니티 PG, Oracle 호환 레이어 활성화 여부 (범위 Q1).
6. **샘플 코퍼스** — 파서 튜닝 및 파일럿 검증을 위한 각 소스별 대표 슬라이스 (테이블, 쿼리, SP 1개 이상, 트리거 1개 이상, 셸 스크립트 1개 이상).
7. **소스 읽기 전용 접근** — 추출 및 검증 쿼리만 허용; **소스에 DDL/DML 실행 불가** (Mimi 하드 원칙).
8. **대상 EDB 환경** — dev/test/UAT 인스턴스 프로비저닝 완료 (§8 환경 참조).

---

## 9. 운영 계획 (납품물 3)

### 9.1 팀 구성

| 역할 | 인원 | 책임 |
|------|-------|------|
| 마이그레이션 엔지니어 (Rust) | 1–2 | §4 기능 추가 구현 (파서, 설정, 트리거/셸/임베디드 모듈, EDB 프리셋); Mimi 파이프라인 실행 |
| T-SQL + MySQL 전문가 (SME) | 1 | SP/트리거 변환의 업무 정합성 검증 (Gate 2); 방언 엣지 케이스 해결 |
| EDB / PostgreSQL DBA | 1 | EPAS 환경 구성, 대상 DDL 검토, 성능 튜닝, EPAS 호환성 결정 |
| QA / 검증 엔지니어 | 1 | 검증 하네스 실행 총괄 (Gate 3), 불일치 트리아지, 통합·UAT 조율 |
| PM | 1 | 워크플로 게이트 (`P#`/`T#`), 웨이브 순서 조율, 리스크 검토, 서명 조율 |
| 호스트 언어 개발자 *(범위 Q2 조건부)* | **raw driver이면 1–2; ORM이면 0** | 호스트 코드 적응 (§5.3); raw driver → ~2,600 접점; ORM → 50-70% 감소 |

### 9.2 도구

- **Mimi** — 마이그레이션 엔진 (결정론적 파이프라인, 신뢰도 점수, 감사 추적, 마이그레이션 그래프). SQL 변환, 타입 매핑, 검증 생성 담당. 다운스트림 도구를 위한 변경 매니페스트 생성.
- **Cucu** *(시나리오 C)* — 거버넌스 기반 멀티 에이전트 코드 수정 플랫폼. Mimi의 변경 매니페스트를 입력으로 받아 프로그램 수준 작업을 처리함: 업무 로직 인식 SP 재작성, 호스트 코드 적응 (드라이버, 바인딩, 결과 매핑), 트리거 발화 모델 변환. plan→execute→review 루프로 승인 게이트와 함께 동작. 온프레미스 LLM으로 에어갭 환경 지원.
- **§4 신규 추가 항목** — `parse/mssql.rs`, `parse/mysql.rs`, `mssql_to_edb.*` / `mysql_to_edb.*` 설정, `trigger.rs`, `etl/shell.rs`, `embedded.rs`, `TargetDdlOptions::edb()`.
- **EDB 대상** — 변환 대상 및 검증 실행을 위한 EPAS 인스턴스.
- **검증 하네스** — EDB에 대해 실행하는 Mimi `validate` 출력 (행 수/체크섬/샘플/동등성).
- **에어갭 LLM** — Mimi (LLM 지원 SP 분석)와 Cucu (플래너/실행자/리뷰어 페르소나) 모두에 사용하는 온프레미스 Ollama/vLLM; 외부 네트워크 의존성 없음.
- **소스 추출 도구** — MSSQL 및 MySQL에서 읽기 전용 DDL/SP/트리거 내보내기.

### 9.3 환경

| 환경 | 용도 | 접근 방식 |
|------|------|----------|
| **Dev** | 기능 구현 + 1차 변환; 단위 검증 | 읽기 전용 소스 스냅샷; 개발용 EDB (쓰기 가능) |
| **Test** | 크로스 아티팩트 흐름 통합 테스트 | 읽기 전용 소스; 변환된 아티팩트가 시드된 테스트용 EDB |
| **UAT** | 업무 검증 및 의미 동등성 확인; 서명 | 읽기 전용 소스; 운영 구조를 반영한 UAT EDB |
| 소스 (읽기 전용) | 추출 + 검증 쿼리만 — **DDL/DML 절대 불가** | 읽기 전용 자격증명 강제 적용 |

---

## 10. 예산 모델 (납품물 4)

공수 단위: **PM**. 아래 표가 기준 산정치(산술 일관성을 위해 셀별 단일 값 사용)이며, 본문에서 ±30% 범위를 설명한다.

### 10.1 아티팩트 유형별 공수 (제조 프로파일)

네 가지 시나리오: (A) 수동, (B) Mimi만, (C) Mimi + Cucu, (D) Mimi + Cucu 압축 (§10.4.1).

**Cucu**는 거버넌스 기반 멀티 에이전트 코드 수정 플랫폼이다. plan→execute→review 루프로 동작한다: 플래너가 각 SP 또는 글루 코드 변경을 단계로 분해하고, 실행자가 코드를 재작성하며, 리뷰어가 동작 동등성을 검증한다 — 모두 승인 게이트로 통제된다. Mimi의 결정론적 파이프라인이 처리하지 못하는 **프로그램 수준** 작업을 담당한다: 업무 로직 인식 SP 재작성과 임베디드 SQL 주변 호스트 코드 적응. Cucu는 온프레미스 LLM으로 에어갭 환경에서 동작한다.

| 아티팩트 유형 | 예상 건수 | (A) 수동 | (B) Mimi만 | (C) Mimi + Cucu | 비고 |
|--------------|---------|---------|-----------|-----------------|------|
| 직접 SQL 쿼리 | ~11,000 | 16 | 5 | 5 | Mimi가 완전 처리 — 기계적 쿼리 변환에 Cucu 불필요 |
| 임베디드 SQL — 쿼리 변환 | ~6,600 | 8 | 3 | 3 | Mimi가 SQL 자체를 추출·변환 |
| 임베디드 SQL — 호스트 코드 적응 | ~2,000–2,600 터치포인트 | 6 | 5 | **2.5** | **Cucu 주도**: 드라이버·바인딩·결과 매핑·오류 처리, 검토 포함 |
| 저장 프로시저 | ~3,300 | 10 | 5 | **3** | **Cucu 주도**: Mimi 신뢰도 플래그 활용, T-SQL→PL/pgSQL 업무 로직 재작성 |
| 트리거 | ~200–500 | 3 | 2 | **1.5** | **Cucu 주도**: 동작 동등성 검토를 포함한 발화 모델 변환 |
| 쿼리 포함 셸 스크립트 | ~1,100 | 3 | 1.5 | 1.5 | 대부분 Mimi 처리 — 복잡한 멀티 도구 스크립트에서만 Cucu가 가치 추가 |

### 10.2 SP와 글루 코드에서 Cucu가 중요한 이유

저장 프로시저와 임베디드 SQL 호스트 코드는 SQL 변환 문제가 아니라 **프로그램 수정** 문제다. BOM 전개 SP에는 재귀 업무 로직, 오류 처리, 트랜잭션 제어, 객체 간 호출이 포함된다. 임베디드 SQL이 있는 Java 파일에는 드라이버 초기화, 파라미터 바인딩, 결과셋 반복, 예외 처리가 있으며 — 데이터베이스가 변경되면 이 모두가 바뀐다.

Mimi의 결정론적 파이프라인은 이러한 아티팩트 *내부의 SQL*을 처리한다. Cucu는 SQL *주변의 프로그램*을 처리한다:

| 관심사 | Mimi | Cucu | 둘 다 필요한 이유 |
|--------|------|------|-----------------|
| SQL 방언 변환 | 예 | 아니오 | Mimi가 `GETDATE()→NOW()`, `TOP→LIMIT` 등을 기계적으로 변환 |
| 업무 로직 이해 | 아니오 | 예 | Cucu 플래너가 SP 본문(BOM/MRP/원가 로직)을 파악해 PL/pgSQL 재작성 계획 수립 |
| 호스트 코드 드라이버/바인딩 변경 | 아니오 | 예 | Cucu 실행자가 setNString/getInt 등 재작성; 리뷰어가 정확성 검증 |
| 오류 처리 적응 | 아니오 | 예 | Cucu가 SQLServerException→PSQLException 재작성 (상태 코드 매핑) |
| 트랜잭션 의미 변경 | 아니오 | 부분적 | Cucu가 적응 계획 수립; 암묵적 커밋·격리 수준 차이는 SME가 검토 |
| 동작 동등성 검토 | 신뢰도 점수 | 거버넌스 검토 | Mimi가 신뢰도 < 0.6 항목을 플래그; Cucu의 리뷰어가 재작성이 업무 계약을 보존하는지 검증 |

**인수인계 방식**: Mimi는 아티팩트별로 **변경 매니페스트** (원본 SQL, 변환된 SQL, 신뢰도, 플래그된 호스트 코드 영향)를 생성한다. Cucu는 이 매니페스트를 플래너의 입력으로 받아 각 플래그 항목을 거버넌스 변경 지시로 분해한다. 실행자가 코드를 작성하고 리뷰어가 검토한다. 낮은 신뢰도 항목은 자동 승인 대신 SME로 라우팅된다.

### 10.3 에어갭 환경에서의 Cucu

Cucu는 세 가지 페르소나 모두에 온프레미스 LLM (Ollama, vLLM)을 사용한다:

| 페르소나 | 역할 | 에어갭 모델 요건 |
|---------|------|----------------|
| **플래너** | SP/글루 코드 변경을 단계로 분해 | 추론 가능 모델 (BOM/MRP 로직에는 70B+ 권장) |
| **실행자** | PL/pgSQL 작성 / 호스트 코드 수정 | 코드 생성 모델 (멀티 파일 변경에는 34B+) |
| **리뷰어** | 동작 동등성 검증 | 추론 가능 모델 (플래너와 동급; 객관성을 위해 독립 인스턴스) |

품질은 모델 역량에 비례한다. 원가 계산 공식, MRP 소요량 계산, 재고 평가를 SP로 구현한 제조 도메인에서는 플래너와 리뷰어에 강력한 추론 모델이 필요하다. 단순 CRUD SP는 소형 모델로도 처리 가능하다. Cucu는 복잡도 티어별로 라우팅한다: Mimi의 신뢰도 점수가 각 항목에 적용할 모델 티어를 결정한다.

### 10.4 통합 예산 — 4개 시나리오

| 항목 | (A) 수동 | (B) Mimi만 | (C) Mimi + Cucu | (D) Mimi + Cucu 압축 |
|------|---------|-----------|-----------------|----------------------|
| Mimi 기능 구축 (§4) | — | 7 | 7 | *전제 조건 — 사전 구축* |
| Cucu 통합 + 프롬프트 튜닝 | — | — | 2 | *전제 조건 — 사전 구축* |
| Phase A — 분석 | 5 | 3 | 3 | 2 |
| Phase B — 계획 | 3 | 2 | 2 | 1 |
| Phase C — 마이그레이션 실행 | 46 | 21.5 | **16** | **11** |
| Phase D — 단위 테스트 | 10 | 5 | 4 | 4 |
| Phase E — 통합 테스트 | 10 | 6 | 5 | 3 |
| Phase F — UAT | 4 | 3 | 3 | 3 |
| **합계** | **78** | **47.5** | **42** | **24** |
| **수동 대비** | — | **-39% (30.5 PM)** | **-46% (36 PM)** | **-69% (54 PM)** |
| **Mimi만 대비** | — | — | **-12% (5.5 PM)** | **-49% (23.5 PM)** |
| **일정** | 14–18개월 | 12–14개월 | 10–12개월 | **6개월** |
| **팀 규모** | 5–6 FTE | 4–5 FTE | 3–4 FTE | **3–5 FTE** |

> **시나리오 D의 24 PM은 순수 마이그레이션 인건비다.** B·C와 달리, Mimi 기능 구축 (7 PM)과 Cucu 통합 (2 PM)은 **프로젝트 착수 전에 이미 구축되어 있거나 진행 중이어야 하는 전제 조건**으로, 24 PM에 포함되지 않는다. 시나리오 D는 해당 전제 조건이 충족된 경우에만 선택 가능하다 (§10.4.1 참조).

**Cucu의 PM 절감 내역** (C vs B):
- 마이그레이션 실행: 21.5 → 16 PM (**-5.5 PM**) — SP 재작성 (5→3), 호스트 코드 적응 (5→2.5), 트리거 (2→1.5)
- 단위 테스트: 5 → 4 PM (**-1 PM**) — Cucu 검토를 거친 SP는 수동 재테스트 필요성 감소
- 통합 테스트: 6 → 5 PM (**-1 PM**) — 거버넌스 검토가 통합 이슈를 조기에 포착

**Cucu 통합 비용** (2 PM, 일회성):
- 제조 SP 패턴 (BOM, MRP, 원가 계산, 재고)에 대한 프롬프트 튜닝
- 변경 매니페스트 → Cucu 플래너 파이프라인 연결
- 복잡도 티어 라우팅 규칙 (신뢰도 임계값 → 모델 티어)
- 온프레미스 LLM으로 에어갭 배포 검증

### 10.4.1 시나리오 D — 압축 일정 (Mimi + Cucu 배치 실행)

시나리오 D는 동일한 6단계 계획을 **배치 AI 실행** 방식으로 수행하여 **6개월, ~24 PM, 3–5 FTE** 규모로 압축한다. 월별 상세 일정은 §6.7에 있다.

**6개월이 가능한 근거:**
- **Mimi는 코퍼스를 수개월이 아닌 수 시간 만에 처리한다.** 22,000건 이상의 쿼리를 단일 배치 실행으로 스캔·변환·신뢰도 채점한다 — 엔지니어 한 명이 쿼리 하나씩 검토하는 수동 변환의 처리량 병목이 존재하지 않는다.
- **낮은 신뢰도의 소수 항목만 사람이 검토한다.** **< 0.6** 점수 항목 — 경험적으로 코퍼스의 **~10–15%** — 이 SME 검토로 라우팅되고, **높은 신뢰도의 대다수는 감사 추적 증거와 함께 배치에서 승인**되어 줄별 재검토가 불필요하다.
- **Cucu가 SP/트리거 재작성을 병렬 처리한다.** 프로그램 수준 작업 (SP 재작성, 호스트 코드 적응, 트리거 발화 모델 변환)이 단일 SP 소팀이 순차 처리하는 백로그가 아닌 코퍼스 전체에 걸친 병렬 거버넌스 변경 지시로 실행된다.
- **전통적인 10–12개월 산정 (시나리오 C)은 순차 인력 검토를 전제한다.** 배치 AI 실행이 그 직렬화를 제거한다. 시나리오 D는 C와 *동일한 범위*를 압축·병렬화된 방식으로 실행한다.

**월별 계획 (총 6개월):**
- **1개월 — 분석.** Mimi가 수일 만에 코퍼스를 스캔한다; 관문 제약은 노동력이 아니라 **범위 질문 해결 (범위 Q1–Q5)**이다. 해당 월의 속도는 고객의 답변 속도에 달려 있다.
- **3개월 — 변환 (배치).**
  - *1개월차:* DDL + ~11,000건의 직접 쿼리 — 배치로 변환.
  - *2개월차:* 저장 프로시저 + 트리거 — Cucu 병렬 거버넌스 변경 지시로 재작성.
  - *3개월차:* 임베디드 SQL + 셸 스크립트 + 호스트 코드 터치포인트.
- **2개월 이상 — 테스트.** Mimi가 검증 SQL을 자동 생성하고, 팀은 **실행, 불일치 트리아지, UAT 진행**에 집중한다. 사람이 속도를 결정하는 마지막 구간이며 — 변환이 아닌 검증 처리량이 하한선을 결정한다.

**시나리오 D의 전제 조건 (모두 충족되어야 함 — 하나라도 미충족 시 표준 10–12개월 계획인 시나리오 C 적용):**
1. **Mimi 기능 구축이 프로젝트 착수 전 완료되었거나 진행 중이어야 한다.** §4의 파서, 설정, 트리거/셸/임베디드 모듈, EDB 프리셋은 6개월 내에 구축되는 것이 아니라 전제 조건이다 (따라서 24 PM에서 제외).
2. **1개월차까지 EDB 환경이 프로비저닝되어야 한다.** 변환 결과물이 배포되고 검증될 dev/test/UAT EPAS 인스턴스가 준비되어 있어야 한다.
3. **고객이 범위 질문에 신속히 답변해야 한다.** 범위 Q1–Q5를 분석 월 내에 완료해야 하며, 답변이 늦어지면 전체 일정이 밀린다.
4. **SP 복잡도가 중간 이하여야 한다.** 높은 복잡도의 SP (heavy dynamic SQL, 깊은 중첩 호출, BOM 연쇄 전개)는 압축 일정으로 안전하게 배치 실행할 수 없어 시나리오 C 일정을 따라야 한다.

### 10.5 시나리오 선택 가이드

| 상황 | 선택 시나리오 |
|------|-------------|
| 예산이 제약이고 팀 가용 인원이 충분한 경우 | **(B) Mimi만** — 48 PM, 검증된 파이프라인, Cucu 의존성 없음 |
| 일정이 제약인 경우 (12개월 미만) | **(C) Mimi + Cucu** — 42 PM, SP/글루 코드 처리량 향상 |
| 에어갭 환경이고 강력한 온프레미스 LLM 보유 (70B+) | **(C) Mimi + Cucu** — Cucu가 로컬 실행되고, 거버넌스 검토가 모델 품질을 보완 |
| 에어갭 환경이고 약한 온프레미스 LLM만 보유 (7B–14B) | **(B) Mimi만** — Cucu 리뷰어 품질이 저하되므로 수동 SP 검토가 더 신뢰성 있음 |
| SP 복잡도가 낮은 것으로 판명된 경우 (대부분 CRUD) | **(B) Mimi만** — 단순 SP에는 Cucu 오버헤드가 정당화되지 않음 |
| SP 복잡도가 높은 것으로 판명된 경우 (dynamic SQL, 중첩 호출, BOM 연쇄) | **(C) Mimi + Cucu** — Cucu 거버넌스 루프로 SP 크리티컬 패스 방지 |
| 일정 ≤6개월 **이고** 전제 조건 모두 충족 (§10.4.1) | **(D) Mimi + Cucu 압축** — ~24 PM, 3–5 FTE, 배치 AI (§10.4.1) |
| 일정 압박이 있으나 §10.4.1 전제 조건 **미충족** (기능 미구축 또는 높은 복잡도 SP) | **(C) Mimi + Cucu** — 10–12개월 계획; 전제 조건 없이 압축은 안전하지 않음 |

### 10.6 가정 및 신뢰도

- **기능 구축 (7 PM)은 B·C 공통** — 일회성 *도구* 개발이며 마이그레이션 인건비가 아니다. 향후 프로젝트에서 상각 가능.
- **Cucu 통합 (2 PM)은 일회성** — 제조 도메인에 대한 프롬프트 튜닝 및 파이프라인 연결. 동일 도메인의 향후 MSSQL/MySQL 프로젝트에서 재사용 가능.
- **마이그레이션 실행만이 Cucu가 실질적 영향을 미치는 항목** — 자동화가 가장 어려운 두 항목 (SP 재작성 + 호스트 코드 적응)을 대상으로 한다. 직접 쿼리, 셸 스크립트, 쿼리 수준 임베디드 SQL은 Mimi만으로도 충분히 처리된다.
- **ORM vs raw driver는 임베디드 SQL의 변동 요인** — ORM 비중이 높으면 B·C 시나리오 모두에서 호스트 코드 적응 항목이 감소한다 (Cucu의 이점도 비례해서 축소).
- **Cucu 품질은 온프레미스 모델 역량에 의존** — 제조 SP에는 70B+ 추론 모델 권장. 약한 모델에서는 Cucu 리뷰어가 미묘한 업무 로직 오류를 놓칠 수 있어 실효 자동화율이 낮아진다. 시나리오 선택 가이드 (§10.5)에 이를 반영했다.
- **신뢰도: 중간**, 시나리오 B는 **±25%**, 시나리오 C는 **±20%** (Cucu의 거버넌스 검토가 SP/글루 코드 항목의 분산을 줄임), 시나리오 D는 **±25%** — 압축 일정 특성상 위험이 인건비 산정이 아닌 §10.4.1 전제 조건에 집중된다. 유료 파일럿을 진행하면 세 시나리오 (B, C, D) 모두 **±5–10%**로 범위가 좁아진다. 낙관/기본/비관 전체 분포는 §10.7에 있다.
- **제외 항목:** 임베디드 SQL 터치포인트를 넘어서는 전면적인 애플리케이션 리팩터링, 데이터 이동/대량 적재 (EDB 도구 담당으로 가정), UAT 서명 이후의 지속 유지보수 (§2.4 참조).

### 10.7 신뢰도 분포 — 낙관 / 기본 / 비관

각 시나리오의 합계는 세 가지 분포를 갖는다. **기본** 열이 §10.4의 기준 산정치이며, **낙관**과 **비관** 열이 그 범위를 한정한다.

| 시나리오 | 낙관 | 기본 | 비관 |
|----------|-----:|-----:|-----:|
| (A) 수동 | 60 PM | **78 PM** | 95 PM |
| (B) Mimi만 | 38 PM | **48 PM** | 60 PM |
| (C) Mimi + Cucu | 33 PM | **42 PM** | 54 PM |
| (D) Mimi + Cucu 압축 | 20 PM | **24 PM** | 30 PM |

> **기본 산정치는 대략 60번째 백분위수에 해당한다** — 낙관 편향이 아닌 비관 편향으로 의도적으로 보수적으로 산정했다. **유료 파일럿**을 통해 실제 코퍼스 대비 유형별 자동화율을 측정하면 각 범위가 재조정된 기본값 기준 **±5–10%**로 좁아진다. (B의 기본값이 여기서 48 PM으로 표시되는 이유는 §10.4 항목별 산술 합계가 47.5 PM이고, 48은 본문 및 신뢰도 범위에서 사용하는 반올림 값이기 때문이다.)

---

## 11. 권고 다음 단계

1. **범위 Q1–Q5 확정** — 특히 EDB 플레이버 (EPAS vs 커뮤니티 PG)를 명확히 해야 SP/트리거 전략이 분기된다.
2. **온프레미스 LLM 역량 평가** — 에어갭 환경이라면 사용 가능한 모델 크기 (7B/14B/34B/70B+) 확인. 이를 통해 시나리오 C (Mimi + Cucu)가 실행 가능한지, 아니면 시나리오 B (Mimi만)가 적합한지 결정된다 (§10.5 참조).
3. **§8 샘플 코퍼스로 유료 파일럿 실행** — 유형별 실제 자동화율을 측정하고 §5 위험 범주의 규모를 확인한다. 시나리오 C라면 Cucu 거버넌스 재작성 시범으로 SP 5–10개를 포함하여 제조 업무 로직에 대한 plan→execute→review 루프를 검증한다.
4. **§4 기능 구축 백로그 승인** — 리포지토리 워크플로에 따라 `P#`/`T#` 이슈를 생성하고 Phase A 디스커버리와 병행하여 파서/설정 개발을 시작한다.

---

> 엔진 설계 및 멀티 소스/타깃 일반화 계약: [`../architecture/MIGRATION_ARCHITECTURE.md`](../architecture/MIGRATION_ARCHITECTURE.md) §9. 도메인 무관 설계 원칙: [`../patterns/LOCALITY_PRINCIPLE.md`](../patterns/LOCALITY_PRINCIPLE.md).

