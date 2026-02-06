"""
Supabase Helper Module
Handles all Supabase database operations for job scraper
"""

from supabase import create_client, Client
import pandas as pd
from datetime import datetime
import json

class SupabaseHelper:
    def __init__(self, url: str, key: str):
        """
        Initialize Supabase client

        Args:
            url: Supabase project URL
            key: Supabase anon/service key
        """
        self.client: Client = create_client(url, key)
        self.jobs_table = "jobs"
        self.filtered_jobs_table = "filtered_jobs"

    def test_connection(self):
        """Test if Supabase connection is working"""
        try:
            # Try to query the jobs table
            response = self.client.table(self.jobs_table).select("id").limit(1).execute()
            print("✅ Supabase 연결 성공!")
            return True
        except Exception as e:
            print(f"❌ Supabase 연결 실패: {e}")
            return False

    def job_exists(self, job_id: str, table_name: str = None):
        """
        Check if a job already exists in Supabase by job_id

        Args:
            job_id: The LinkedIn job ID to check (e.g., "4250207988")
            table_name: Table name (default: jobs)

        Returns:
            bool: True if job exists, False otherwise
        """
        if table_name is None:
            table_name = self.jobs_table

        try:
            response = self.client.table(table_name).select("id").eq("job_id", job_id).execute()
            return len(response.data) > 0
        except Exception as e:
            print(f"Error checking if job exists: {e}")
            return False

    def insert_job(self, job: dict, table_name: str = None):
        """
        Insert a single job into Supabase

        Args:
            job: Job dictionary
            table_name: Table name (default: jobs)

        Returns:
            bool: True if successful, False otherwise
        """
        if table_name is None:
            table_name = self.jobs_table

        try:
            # Check if job already exists by job_id
            if 'job_id' in job and self.job_exists(job['job_id'], table_name):
                print(f"Job already exists in Supabase: {job['title']} (ID: {job['job_id']})")
                return False

            # Insert the job
            response = self.client.table(table_name).insert(job).execute()
            print(f"✅ Supabase에 저장: {job['title']} at {job['company']} (ID: {job.get('job_id', 'N/A')})")
            return True
        except Exception as e:
            print(f"❌ Supabase 저장 실패: {e}")
            print(f"   Job: {job.get('title', 'Unknown')} (ID: {job.get('job_id', 'N/A')})")
            return False

    def insert_jobs_batch(self, jobs: list, table_name: str = None):
        """
        Insert multiple jobs into Supabase in batch

        Args:
            jobs: List of job dictionaries
            table_name: Table name (default: jobs)

        Returns:
            int: Number of jobs successfully inserted
        """
        if table_name is None:
            table_name = self.jobs_table

        if not jobs:
            return 0

        # Filter out jobs that already exist (check by job_id)
        new_jobs = []
        for job in jobs:
            if 'job_id' in job and not self.job_exists(job['job_id'], table_name):
                new_jobs.append(job)
            elif 'job_id' not in job:
                # Fallback for jobs without job_id
                new_jobs.append(job)

        if not new_jobs:
            print(f"모든 Job이 이미 Supabase에 존재합니다 (테이블: {table_name})")
            return 0

        try:
            # Insert in batches of 100 (Supabase limit)
            batch_size = 100
            total_inserted = 0

            for i in range(0, len(new_jobs), batch_size):
                batch = new_jobs[i:i + batch_size]
                response = self.client.table(table_name).insert(batch).execute()
                total_inserted += len(batch)
                print(f"✅ Supabase에 {len(batch)}개 Job 저장 완료 (테이블: {table_name})")

            return total_inserted
        except Exception as e:
            print(f"❌ Supabase 배치 저장 실패: {e}")
            return 0

    def update_job_status(self, job_id: int, status_field: str, value: int = 1):
        """
        Update job status (applied, rejected, interview, hidden)

        Args:
            job_id: Job ID
            status_field: Field name (applied, rejected, interview, hidden)
            value: Value to set (default: 1)

        Returns:
            bool: True if successful, False otherwise
        """
        try:
            response = self.client.table(self.jobs_table).update({
                status_field: value
            }).eq("id", job_id).execute()
            print(f"✅ Supabase 상태 업데이트: Job ID {job_id}, {status_field}={value}")
            return True
        except Exception as e:
            print(f"❌ Supabase 상태 업데이트 실패: {e}")
            return False

    def get_jobs_count(self, table_name: str = None):
        """
        Get total number of jobs in Supabase

        Args:
            table_name: Table name (default: jobs)

        Returns:
            int: Number of jobs
        """
        if table_name is None:
            table_name = self.jobs_table

        try:
            response = self.client.table(table_name).select("id", count="exact").execute()
            return response.count
        except Exception as e:
            print(f"Error getting jobs count: {e}")
            return 0

    def sync_from_dataframe(self, df: pd.DataFrame, table_name: str = None):
        """
        Sync jobs from pandas DataFrame to Supabase

        Args:
            df: Pandas DataFrame with job data
            table_name: Table name (default: jobs)

        Returns:
            int: Number of jobs inserted
        """
        if table_name is None:
            table_name = self.jobs_table

        # Convert DataFrame to list of dictionaries
        jobs = df.to_dict('records')

        # Convert date_loaded to string if it exists
        for job in jobs:
            if 'date_loaded' in job and isinstance(job['date_loaded'], pd.Timestamp):
                job['date_loaded'] = job['date_loaded'].isoformat()

        return self.insert_jobs_batch(jobs, table_name)


def init_supabase(config):
    """
    Initialize Supabase client from config

    Args:
        config: Configuration dictionary

    Returns:
        SupabaseHelper or None if disabled
    """
    if not config.get('supabase_enabled', False):
        print("ℹ️  Supabase가 비활성화되어 있습니다.")
        return None

    url = config.get('supabase_url', '')
    key = config.get('supabase_key', '')

    if not url or not key:
        print("⚠️  Supabase URL 또는 Key가 설정되지 않았습니다.")
        return None

    try:
        supabase = SupabaseHelper(url, key)
        if supabase.test_connection():
            return supabase
        else:
            return None
    except Exception as e:
        print(f"❌ Supabase 초기화 실패: {e}")
        return None
