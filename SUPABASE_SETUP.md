# Supabase 설정 가이드

이 가이드는 LinkedIn Job Scraper와 Supabase를 연동하는 방법을 설명합니다.

## 1. Supabase 프로젝트 생성

1. [Supabase](https://supabase.com)에 접속하여 로그인
2. "New Project" 클릭
3. 프로젝트 이름, 데이터베이스 비밀번호 입력
4. Region 선택 (한국이면 Singapore 추천)
5. "Create new project" 클릭

## 2. 데이터베이스 테이블 생성

Supabase Dashboard → SQL Editor로 이동하여 아래 SQL을 실행하세요:

```sql
-- jobs 테이블 생성
CREATE TABLE jobs (
    id BIGSERIAL PRIMARY KEY,
    job_id TEXT UNIQUE NOT NULL,  -- LinkedIn Job ID (예: "4250207988")
    title TEXT,
    company TEXT,
    location TEXT,
    date TEXT,
    job_url TEXT,
    job_description TEXT,
    applied INTEGER DEFAULT 0,
    hidden INTEGER DEFAULT 0,
    interview INTEGER DEFAULT 0,
    rejected INTEGER DEFAULT 0,
    date_loaded TEXT,
    cover_letter TEXT,
    resume TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- filtered_jobs 테이블 생성
CREATE TABLE filtered_jobs (
    id BIGSERIAL PRIMARY KEY,
    job_id TEXT UNIQUE NOT NULL,  -- LinkedIn Job ID (예: "4250207988")
    title TEXT,
    company TEXT,
    location TEXT,
    date TEXT,
    job_url TEXT,
    job_description TEXT,
    applied INTEGER DEFAULT 0,
    hidden INTEGER DEFAULT 0,
    interview INTEGER DEFAULT 0,
    rejected INTEGER DEFAULT 0,
    date_loaded TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 인덱스 생성 (검색 성능 향상)
CREATE INDEX idx_jobs_job_id ON jobs(job_id);
CREATE INDEX idx_jobs_applied ON jobs(applied);
CREATE INDEX idx_jobs_company ON jobs(company);
CREATE INDEX idx_filtered_jobs_job_id ON filtered_jobs(job_id);
```

## 3. API 키 가져오기

1. Supabase Dashboard → Settings → API로 이동
2. 다음 정보를 복사:
   - **Project URL**: `https://xxxx.supabase.co`
   - **anon public key**: `eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...`

## 4. config.json 설정

`config.json` 파일에 Supabase 정보를 입력하세요:

```json
{
  "supabase_url": "https://your-project.supabase.co",
  "supabase_key": "your-anon-key-here",
  "supabase_enabled": true,

  ... (나머지 설정)
}
```

**중요**:
- `supabase_enabled`를 `true`로 설정해야 Supabase에 저장됩니다
- `false`로 설정하면 Local SQLite만 사용합니다

## 5. 테스트

스크래퍼를 실행하여 테스트:

```bash
python3 main.py
```

성공하면 다음과 같은 메시지가 표시됩니다:
```
✅ Supabase 연결 성공!
☁️  Supabase에 저장 중...
✅ X개의 Job이 Supabase에 추가되었습니다
```

## 6. Row Level Security (RLS) 설정 (선택사항)

보안을 강화하려면 RLS를 설정하세요:

```sql
-- RLS 활성화
ALTER TABLE jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE filtered_jobs ENABLE ROW LEVEL SECURITY;

-- 모든 사용자가 읽을 수 있도록 허용
CREATE POLICY "Enable read access for all users" ON jobs
    FOR SELECT USING (true);

CREATE POLICY "Enable read access for all users" ON filtered_jobs
    FOR SELECT USING (true);

-- 인증된 사용자만 삽입/업데이트/삭제 가능
CREATE POLICY "Enable insert for authenticated users only" ON jobs
    FOR INSERT WITH CHECK (auth.role() = 'authenticated');

CREATE POLICY "Enable update for authenticated users only" ON jobs
    FOR UPDATE USING (auth.role() = 'authenticated');

CREATE POLICY "Enable delete for authenticated users only" ON jobs
    FOR DELETE USING (auth.role() = 'authenticated');
```

## 7. Supabase 장점

- ✅ **클라우드 백업**: 데이터가 자동으로 백업됩니다
- ✅ **실시간 동기화**: 여러 기기에서 동시 사용 가능
- ✅ **확장성**: 데이터가 많아져도 성능 저하 없음
- ✅ **API 제공**: REST API로 어디서든 접근 가능
- ✅ **무료 플랜**: 500MB 데이터베이스, 1GB 파일 저장소 무료

## 8. 문제 해결

### 연결 실패
```
❌ Supabase 연결 실패
```
- URL과 API 키가 올바른지 확인
- Supabase 프로젝트가 활성 상태인지 확인
- 테이블이 생성되었는지 확인

### 테이블이 없다는 오류
```
Error: relation "jobs" does not exist
```
- SQL Editor에서 테이블 생성 SQL을 실행했는지 확인

### 중복 키 오류
```
Error: duplicate key value violates unique constraint
```
- 정상입니다! 이미 존재하는 Job은 자동으로 건너뜁니다

## 9. Local + Cloud 이중 저장

현재 설정으로:
- ✅ Local SQLite에 저장 (백업용)
- ✅ Supabase에 저장 (클라우드 접근용)
- ✅ 중복 체크로 같은 Job을 두 번 저장하지 않음

언제든지 `supabase_enabled: false`로 설정하면 Local만 사용할 수 있습니다!
