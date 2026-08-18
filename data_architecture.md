# Content Demand Signals — Complete Data Engineering Architecture 

Production-Grade System Design (20+ Years Media Data Engineering Perspective) 

## PART 1: THE COMPLETE ARCHITECTURE 

### System Design Principles 

1. **Separation of concerns:** Fetch → Land → Transform → Store → Serve (five isolated layers) 

2. **Resilience over perfection:** System continues working even if one data source fails 

3. **Auditability:** Every byte is tracked from source to model, full lineage provenance 

4. **Cost control:** Open-source tools, no managed services that scale unpredictably 

5. **Human debuggability:** SQL-queryable at every stage, not black-box ETL 

## PART 2: THE TECH STACK (Why Each Choice) 

### Orchestration: Apache Airflow (not Prefect, not Dagster) 

**Why:** 15+ years of maturity in production media/tech companies, best-in-class monitoring, native Kubernetes, massive ecosystem of operators, and your data engineers already know it. 

**Alternative considered:** Prefect (newer, simpler API, but less battle-tested at scale) 

Storage: PostgreSQL + TimescaleDB (time-series hypertable) + S3 (raw data lake) 

#### **Why:** 

- **PostgreSQL + TimescaleDB** : Time-series data (demand signals over time) is the core problem. TimescaleDB is purpose-built for this, 10-100x faster than vanilla Postgres for time-series queries, open-source, no vendor lock. 

- **S3** : Immutable append-only raw landing zone. Cheap ($0.023/GB/month), durable, allows replay of any transformation. 

- **Not:** Snowflake/BigQuery (expensive for this workload, don't optimize for sub-second queries you don't need) 

### Data Fetching: Python + Scrapy (for HTML scraping), dedicated adapters 

### per source 

**Why:** Scrapy is the industry standard for scraping at scale (handles concurrency, retries, politeness, user-agent rotation automatically). Beats Selenium/Playwright for 90% of cases. 

**Use Playwright/Selenium only for:** JavaScript-heavy sites (TikTok trending, Instagram hashtags) where you have no choice. 

### Message Queue: RabbitMQ (not Kafka) 

**Why:** RabbitMQ is lighter, lower operational overhead for 29 source adapters that don't need distributed consensus. Kafka is for when you have 100+ concurrent producers; overkill here. 

### Monitoring & Alerting: Prometheus + Grafana + custom healthchecks 

**Why:** Open-source, lightweight, already deployed at most media companies, plus you write business-logic checks (e.g., "Yandex signal went missing for 48h, escalate"). 

### Feature Store: Feast (not Tecton, not Hopsworks) 

**Why:** Feast is free, open-source, integrates cleanly with TimescaleDB, handles point-in-time correct feature retrieval (critical for pricing ML), and has no licensing surprises. 

Orchestration Runtime: Docker + Kubernetes (or Docker Swarm if you want simpler) 

**Why:** All your data sources run as containerized tasks, scaled by demand, no SSH to servers, logs collected centrally. 

### Data Quality: Great Expectations (not Monte Carlo, not Soda) 

**Why:** Open-source, let's you declaratively define data quality rules ("Kinopoisk vote count should never decrease"), catches silent data corruption before it hits the model. 

## PART 3: THE ACTUAL ARCHITECTURE DIAGRAM (CONCEPTUAL THEN CODE) 

┌─────────────────────────────────────────────────────────── 

──────┐ 

- │ LAYER 0: SOURCE ADAPTERS (29 geographic data sources)          │ 

- │ Each is a containerized task, runs on schedule (hourly/daily)   │ 

├─────────────────────────────────────────────────────────── ──────┤ 

- │  India: [YT API] [Google Trends] [Wikipedia] [BARC] [5]     │ 

- │  US/CA: [YT API] [Rotten Tomatoes] [Letterboxd] [Trakt] [RT]   │ 

- │  UK: [Google Trends] [BARB] [Sky/Now TV scrape]                │ 

- │  MENA: [Yandex] [Kinopoisk] [VK API] [Kion/Wink/Okko scrape]   │ 

- │  ... repeat for Nigeria, Kenya, SA, Russia, LatAm, SEA, etc.   │ 

└────────────────────────────┬────────────────────────────── ──────┘ 

│ 

▼ 

┌─────────────────────────────────────────────────────────── ──────┐ 

- │ LAYER 1: RAW LANDING ZONE (Immutable, append-only)              │ 

│ S3: s3://-data-lake/raw/{source}/{date}/                    │ 

│ All fetches land here as JSON/CSV, timestamped, untouched       │ └────────────────────────────┬────────────────────────────── ──────┘ 

- │ 

▼ ┌─────────────────────────────────────────────────────────── ──────┐ 

- │ LAYER 2: ENTITY RESOLUTION & NORMALIZATION                      │ 

- │ PostgreSQL: Sentence-BERT title embedding, fuzzy matching       │ 

│ Output: Canonical TMDB_ID linking across all sources            │ 

│ Geo-normalization by territory population                       │ 

└────────────────────────────┬────────────────────────────── ──────┘ │ ▼ ┌─────────────────────────────────────────────────────────── ──────┐ │ LAYER 3: STRUCTURED TIMESERIES STORE                            │ │ TimescaleDB hypertables:                                        │ │  - demand_signals(title_id, territory, date, source, metric,...)│ │  - content_metadata(title_id, genre, runtime, language, ...)    │ │  - content_dna(title_id, talent_score, narrative_arc, ...)     │ │  - deals(deal_id, title_id, buyer_id, price, close_date, ...)  │ └────────────────────────────┬────────────────────────────── ──────┘ │ ▼ ┌─────────────────────────────────────────────────────────── ──────┐ │ LAYER 4: FEATURE STORE (Feast)                                  │ │ Point-in-time correct features extracted from TimescaleDB       │ │ 56-parameter matrix ready for ML model consumption              │ └────────────────────────────┬────────────────────────────── ──────┘ │ ▼ ┌─────────────────────────────────────────────────────────── ──────┐ 

- │ LAYER 5: PRICING MODEL INFERENCE                                │ 

│ Hedonic + GBT + Quantile Forest pricing predictions             │ 

│ Output: price_band, confidence_tier, buyer_ranking              │ 

└─────────────────────────────────────────────────────────── ──────┘ 

## PART 4: LAYER-BY-LAYER IMPLEMENTATION 

### LAYER 0: Source Adapters (The Fetch Layer) 

Each source gets its own containerized Airflow task + dedicated adapter class. Here's the pattern: 

**_Google Trends \ YouTube ---------> Adapter ----\ \ Wikipedia -------> Adapter -------> S3 (Raw Data) / Kinopoisk ------> Adapter -------/ | Airflow Scheduler_** 

Base Adapter Pattern # File: adapters/base_adapter.py 

from abc import ABC, abstractmethod 

import logging 

from datetime import datetime 

from typing import Dict, List, Any import json from pathlib import Path 

import boto3 

from botocore.exceptions import ClientError 

class BaseAdapter(ABC): 

"""Abstract base class for all demand-signal adapters""" 

def __init__(self, source_name: str, territory: str, config: Dict[str, Any]): 

self.source_name = source_name self.territory = territory self.config = config self.s3_client = boto3.client('s3') self.bucket = config['s3_bucket'] self.logger = logging.getLogger(f"{source_name}_{territory}") 

