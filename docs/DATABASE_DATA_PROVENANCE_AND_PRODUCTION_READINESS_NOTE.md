# Database Data Provenance & Production Readiness Note

**Document Title:** `DATABASE_DATA_PROVENANCE_AND_PRODUCTION_READINESS_NOTE.md`  
**Target Audience:** CEO, Commercial Stakeholders, Technical Leadership  
**Scope:** PostgreSQL Database Exports (`exports/b2b_database_all_tables.xlsx` & `exports/sheets_csv/`)

---

## 📌 Executive Summary & Data Provenance Notice

This database export reflects the dataset utilized during the active development, algorithmic calibration, and stress-testing of the **B2B Content Licensing Recommendation Engine (v2.1)**. 

To provide full transparency, please review the following data classifications:

### 1. Authentic Data (CEO & Partner Provided)
- **Authenticity Preserved:** All catalog titles, primary metadata, release information, and actual demand signals originally shared by the leadership team remain **100% intact as provided, without artificial modification**.
- **Real Demand Signals:** Box office and digital engagement signals provided during milestone reviews have been preserved in the demand feature repository.

### 2. Development & Simulation Data
- **Algorithmic Validation Matrix:** To thoroughly test the engine's 6-stage pipeline (specifically legal rights clearance, exclusivity hard-gating, knapsack budget optimization, and talent-matching fallbacks), the dataset was augmented with structured mock records.
- **Coverage:** This includes synthetic rights units across secondary territories/windows and simulated historical buyer transactions used to calibrate the buyer-fit centroid scoring.

---

## ⚠️ Pre-Production Calibration Checklist

Before deploying this engine into live commercial operations, several tables and values should be audited and calibrated by the commercial team:

1. **Commercial Licensing Pricing (`rights_units.price`):**
   - Development price points were assigned to test budget hard caps ($4M USD packages, soft budget targets). These should be replaced with authoritative sales rate cards or minimum guarantee (MG) schedules from your CRM.
2. **Buyer Accounts & Transaction History (`buyer_accounts`, `buyer_transactions`):**
   - Current accounts (e.g., ZEE5, MBC Group, OSN) contain simulated purchase histories for testing. Live deployments should connect directly to your production CRM deal log.
3. **Active Rights Windows & Exclusivity (`rights_availability`):**
   - Window start/end dates and holdback day figures were populated to stress-test future-availability logic and expiration warnings. Verify actual contract windows prior to deal execution.
4. **Platform Coverage:**
   - Confirm which platforms (SVOD, AVOD, Theatrical, Linear, FAST) you intend to license in each territory for your immediate sales cycle.

---

*For detailed data lineage mapping every table and column to its exact engine decision consumer, please refer to [`docs/handover/DATABASE_SCHEMA_AND_LINEAGE.md`](file:///docs/handover/DATABASE_SCHEMA_AND_LINEAGE.md).*
