"""
Script to mock the CRM database for local testing.

Since we don't have the real in-house PostgreSQL CRM locally,
this script creates a mock 'crm_db' and the 'contracts' and 'deals'
tables matching the real schema, then inserts one test movie.
"""

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from urllib.parse import urlparse

# Connect to the default 'postgres' database to create the new database
engine_url = "postgresql://rec_user:changeme@localhost:5432/postgres"

def setup_mock_crm():
    print("Setting up mock CRM database...")
    
    # 1. Create the database
    conn = psycopg2.connect(engine_url)
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()
    
    try:
        cur.execute("CREATE DATABASE crm_db OWNER rec_user")
        print("Created database 'crm_db'")
    except psycopg2.errors.DuplicateDatabase:
        print("Database 'crm_db' already exists")
    finally:
        cur.close()
        conn.close()

    # 2. Create tables and insert data
    crm_url = "postgresql://rec_user:changeme@localhost:5432/crm_db"
    conn = psycopg2.connect(crm_url)
    cur = conn.cursor()

    print("Creating mock CRM schema...")
    
    # Contracts table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS contracts (
            contract_no VARCHAR(50) PRIMARY KEY,
            contract_name VARCHAR(500),
            contract_status VARCHAR(50),
            wbs_code VARCHAR(100),
            reference_key VARCHAR(100),
            title_name VARCHAR(500) NOT NULL,
            from_episode INTEGER,
            to_episode INTEGER,
            title_type VARCHAR(50),
            genre VARCHAR(200),
            release_date DATE,
            master_language VARCHAR(100),
            agreement_date DATE,
            rights VARCHAR(500),
            countries TEXT,
            subtitles TEXT,
            dubbing TEXT,
            rights_from DATE,
            rights_to DATE,
            exclusivity VARCHAR(50),
            sublicencing VARCHAR(50),
            restriction TEXT,
            is_multiple_runs BOOLEAN,
            total_run INTEGER,
            currency_name VARCHAR(10),
            total_amount NUMERIC(15,2),
            ipr VARCHAR(500)
        )
    """)

    # Deals table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS deals (
            deal_no VARCHAR(50) PRIMARY KEY,
            deal_date DATE,
            territory_name VARCHAR(200),
            client VARCHAR(300),
            mode_of_payments VARCHAR(100),
            channel_name VARCHAR(200),
            created_by VARCHAR(200),
            created_date TIMESTAMP,
            remarks TEXT,
            title VARCHAR(500) NOT NULL,
            language_name VARCHAR(100),
            from_eps INTEGER,
            to_eps INTEGER,
            rate_per_episode NUMERIC(15,2),
            additional_charges NUMERIC(15,2),
            total_duration VARCHAR(100),
            currency VARCHAR(10),
            total_amount NUMERIC(15,2),
            no_of_telecast INTEGER,
            exclusivity VARCHAR(50),
            rights_from DATE,
            rights_to DATE,
            rights VARCHAR(500),
            countries TEXT,
            subtitles TEXT,
            dubbing TEXT,
            sales_executive VARCHAR(200),
            pending_with VARCHAR(200)
        )
    """)

    print("Inserting mock data...")
    
    cur.execute("TRUNCATE TABLE contracts CASCADE")
    cur.execute("TRUNCATE TABLE deals CASCADE")

    # Insert a dummy contract
    cur.execute("""
        INSERT INTO contracts (
            contract_no, contract_name, contract_status, title_name, title_type, 
            genre, release_date, rights, countries, rights_from, rights_to, 
            exclusivity, currency_name, total_amount
        ) VALUES (
            'CTR-2026-001', 'Global Acquisition - Jawan', 'Active', 'Jawan', 'Movie',
            'Action, Thriller', '2023-09-07', 'SVOD, AVOD, Linear', 'AE, SA, US, IN, GB',
            '2024-01-01', '2030-12-31', 'Exclusive', 'USD', 5000000.00
        )
    """)

    # Insert a dummy deal
    cur.execute("""
        INSERT INTO deals (
            deal_no, deal_date, territory_name, client, title, rate_per_episode, 
            currency, total_amount, exclusivity, rights_from, rights_to, rights, countries
        ) VALUES (
            'DL-2026-101', '2026-01-15', 'MENA', 'MBC Group', 'Jawan', 0,
            'USD', 150000.00, 'Exclusive', '2026-02-01', '2027-01-31', 'Linear, SVOD', 'AE, SA'
        )
    """)

    conn.commit()
    cur.close()
    conn.close()
    print("Mock CRM setup complete.")

if __name__ == "__main__":
    setup_mock_crm()