@abstractmethod 

def fetch(self) -> Dict[str, Any]: 

""" 

Fetch raw data from source. 

Must return dict with keys: {titles, timestamp, status} 

titles = [{title_name, source_id, metric_name, value, metadata}, ...] 

""" pass 

def validate_fetch(self, data: Dict[str, Any]) -> bool: 

"""Data quality checks before storing""" 

if 'titles' not in data or not isinstance(data['titles'], list): 

self.logger.error(f"Invalid fetch structure: {data.keys()}") 

return False 

if len(data['titles']) == 0: 

self.logger.warning(f"Empty fetch, but valid structure") 

return True  # Empty is ok (off-season), not an error 

if data.get('timestamp') is None: 

self.logger.error("No timestamp in fetch") 

return False 

return True 

def land_to_s3(self, data: Dict[str, Any]) -> str: 

"""Write raw data to S3 landing zone (immutable)""" 

timestamp = datetime.utcnow() 

date_partition = timestamp.strftime('%Y/%m/%d') 

hour_minute = timestamp.strftime('%H%M') 

s3_key = 

f"raw/{self.source_name}/{self.territory}/{date_partition}/{hour_minute}_{timestamp.isoformat()}.j son" 

try: 

self.s3_client.put_object( 

Bucket=self.bucket, 

Key=s3_key, 

Body=json.dumps(data), 

ContentType='application/json', 

ServerSideEncryption='AES256' 

) 

self.logger.info(f"Landed to {s3_key}, {len(data.get('titles', []))} titles") 

return s3_key 

except ClientError as e: 

self.logger.error(f"S3 landing failed: {e}") 

raise 

def execute(self) -> Dict[str, Any]: 

"""Fetch → Validate → Land orchestration""" 

try: 

data = self.fetch() 

if not self.validate_fetch(data): 

self.logger.error("Validation failed, not landing") 

return {"status": "failed", "error": "validation"} 

s3_path = self.land_to_s3(data) 

return {"status": "success", "s3_path": s3_path, "record_count": len(data['titles'])} 

except Exception as e: 

self.logger.error(f"Adapter execution failed: {e}", exc_info=True) 

return {"status": "failed", "error": str(e)} 

Example Concrete Adapter: Google Trends 

# File: adapters/google_trends_adapter.py 

from pytrends.request import TrendReq 

from datetime import datetime, timedelta 

import time 

from base_adapter import BaseAdapter 

class GoogleTrendsAdapter(BaseAdapter): 

"""Fetch Google Trends interest for a watchlist of titles""" 

def __init__(self, territory: str, config: Dict): 

super().__init__("google_trends", territory, config) 

self.pytrends = TrendReq(hl='en-US', tz=0)  # Agnostic timezone for daily data 

self.watchlist = config.get('watchlist', [])  # List of title names to track 

def fetch(self) -> Dict[str, Any]: 

"""Fetch 1-day-old Google Trends data (real-time data is noisy)""" 

results = [] 

yesterday = (datetime.utcnow() - timedelta(days=1)).strftime('%Y-%m-%d') 

# Batch titles to avoid rate limiting 

for batch_titles in self._chunk_list(self.watchlist, chunk_size=5): 

try: 

# Google Trends: fetch last 90 days, extract yesterday's value 

self.pytrends.build_payload( 

batch_titles, 

cat=402,  # Entertainment category 

geo=self.config['geo_code'],  # e.g., 'US' for USA 

timeframe='today 3-m' 

) 

# Get interest over time 

interest_over_time_df = self.pytrends.interest_over_time() 

for title in batch_titles: 

if title in interest_over_time_df.columns: 

yesterday_value = interest_over_time_df[title].iloc[-1] results.append({ 

'title_name': title, 

'source_id': title,  # Google Trends doesn't have IDs 

'metric_name': 'search_interest', 

'value': int(yesterday_value), 

'unit': 'relative_index_0_100', 

'date': yesterday, 

'metadata': {'geo': self.territory, 'category': 'entertainment'} 

}) 

time.sleep(5)  # Rate limit: 5s between batches 

except Exception as e: 

self.logger.warning(f"Batch {batch_titles} failed: {e}, continuing...") 

continue 

return { 

'titles': results, 

'timestamp': datetime.utcnow().isoformat(), 

'status': 'success' if results else 'empty' 

} 

def _chunk_list(self, lst, chunk_size): 

for i in range(0, len(lst), chunk_size): 

yield lst[i:i+chunk_size] 

Example Concrete Adapter: Scrapy-Based (Kinopoisk) 

# File: adapters/kinopoisk_adapter.py 

import scrapy 

from scrapy.crawler import CrawlerProcess 

from scrapy.http import Request 

import json 

from base_adapter import BaseAdapter 

class KinopoiskSpider(scrapy.Spider): 

"""Scrapy spider for Kinopoisk ratings/reviews""" 

name = "kinopoisk" 

allowed_domains = ["kinopoisk.ru"] 

def __init__(self, titles_to_search, *args, **kwargs): 

super().__init__(*args, **kwargs) 

self.titles_to_search = titles_to_search 

self.results = [] 

def start_requests(self): 

# Search for each title on Kinopoisk 

for title in self.titles_to_search: 

search_url = f"https://www.kinopoisk.ru/index.php?first=no&what=&kp_query={title}" 

yield Request(search_url, callback=self.parse_search, meta={'title': title}) 

def parse_search(self, response): 

"""Parse search results, extract first result link""" 

title = response.meta['title'] 

# XPath to film links in search results 

film_link = response.xpath('//div[@class="element most-wanted"]/div[@class="info"]/p/a/@href').get() 

if film_link: 

film_url = f"https://kinopoisk.ru{film_link}" 

yield Request(film_url, callback=self.parse_film, meta={'title': title}) 

def parse_film(self, response): 

"""Extract rating and vote count from film page""" 

title = response.meta['title'] 

rating = response.xpath('//span[@class="rating__value"]/text()').get() 

vote_count = response.xpath('//span[@class="rating__count"]/text()').re_first(r'([\d\s]+)') 

if rating and vote_count: self.results.append({ 'title_name': title, 'source_id': response.url.split('/')[-2],  # Film ID from URL 'metric_name': 'kinopoisk_rating', 'value': float(rating), 'metadata': { 'vote_count': int(vote_count.replace(' ', '')), 'url': response.url } }) class KinopoiskAdapter(BaseAdapter): 

"""Adapter wrapping Kinopoisk spider""" 

def __init__(self, territory: str, config: Dict): super().__init__("kinopoisk", territory, config) self.watchlist = config.get('watchlist', []) 

def fetch(self) -> Dict[str, Any]: 

"""Run Scrapy spider""" 

process = CrawlerProcess({ 

'USER_AGENT': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36', 

'ROBOTSTXT_OBEY': True, 

'DOWNLOAD_DELAY': 2,  # Politeness: 2 second delay 

'CONCURRENT_REQUESTS': 4,  # Limited concurrency 

}) 

spider = KinopoiskSpider(self.watchlist) 

process.crawl(spider) 

try: 

process.start() 

return { 

'titles': spider.results, 

'timestamp': datetime.utcnow().isoformat(), 

'status': 'success' 

} 

except Exception as e: 

self.logger.error(f"Scrapy process failed: {e}") 

return {'titles': [], 'timestamp': datetime.utcnow().isoformat(), 'status': 'failed'} 

Airflow DAG Orchestrating All Adapters 

# File: dags/_demand_signals_dag.py 

from airflow import DAG 

from airflow.operators.python import PythonOperator 

from airflow.providers.docker.operators.docker import DockerOperator 

from airflow.utils.dates import days_ago 

from datetime import datetime, timedelta 

from adapters.google_trends_adapter import GoogleTrendsAdapter from adapters.kinopoisk_adapter import KinopoiskAdapter 

# ... import all 29+ adapters 

# Load config ADAPTERS_CONFIG = { 

'india': { 

'google_trends': {'geo_code': 'IN', 'watchlist': ['Mirzapur', 'Jawan', ...]}, 'youtube': {'region_code': 'IN', 'api_key': '...'}, 'wikipedia': {'language': 'en', 'titles': [...]}, 

# ... more sources 

}, 

'united_states': { 

'google_trends': {'geo_code': 'US', ...}, 

'rotten_tomatoes': {'watchlist': [...]}, 

# ... more sources 

}, 

'russia': { 

'kinopoisk': {'watchlist': [...]}, 'yandex': {'geo_code': 'RU', ...}, 

# ... more sources 

}, 

# ... 26 more countries 

} 

default_args = { 

'owner': '-data', 

'retries': 2, 

'retry_delay': timedelta(minutes=5), 

'execution_timeout': timedelta(minutes=30), 

'email_on_failure': ['data-alerts@.com'], 

} 

dag = DAG( 

'_demand_signals_daily', default_args=default_args, description='Daily collection of demand signals from 29 geographies', 

schedule_interval='0 2 * * *',  # 2 AM UTC daily (post-midnight for most timezones) start_date=days_ago(1), catchup=False,  # Don't backfill missed runs 

tags=['demand-signals', 'pricing'], 

) 

# Task factory: create one task per (geography, source) pair 

for territory, sources in ADAPTERS_CONFIG.items(): 

for source_name, config in sources.items(): 

task_id = f"fetch_{territory}_{source_name}" 

def fetch_task(ti, ter=territory, src=source_name, cfg=config): 

"""Generic fetch function that dispatches to correct adapter""" 

adapter_map = { 

'google_trends': GoogleTrendsAdapter, 

'kinopoisk': KinopoiskAdapter, 

'youtube': YouTubeAdapter, 

# ... map all adapters 

} 

AdapterClass = adapter_map[src] 

adapter = AdapterClass(ter, cfg) 

result = adapter.execute() 

# Push result to XCom for downstream use 

ti.xcom_push(key=task_id, value=result) 

# Fail if critical error 

if result['status'] == 'failed' and src in ['youtube', 'google_trends']:  # Critical sources 

raise Exception(f"{task_id} failed critically") 

return result 

PythonOperator( 

task_id=task_id, 

python_callable=fetch_task, 

provide_context=True, 

pool='demand_signals',  # Limit concurrent API calls 

dag=dag, 

) 

#### # Downstream: Post-processing task that runs after all fetches 

def post_process_all_fetches(ti): 

"""Triggered after all adapters succeed or softly fail""" 

context = ti.task_instance.xcom_pull(task_ids=list(ADAPTERS_CONFIG.keys())) 

#### # Log summary 

successful = sum(1 for c in context.values() if c.get('status') == 'success') 

print(f"Fetch summary: {successful}/{len(context)} territories succeeded") 

post_process = PythonOperator( 

task_id='post_process_all_fetches', 

python_callable=post_process_all_fetches, 

provide_context=True, 

trigger_rule='all_done',  # Run even if some fetch tasks fail 

dag=dag, 

) 

# All fetch tasks upstream of post-processing 

all_fetch_tasks = [t for t in dag.tasks if 'fetch_' in t.task_id] 

all_fetch_tasks >> post_process 

### LAYER 1: Raw Landing Zone (S3) 

**Design principle:** Append-only, immutable, full audit trail 

s3://-data-lake/ 

raw/ 

google_trends/ 

india/2026/06/23/1455_2026-06-23T14:55:00.json 

india/2026/06/23/1605_2026-06-23T16:05:00.json 

united_states/2026/06/23/1455_2026-06-23T14:55:00.json 

kinopoisk/ 

russia/2026/06/23/0205_2026-06-23T02:05:00.json 

youtube/ 

india/2026/06/23/1455_2026-06-23T14:55:00.json 

united_states/2026/06/23/1455_2026-06-23T14:55:00.json 

#### **Key properties:** 

- **Partitioning:** source/territory/year/month/day/ enables fast filtering 

- **Timestamped filenames:** {HHMM}_{ISO_timestamp}.json ensures uniqueness and chronological ordering 

- **S3 retention policy:** Keep for 7 years minimum (regulatory + re-processing capability) 

- **Versioning:** Enable S3 versioning for accidental overwrites (rare but has happened) 

**Cost:** ~$200/month to store 5000 titles × 30 sources × 2 years of daily data (~3GB total) 

### LAYER 2: Entity Resolution & Normalization (PostgreSQL + Python) 

# File: transforms/entity_resolution.py 

import os 

from sentence_transformers import SentenceTransformer 

import psycopg2 

from rapidfuzz import fuzz 

import json 

from datetime import datetime 

from typing import Tuple, Optional 

class TitleEntityResolver: 

"""Resolve titles to canonical TMDB IDs across all sources""" 

def __init__(self, pg_conn_str: str): 

self.conn = psycopg2.connect(pg_conn_str) 

self.cursor = self.conn.cursor() 

# Load TMDB reference dataset + embeddings 

self.model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2') 

self._load_tmdb_reference() 

def _load_tmdb_reference(self): 

"""Load TMDB titles into memory with pre-computed embeddings""" 

self.cursor.execute(""" 

SELECT tmdb_id, title, release_year, title_embedding 

FROM titles_master 

WHERE is_movie OR is_series 

""") 

self.tmdb_titles = {} 

for tmdb_id, title, year, embedding in self.cursor.fetchall(): 

self.tmdb_titles[tmdb_id] = { 

'title': title, 

'year': year, 

'embedding': embedding  # Stored as float[] in Postgres } 

def resolve(self, title_name: str, source: str, 

source_id: str = None, year: int = None) -> Optional[int]: """ Resolve a title from any source to canonical TMDB ID 

Returns: TMDB ID or None if no good match found """ 

# Strategy 1: Exact match in titles_source_map table 

if source_id: 

self.cursor.execute(""" SELECT tmdb_id FROM titles_source_map WHERE source = %s AND source_id = %s 

""", (source, source_id)) 

result = self.cursor.fetchone() 

if result: 

return result[0] 

# Strategy 2: Fuzzy string match (fast, handles typos) 

best_match = None 

best_score = 0 

for tmdb_id, tmdb_data in self.tmdb_titles.items(): 

score = fuzz.token_set_ratio(title_name.lower(), tmdb_data['title'].lower()) 

if score > 85 and score > best_score:  # High threshold 

# If year provided, verify match 

if year and abs(year - tmdb_data['year']) <= 1: 

best_score = score 

best_match = tmdb_id 

elif not year: 

best_score = score 

best_match = tmdb_id 

if best_match and best_score > 90: 

return best_match 

# Strategy 3: Semantic embedding similarity (slow, use as fallback) 

if best_match is None and best_score < 85: 

query_embedding = self.model.encode(title_name) 

# Find top 3 closest embeddings (cosine similarity) 

best_similarity = -1 

best_semantic_match = None 

for tmdb_id, tmdb_data in self.tmdb_titles.items(): 

from sklearn.metrics.pairwise import cosine_similarity 

similarity = cosine_similarity([query_embedding], [tmdb_data['embedding']])[0][0] 

if similarity > best_similarity: 

best_similarity = similarity 

best_semantic_match = tmdb_id 

if best_semantic_match and best_similarity > 0.75: 

return best_semantic_match 

# No match found 

return None 

def store_source_mapping(self, tmdb_id: int, source: str, source_id: str): 

"""Store successful mapping for future lookups""" 

self.cursor.execute(""" 

INSERT INTO titles_source_map (tmdb_id, source, source_id, resolved_at) 

VALUES (%s, %s, %s, %s) 

ON CONFLICT (source, source_id) DO UPDATE 

SET tmdb_id = EXCLUDED.tmdb_id, resolved_at = EXCLUDED.resolved_at 

""", (tmdb_id, source, source_id, datetime.utcnow())) 

self.conn.commit() 

#### # Airflow task using the resolver 

def airflow_resolve_entities(ti): 

"""Transform raw S3 data into canonicalized titles + geo-normalization""" 

resolver = TitleEntityResolver("postgresql://_user:pwd@localhost/_db") 

# Read all raw files from today 

import boto3 

s3 = boto3.client('s3') 

today = datetime.utcnow().strftime('%Y/%m/%d') 

response = s3.list_objects_v2(Bucket='-data-lake', Prefix=f'raw/{today}/') 

resolved_count = 0 

unresolved_count = 0 

for obj in response.get('Contents', []): 

# Read raw file 

file_obj = s3.get_object(Bucket='-data-lake', Key=obj['Key']) 

raw_data = json.loads(file_obj['Body'].read()) 

for title_record in raw_data.get('titles', []): 

# Resolve title 

tmdb_id = resolver.resolve( 

title_record['title_name'], 

source=obj['Key'].split('/')[1],  # Extract source from path 

source_id=title_record.get('source_id'), 

year=title_record.get('year') 

) 

if tmdb_id: 

title_record['tmdb_id'] = tmdb_id 

resolver.store_source_mapping(tmdb_id, title_record['source'], title_record['source_id']) 

resolved_count += 1 else: 

title_record['tmdb_id'] = None unresolved_count += 1 

# Write canonicalized version canonical_key = obj['Key'].replace('/raw/', '/canonicalized/') 

s3.put_object( 

Bucket='-data-lake', 

Key=canonical_key, Body=json.dumps(raw_data), 

ContentType='application/json' 

) 

print(f"Resolution summary: {resolved_count} resolved, {unresolved_count} unresolved") 

### LAYER 3: Structured Storage (TimescaleDB Schema) 

-- File: schema/_demand_signals_schema.sql 

-- 1. Master titles table (one row per title) 

CREATE TABLE titles_master ( 

tmdb_id BIGINT PRIMARY KEY, 

title_name VARCHAR(500) NOT NULL, 

is_movie BOOLEAN DEFAULT TRUE, 

is_series BOOLEAN DEFAULT FALSE, 

release_year INT, 

runtime_minutes INT, 

original_language VARCHAR(10), 

genres JSONB,  -- Array of genre tags 

director_ids BIGINT[], 

cast_ids BIGINT[], 

title_embedding vector(384),  -- MiniLM embedding 

last_updated TIMESTAMP DEFAULT NOW(), 

INDEX idx_title_name ON titles_master USING gin(to_tsvector('english', title_name)) 

); 

-- 2. Source mappings (maps source-specific IDs to canonical TMDB ID) 

CREATE TABLE titles_source_map ( 

tmdb_id BIGINT NOT NULL REFERENCES titles_master(tmdb_id), 

source VARCHAR(50) NOT NULL,  -- 'google_trends', 'kinopoisk', 'youtube', etc. 

source_id VARCHAR(500) NOT NULL, 

resolved_at TIMESTAMP DEFAULT NOW(), 

confidence FLOAT DEFAULT 0.95, 

PRIMARY KEY (source, source_id), 

INDEX idx_source_lookup ON titles_source_map(source, source_id) 

#### ); 

-- 3. Demand signals (TimescaleDB hypertable for time-series data) 

CREATE TABLE demand_signals ( 

time TIMESTAMP NOT NULL,  -- Must be first column for hypertable 

tmdb_id BIGINT NOT NULL REFERENCES titles_master(tmdb_id), 

territory VARCHAR(50) NOT NULL,  -- 'IN', 'US', 'RU', etc. 

source VARCHAR(50) NOT NULL,  -- Data source 

metric_name VARCHAR(100) NOT NULL,  -- 'search_interest', 'youtube_views', 'rating', etc. 

value FLOAT NOT NULL, 

value_unit VARCHAR(50),  -- 'relative_index_0_100', 'count', 'rating_out_of_10', etc. 

metadata JSONB,  -- Additional context (video_id, url, confidence, etc.) 

created_at TIMESTAMP DEFAULT NOW() 

#### ); 

-- Convert to TimescaleDB hypertable (compressed, chunked by time) 

SELECT create_hypertable('demand_signals', 'time', if_not_exists => TRUE); 

-- Compression: older chunks automatically compressed (saves 80% storage) 

ALTER TABLE demand_signals SET ( 

timescaledb.compress, 

timescaledb.compress_orderby = 'tmdb_id, territory, source', 

timescaledb.compress_segmentby = 'tmdb_id, territory, source' 

#### ); 

-- Auto-compress chunks older than 7 days 

SELECT add_compression_policy('demand_signals', INTERVAL '7 days'); 

- -- Critical indexes for query performance 

CREATE INDEX idx_demand_signals_tmdb_territory 

ON demand_signals (tmdb_id, territory, time DESC); 

CREATE INDEX idx_demand_signals_source_metric 

ON demand_signals (source, metric_name, time DESC); 

-- 4. Content DNA (one row per title, wide table with LLM-extracted features) 

CREATE TABLE content_dna ( 

tmdb_id BIGINT PRIMARY KEY REFERENCES titles_master(tmdb_id), 

#### -- Narrative features 

narrative_arc_type VARCHAR(50),  -- 'hero_journey', 'redemption', 'tragic', etc. conflict_primary VARCHAR(100),  -- 'person_vs_society', 'person_vs_self', etc. 

emotional_valence_act1 FLOAT,  -- -1 to 1 scale 

emotional_valence_act2 FLOAT, 

emotional_valence_act3 FLOAT, 

resolution_type VARCHAR(50), 

#### -- Production features 

pacing_index FLOAT,  -- action_to_dialogue_ratio + cut_length + scene_density scene_density INT,  -- scenes per minute × 100 

action_dialogue_ratio FLOAT,  -- e.g., 0.33 for 1:3 ratio 

hook_moment_strength FLOAT,  -- 0-100, how strong is opening hook 

-- Talent signals 

lead_talent_presence_score FLOAT,  -- 0-100 

lead_talent_commercial_appeal FLOAT,  -- 0-100 

support_talent_presence_score FLOAT, 

talent_combo_score FLOAT,  -- weighted average 

-- Cultural transferability (per major region) 

cultural_transfer_india FLOAT, 

cultural_transfer_us_diaspora FLOAT, 

cultural_transfer_mena FLOAT, 

cultural_transfer_southeast_asia FLOAT, 

cultural_transfer_western_europe FLOAT, 

cultural_transfer_latam FLOAT, 

-- Similarity & comps 

top_5_similar_titles BIGINT[],  -- TMDB IDs 

comp_set_average_performance FLOAT,  -- avg box office / OTT performance of comps 

-- Metadata 

extracted_at TIMESTAMP DEFAULT NOW(), 

extraction_model VARCHAR(50),  -- 'claude-3.5-sonnet', 'gpt-4', etc. 

extraction_confidence FLOAT, 

last_updated TIMESTAMP DEFAULT NOW() 

); 

-- 5. Historical deals (ground truth for model training) 

CREATE TABLE deals ( 

deal_id BIGSERIAL PRIMARY KEY, tmdb_id BIGINT NOT NULL REFERENCES titles_master(tmdb_id), 

seller_id INT,  --  internal ID buyer_id INT,  -- Counterparty ID buyer_name VARCHAR(500), 

-- Deal attributes territory VARCHAR(50) NOT NULL, language VARCHAR(50), rights_window_months INT, is_exclusive BOOLEAN, is_first_window BOOLEAN, platform_type VARCHAR(50),  -- 'SVOD', 'AVOD', 'FAST', 'LINEAR', etc. 

-- Pricing deal_price_crores NUMERIC(15, 2),  -- ₹ Crores deal_price_usd NUMERIC(15, 2),  -- USD equivalent currency_code VARCHAR(3), 

-- Temporal 

negotiation_start_date DATE, 

deal_close_date DATE NOT NULL, 

content_available_date DATE, 

-- Outcome 

deal_outcome VARCHAR(50),  -- 'closed', 'pending', 'abandoned', 'renegotiated' 

buyer_walk_away BOOLEAN DEFAULT FALSE, 

-- Metadata 

deal_notes TEXT, 

created_at TIMESTAMP DEFAULT NOW(), 

INDEX idx_deal_close_date ON deals(deal_close_date DESC), 

INDEX idx_deal_territory ON deals(territory, deal_close_date DESC) 

); 

-- 6. Data quality metrics (health of each source) 

CREATE TABLE source_health ( 

source VARCHAR(50) NOT NULL, 

territory VARCHAR(50) NOT NULL, 

metric_date DATE NOT NULL, 

-- Health signals 

record_count INT, 

missing_records INT, 

data_freshness_hours INT,  -- Hours since last successful fetch 

api_status_code INT, 

processing_latency_seconds INT, 

PRIMARY KEY (source, territory, metric_date), 

INDEX idx_source_health_recent ON source_health(source, territory, metric_date DESC) 

); 

-- 7. Feature store cache (Feast materialization) 

CREATE TABLE feature_store_cache ( 

entity_key VARCHAR(500) NOT NULL,  -- 'tmdb_id={id}|territory={t}|window_days={w}' 

feature_name VARCHAR(100) NOT NULL, 

feature_value FLOAT, 

as_of_date DATE NOT NULL,  -- Point-in-time date 

computed_at TIMESTAMP DEFAULT NOW(), 

PRIMARY KEY (entity_key, feature_name, as_of_date), 

INDEX idx_feature_lookup ON feature_store_cache(entity_key, as_of_date DESC) 

); 

### LAYER 4: Data Quality & Monitoring (Great Expectations + Prometheus) 

# File: quality/expectations.py 

from great_expectations.core.batch import RuntimeBatchRequest 

from great_expectations.data_context import DataContext 

import logging 

class DemandSignalsQuality: 

"""Data quality framework for all signal ingestion""" 

def __init__(self, context_root_dir: str): 

self.context = DataContext(context_root_dir) 

self.logger = logging.getLogger('data_quality') 

def validate_demand_signal(self, df, source: str, territory: str): 

""" 

Validate a batch of demand signal records against expectations 

Raises exception if critical rules violated 

""" 

expectation_suite = self._build_expectation_suite(source, territory) 

batch_request = RuntimeBatchRequest( 

datasource_name="postgres_datasource", 

data_connector_name="default_runtime_data_connector", data_asset_name=f"{source}_{territory}", 

runtime_parameters={"query": "SELECT * FROM ..."}, 

batch_parameters={} 

) 

validator = self.context.get_validator( 

batch_request=batch_request, 

expectation_suite=expectation_suite 

) 

result = validator.validate() 

# Log results 

self.logger.info(f"{source}/{territory} validation: {result}") 

# Fail if critical expectations violated 

if not result['success']: 

failed_checks = [ 

e for e in result['results'] 

if not e['success'] and e['expectation_config'].get('critical', False) 

] 

if failed_checks: 

raise Exception(f"Critical data quality failures: {failed_checks}") 

return result 

def _build_expectation_suite(self, source: str, territory: str): 

"""Build quality expectations for a specific source/territory""" 

expectations = { 

# Universal expectations 

'columns_to_exist': ['time', 'tmdb_id', 'territory', 'source', 'metric_name', 'value'], 

'value_is_numeric': True, 

'time_is_recent': {'max_hours_old': 48},  # Data should be < 2 days old 

# Source-specific expectations 

'google_trends': { 

'value_range': [0, 100],  # GTraends always 0-100 

'value_never_decreases': False,  # Interest can fluctuate 

'expected_record_count_range': [20, 500]  # Usually 20-500 titles per fetch 

}, 

'youtube': { 

'value_is_positive': True,  # View/comment counts never negative 

'value_increases_or_stable': True,  # View counts monotonic 

'expected_record_count_range': [50, 5000] 

}, 

'kinopoisk': { 

'value_range': [0, 10],  # Rating scale 

'vote_count_increase_or_equal': True,  # More votes each day 

}, 

'imdb': { 

'value_range': [0, 10], 

'record_count_consistent': True,  # Same titles tracked daily 

}, 

} 

return expectations.get(source, expectations) 

#### **Prometheus metrics exported from quality checks:** 

# File: monitoring/prometheus_exporter.py 

from prometheus_client import Counter, Gauge, Histogram 

import time 

#### # Metrics 

fetch_success_total = Counter( 

'_fetch_success_total', 

'Number of successful fetches', 

['source', 'territory'] 

) 

fetch_failure_total = Counter( 

'_fetch_failure_total', 

'Number of failed fetches', 

['source', 'territory', 'error_type'] 

) 

fetch_duration_seconds = Histogram( 

'_fetch_duration_seconds', 

'Time taken to fetch', 

['source', 'territory'], 

buckets=[5, 10, 30, 60, 120, 300] 

) 

records_ingested = Gauge( 

'_records_ingested_total', 

'Total records landed to S3', 

['source', 'territory'] 

) 

data_freshness_hours = Gauge( 

'_data_freshness_hours', 

'Hours since last successful fetch', 

['source', 'territory'] 

) 

quality_failures = Counter( 

'_quality_failures_total', 

'Data quality check failures', 

['source', 'territory', 'expectation'] 

) 

LAYER 5: Feature Store (Feast Point-in-Time Correctness) 

# File: feature_store/feature_repo/feature_store.yaml 

project: _pricing 

registry: s3://-data-lake/feast-registry/ 

provider: postgres 

online_store: 

type: postgres 

host: localhost 

user: feast 

password: *** 

offline_store: 

type: postgres 

host: localhost 

user: feast 

password: *** 

--- 

# File: feature_store/features.py 

from feast import FeatureView, Entity, Field 

from feast.infra.offline_stores.postgres import PostgresSource 

from feast.types import Float32, Int32, String 

from datetime import timedelta 

#### # Define entities 

title = Entity(name="tmdb_id", description="TMDB title ID") 

territory_entity = Entity(name="territory", description="Geographic territory") 

# Define feature views (features grouped by semantic meaning) 

demand_signals_view = FeatureView( 

name="demand_signals_7d_velocity", 

entities=[title, territory_entity], 

ttl=timedelta(days=7), 

schema=[ 

Field(name="search_interest_7d_velocity", dtype=Float32), Field(name="youtube_views_7d_velocity", dtype=Float32), Field(name="reddit_mentions_7d_count", dtype=Int32), 

Field(name="social_engagement_7d_count", dtype=Int32), 

], 

source=PostgresSource( 

name="demand_signals_source", 

database="_db", 

table="demand_signals", 

query=""" 

SELECT 

DATE(time) as event_date, 

tmdb_id, 

territory, 

SUM(CASE WHEN source IN ('youtube') THEN value ELSE 0 END) 

FILTER (WHERE time > NOW() - INTERVAL '7 days') as youtube_views_7d_velocity, 

AVG(CASE WHEN source = 'google_trends' THEN value ELSE NULL END) 

FILTER (WHERE time > NOW() - INTERVAL '7 days') as search_interest_7d_velocity, 

COUNT(*) FILTER (WHERE source = 'reddit' AND time > NOW() - INTERVAL '7 days') as reddit_mentions_7d_count 

FROM demand_signals 

GROUP BY DATE(time), tmdb_id, territory 

""" 

), 

batch_source=PostgresSource(  # For offline feature retrieval 

name="demand_signals_batch_source", 

database="_db", 

table="demand_signals" 

) 

) 

content_dna_view = FeatureView( 

name="content_dna_features", entities=[title], 

ttl=timedelta(days=90), 

schema=[ 

Field(name="pacing_index", dtype=Float32), Field(name="cultural_transfer_us_diaspora", dtype=Float32), Field(name="cultural_transfer_mena", dtype=Float32), 

Field(name="comp_set_average_performance", dtype=Float32), Field(name="talent_combo_score", dtype=Float32), 

], source=PostgresSource( 

name="content_dna_source", database="_db", table="content_dna" ), 

batch_source=PostgresSource( name="content_dna_batch", database="_db", 

table="content_dna" ) 

) 

#### **Usage in ML pipeline (point-in-time correct retrieval):** 

# File: ml/feature_retrieval.py 

from feast import FeatureStore 

from datetime import datetime, timedelta 

import pandas as pd 

def get_training_features(deal_ids: List[int], as_of_date: datetime): 

""" 

Retrieve features for training, point-in-time correct (only uses data available BEFORE the deal closed) """ 

fs = FeatureStore(repo_path="feature_store/") 

# Load deals metadata 

deals_df = pd.read_sql(""" 

SELECT deal_id, tmdb_id, territory, deal_close_date FROM deals WHERE deal_id = ANY(%s) 

""", conn, params=[deal_ids]) 

# For each deal, retrieve features as of (deal_close_date - 7 days) 

# This prevents lookahead leakage 

feature_data = [] 

for _, row in deals_df.iterrows(): 

feature_date = row['deal_close_date'] - timedelta(days=7) 

features = fs.get_historical_features( 

entity_df=pd.DataFrame({ 

'tmdb_id': [row['tmdb_id']], 'territory': [row['territory']], 

'event_timestamp': [feature_date] 

}), features=[ 

'demand_signals_7d_velocity:search_interest_7d_velocity', 

'demand_signals_7d_velocity:youtube_views_7d_velocity', 

'content_dna_features:pacing_index', 

'content_dna_features:cultural_transfer_us_diaspora', 

] 

).to_dict('records')[0] 

features['deal_id'] = row['deal_id'] features['target_price'] = row['deal_price_crores'] 

feature_data.append(features) 

return pd.DataFrame(feature_data) 

### LAYER 6: Data Ops & Monitoring 

# File: monitoring/data_health_dashboard.py 

import streamlit as st 

import psycopg2 

import pandas as pd 

from datetime import datetime, timedelta 

import plotly.express as px 

st.set_page_config(page_title=" Demand Signals Health", layout="wide") 

conn = psycopg2.connect("postgresql://_user:pwd@localhost/_db") 

st.title(" Demand Signals Pipeline Health") 

# 1. Source freshness 

freshness_df = pd.read_sql(""" 

SELECT source, territory, 

(NOW() - MAX(time))::INTERVAL / 3600 as hours_since_update 

FROM demand_signals 

GROUP BY source, territory 

ORDER BY hours_since_update DESC 

""", conn) 

st.subheader("Data Freshness (hours since last update)") 

fig_freshness = px.bar( 

freshness_df, 

x='source', 

y='hours_since_update', 

color='territory', 

barmode='group' 

) 

st.plotly_chart(fig_freshness, use_container_width=True) 

# 2. Data quality exceptions 

quality_df = pd.read_sql(""" 

SELECT source, territory, expectation, COUNT(*) as failures FROM quality_check_log WHERE timestamp > NOW() - INTERVAL '7 days' GROUP BY source, territory, expectation 

ORDER BY failures DESC 

""", conn) 

st.subheader("Quality Check Failures (last 7 days)") st.dataframe(quality_df, use_container_width=True) 

# 3. Record ingestion trends 

ingestion_df = pd.read_sql(""" 

SELECT 

DATE(created_at) as date, source, COUNT(*) as record_count, COUNT(DISTINCT tmdb_id) as unique_titles 

FROM demand_signals 

WHERE created_at > NOW() - INTERVAL '30 days' GROUP BY DATE(created_at), source 

ORDER BY date DESC 

""", conn) 

st.subheader("Daily Record Ingestion Trends") 

fig_ingestion = px.line( 

ingestion_df, 

x='date', 

y='record_count', color='source', markers=True ) 

st.plotly_chart(fig_ingestion, use_container_width=True) 

# 4. Alerting table 

st.subheader("Active Alerts") alerts_df = pd.read_sql(""" 

SELECT 

source, territory, alert_type, message, created_at, 

CASE WHEN resolved_at IS NULL THEN 'OPEN' ELSE 'RESOLVED' END as status FROM alerts 

WHERE created_at > NOW() - INTERVAL '24 hours' 

ORDER BY created_at DESC 

""", conn) 

st.dataframe(alerts_df, use_container_width=True) 

conn.close() 

## PART 5: OPERATIONAL PLAYBOOK 

### Daily Operations 

# File: ops/daily_checklist.yaml 

daily_tasks: 

- 08:00 UTC: # After Asia evening / before US morning 

- Verify all 29 territories' fetch tasks completed 

- Check Airflow DAG run status in UI 

- Review failed tasks, trigger manual retries if transient 

#### 09:00 UTC: 

- Run Great Expectations quality suite 

- Flag any data quality failures in Slack #data-alerts 

- Review source_health table for degraded sources 

#### 12:00 UTC: 

- Update Feast feature store offline cache 

- Backfill feature_store_cache table for any missing days 

- Verify point-in-time correctness on sample deals 

#### 18:00 UTC: 

- Review Prometheus metrics dashboard 

- Check data_freshness_hours for all sources 

- Alert if any source > 36h old (non-real-time is expected, but >36h is concerning) 

weekly_tasks: 

#### Monday 10:00 UTC: 

- Pricing council meeting: review entity resolution errors, false negatives 

- Validate resolved TMDB IDs against manual spot-checks (randomly pick 100 titles) 

- Discuss any new titles or edge cases 

Thursday 14:00 UTC: 

- Model retraining: pull training data from deals table (point-in-time correct) 

- Validate new model in shadow mode 

- Review prediction errors on last week's closed deals 

Friday 16:00 UTC: 

- End-of-week data audit: sample 1% of demand_signals, manually verify 

- Generate weekly data quality report 

- Archive weekly metrics for trend analysis 

monthly_tasks: 

First Monday: 

- Analyze source utilization: which sources contributed to price decisions 

- Review ROI of each data source (cost vs impact on deal outcomes) 

- Decide on new sources to add / remove underperforming ones 

Second Tuesday: 

- Security audit: review S3 bucket policies, database access logs 

- Backup TimescaleDB, verify restore process works 

Third Wednesday: 

- Deep dive: pick one underperforming geography, investigate why 

- Test failover scenarios (simulate adapter failure, ensure graceful degradation) 

Fourth Thursday: 

- Strategic planning: define improvements for next month 

- Review request for new demand signals from business teams 

### Failure Modes & Recovery 

# File: ops/recovery_procedures.py 

class DataPipelineFailures: 

- """Documented recovery procedures for common failures""" 

- @staticmethod 

def google_trends_blocked(): 

""" 

Symptom: pytrends calls fail with 429 rate limit 

Recovery: 

1. Check if proxy rotation is working (run test in airflow logs) 

2. Increase DOWNLOAD_DELAY in Scrapy settings 

3. If persists > 4h, fall back to Wikipedia pageviews only (less real-time but reliable) 

4. Send Slack alert to @data-on-call 

""" 

pass 

@staticmethod 

def s3_outage(): 

""" 

Symptom: All fetch tasks failing on S3 put_object 

Recovery: 

1. Check S3 service status dashboard 

2. If AWS-side issue, wait for resolution (no action needed) 

3. If auth issue, verify IAM role attached to Airflow cluster 

4. Retry all failed tasks in Airflow UI (clear task run, trigger parent DAG) 

""" 

pass 

@staticmethod 

def entity_resolution_timeout(): 

""" 

Symptom: Entity resolution task takes > 30 min, OOM kills 

Recovery: 

1. Reduce batch size from 10000 to 1000 in Feast materialization 

2. Add more RAM to resolution worker (if K8s, update resource requests) 

3. Skip semantic embedding layer, use only fuzzy matching (faster) 

4. Extend execution timeout from 30min to 60min in Airflow task 

""" 

pass 

#### @staticmethod 

def timescaledb_disk_full(): 

""" 

Symptom: INSERT into demand_signals fails, "disk quota exceeded" 

Recovery: 

1. Check disk usage: SELECT pg_database_size('_db') / 1024^3 as gb 

2. If > 85% capacity, archive old compressed chunks to S3 

- Hypertable compression should have kicked in already 

- If not, manually compress: SELECT compress_chunk(chunkname, compress => true) 

3. Add more disk to VM / expand EBS volume 

4. Monitor weekly to avoid recurrence 

""" 

pass 

#### @staticmethod 

def scraper_blocked_by_cloudflare(): 

""" 

Symptom: Scrapy 403 Forbidden from Kinopoisk or other sites 

Recovery: 

1. Check if site added Cloudflare protection (inspect HTML) 

2. Options: 

- a. Use cloudscraper library (handles Cloudflare JS challenge) 

- b. Reduce request frequency (add DOWNLOAD_DELAY=10) 

- c. Use residential proxy service (expensive: $50-200/month) 

3. If unresolvable, mark source as "degraded" in monitoring 

- Continue with other sources, confidence will adjust 

""" 

pass 

## PART 6: COST BREAKDOWN (Annual, 3-year projection) 

### Year 1 (Initial setup) 

Infrastructure: 

- PostgreSQL + TimescaleDB server: $500/month (t3.medium, 2vCPU, 4GB RAM) = $6000 

- S3 storage: $200/month (assuming 5GB raw data landed daily) = $2400 

- Airflow server: $800/month (t3.large for scheduling) = $9600 

- RabbitMQ: $200/month = $2400 

- Kubernetes cluster (K8s nodes): $1000/month = $12000 

External APIs: 

- YouTube Data API: Free tier = $0 

- Google Trends: Free = $0 

- Wikipedia: Free = $0 

- Paid data (BARC, Nielsen if acquired): $50k-100k = $50000 

#### Personnel: 

- 1 senior data engineer (setup + maintenance): $150k 

- 1 data analyst (monitoring + ops): $100k 

Tools & Services: 

- Great Expectations cloud: $3000/month = $36000 

- Feast managed: Free (open-source) 

- Prometheus + Grafana: Free 

Year 1 Total: ~$218k (mostly personnel) 

### Year 2+ (Steady state) 

Infrastructure: $32,600/year (same, slightly optimized) External APIs: $50k/year (BARC, Nielsen partnerships) Personnel: $250k/year (1 engineer + 0.5 analyst, reduced ops overhead) Tools: $3k/year 

Year 2+ Annual: ~$335k 

**ROI calculation:** 

- If pricing engine improves deal close rate by 5% globally → $5-10M incremental annual revenue 

- Payback period: 2-4 weeks 

--- 

#### ## PART 7: DEPLOYMENT & SCALE 

### Kubernetes Deployment (Docker Compose Alternative) 

```yaml 

# File: k8s/deployment.yaml 

apiVersion: apps/v1 

kind: Deployment metadata: 

name: -fetch-adapters 

spec: 

replicas: 3  # Horizontal scaling for adapters 

selector: 

matchLabels: 

app: -fetch 

template: metadata: labels: 

app: -fetch 

spec: containers: - name: adapters 

image: -data/adapters:latest 

resources: 

requests: memory: "2Gi" cpu: "500m" limits: 

memory: "4Gi" 

cpu: "1000m" 

env: 

- name: S3_BUCKET 

value: -data-lake 

- name: PG_HOST valueFrom: 

configMapKeyRef: 

name: -config 

key: pg-host 

volumeMounts: 

- name: adapter-config 

mountPath: /etc/-adapters 

volumes: 

- name: adapter-config 

configMap: 

name: -adapter-config 

## PART 8: MONITORING & OBSERVABILITY QUERIES 

-- Query 1: Data freshness by source and territory (daily) 

SELECT 

source, 

territory, COUNT(*) as records_today, 

MAX(time) as latest_record, 

EXTRACT(EPOCH FROM (NOW() - MAX(time))) / 3600 as hours_since_latest, 

CASE 

WHEN EXTRACT(EPOCH FROM (NOW() - MAX(time))) / 3600 < 24 THEN 'GREEN' 

WHEN EXTRACT(EPOCH FROM (NOW() - MAX(time))) / 3600 < 48 THEN 'YELLOW' 

ELSE 'RED' 

END as health_status 

FROM demand_signals 

WHERE time > NOW() - INTERVAL '72 hours' 

GROUP BY source, territory 

ORDER BY health_status DESC, hours_since_latest DESC; 

-- Query 2: Entity resolution success rate (weekly) 

SELECT 

source, 

COUNT(*) as total_titles, 

COUNT(*) FILTER (WHERE tmdb_id IS NOT NULL) as resolved_titles, 

ROUND(100.0 * COUNT(*) FILTER (WHERE tmdb_id IS NOT NULL) / COUNT(*), 2) as resolution_rate 

FROM ( 

SELECT source, source_id, tmdb_id FROM titles_source_map 

) sq 

WHERE resolved_at > NOW() - INTERVAL '7 days' 

GROUP BY source 

ORDER BY resolution_rate DESC; 

-- Query 3: Quality check failures (daily) 

SELECT 

source, 

territory, 

expectation_name, 

COUNT(*) as failure_count, 

MAX(checked_at) as last_failure 

FROM quality_check_log 

WHERE checked_at > NOW() - INTERVAL '24 hours' AND passed = FALSE 

GROUP BY source, territory, expectation_name 

ORDER BY failure_count DESC; 

-- Query 4: Data completeness heatmap (what % of 56 features populated per title-territory pair) 

SELECT 

tmdb_id, 

territory, 

COUNT(DISTINCT source) as sources_with_data, 

COUNT(*) as total_records, 

ROUND(100.0 * COUNT(DISTINCT source) / 25, 2) as data_completeness_pct 

FROM demand_signals 

WHERE time > NOW() - INTERVAL '7 days' 

GROUP BY tmdb_id, territory 

HAVING COUNT(DISTINCT source) < 10  -- Flag low-coverage titles 

ORDER BY data_completeness_pct ASC; 

## PART 9: RUNBOOK FOR COMMON OPERATIONS 

### Adding a New Geography 

Steps to onboard Russia (or any new country): 

#### 1. **Create adapter configuration** 

# Add to ADAPTERS_CONFIG in dags/_demand_signals_dag.py 

'russia': { 

'google_trends': {'geo_code': 'RU', 'watchlist': [...]}, 

'kinopoisk': {'watchlist': [...]}, 

'yandex': {'geo_code': 'RU', ...}, 

'vk': {'access_token': '...'}, 

} 

#### 2. **Deploy adapter tasks** 

- Rebuild Docker image with new adapters 

- Redeploy Airflow DAG 

- Validate task creation in Airflow UI 

#### 3. **Backfill historical data (optional but recommended)** 

# Run backfill script 

python scripts/backfill_geography.py --territory russia --start-date 2024-01-01 

#### 4. **Train market-tier classifier** 

# Re-run tier classification with new territory data 

python ml/tier_classifier.py --retrain --add-territory russia 

#### 5. **Monitor for 7 days** 

- Check data freshness dashboard daily 

- Validate entity resolution on first 100 titles manually 

- Alert on any quality issues 

## PART 10: TESTING STRATEGY 

Unit Tests (per adapter) 

# File: tests/test_google_trends_adapter.py 

import pytest 

from adapters.google_trends_adapter import GoogleTrendsAdapter 

@pytest.fixture 

def adapter(): 

config = { 

's3_bucket': '-data-lake-test', 'geo_code': 'IN', 

'watchlist': ['Mirzapur', 'Jawan', 'Pathaan'] 

} 

return GoogleTrendsAdapter('india', config) 

def test_fetch_returns_valid_structure(adapter, mocker): 

"""Fetch should return dict with required keys""" 

# Mock pytrends to avoid actual API call 

mocker.patch.object(adapter.pytrends, 'build_payload') 

mocker.patch.object(adapter.pytrends, 'interest_over_time', return_value=mock_dataframe) 

result = adapter.fetch() 

assert 'titles' in result 

assert 'timestamp' in result 

assert isinstance(result['titles'], list) 

def test_s3_landing_creates_correct_key(adapter, mocker): 

"""S3 key should follow partition scheme""" 

mock_s3 = mocker.patch.object(adapter.s3_client, 'put_object') 

adapter.land_to_s3({'titles': [], 'timestamp': '2026-06-23T14:55:00'}) 

called_key = mock_s3.call_args[1]['Key'] 

assert 'google_trends/india/2026/06/23' in called_key 

assert called_key.endswith('.json') 

### Integration Tests (full pipeline) 

# File: tests/test_pipeline_e2e.py 

def test_full_pipeline_india(docker_compose_fixture): 

"""End-to-end: fetch → land → resolve → feature → store""" 

# 1. Trigger fetch for one test title 

result = run_adapter('google_trends', 'india') 

assert result['status'] == 'success' 

# 2. Verify data landed in S3 

s3_objects = s3_client.list_objects_v2(Bucket='data-lake-test') 

assert len(s3_objects['Contents']) > 0 

# 3. Trigger entity resolution 

resolve_result = run_entity_resolution(date='2026-06-23') 

assert resolve_result['resolved_count'] > 0 

# 4. Verify data in TimescaleDB 

conn = psycopg2.connect('...') 

cursor = conn.cursor() 

cursor.execute('SELECT COUNT(*) FROM demand_signals WHERE territory = %s', ('IN',)) 

count = cursor.fetchone()[0] 

assert count > 0 

# 5. Verify features in Feast 

features = fs.get_historical_features( 

entity_df=pd.DataFrame({'tmdb_id': [123], 'event_timestamp': [datetime.now()]}), 

features=['demand_signals_7d_velocity:search_interest_7d_velocity'] 

) 

assert len(features) > 0 

## DEPLOYMENT CHECKLIST (Pre-Production) 

- All adapters tested locally with mocked APIs 

- S3 bucket created with correct versioning/encryption policies 

- TimescaleDB instance provisioned, schema deployed, indexes created Airflow DAG tested on development cluster (full run from top) 

- Great Expectations quality suite validated on sample data 

- Prometheus metrics exported and visible in Grafana 

- Runbook documented and shared with ops team 

- Alerting rules configured (Slack integration) 

- Backup/restore tested end-to-end 

- Cost projections validated with finance 

- Security audit: IAM, encryption, PII handling 

- Load test: can system handle 10x traffic spike? 

- Disaster recovery plan documented 

- On-call rotation established 

## LONG-TERM ROADMAP 

**Month 1-3:** India data pipeline, validation, 50 movie titles, 5 demand sources **Month 3-6:** Scale to 10 demand sources, add 3 more geographies (US, UK, UAE) **Month 6-9:** Add 8 more geographies, reach 500-title watchlist **Month 9-12:** Add all 29 geographies, build pricing model, pilot with 10 deals **Month 12+:** Live pricing engine in production, continuous improvement cycle 

