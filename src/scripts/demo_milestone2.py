"""
End-to-end Milestone 2 demonstration script.

Flow:
  1. Sync CRM contracts -> rights_records (idempotent)
  2. Build & publish bitmaps to Redis
  3. Run the Rights Intelligence against two buyer briefs:
     - Brief A: SVOD rights in AE (UAE) — shows which movies are eligible
     - Brief B: Same query in IN (India) — shows territory filtering
  4. Print full per-title audit showing WHY each title was included/excluded
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from src.db.session import SessionLocal, CRMSessionLocal
from src.engine.rights_sync import sync_rights_from_crm
from src.engine.bitmap_publisher import rebuild_and_publish, build_version
from src.engine.rights_intelligence import RightsIntelligenceService
from src.engine.brief import StructuredBrief, RightsType
from src.db.models import Title

import redis


def run_demo():
    print("=" * 65)
    print("  MILESTONE 2: RIGHTS INTELLIGENCE - END-TO-END DEMO")
    print("=" * 65)

    db = SessionLocal()
    crm_db = CRMSessionLocal()
    redis_client = redis.from_url("redis://localhost:6379/0")

    try:
        # ------------------------------------------------------------------
        # STEP 1: Sync CRM -> rights_records
        # ------------------------------------------------------------------
        print("\n[1/4] Syncing CRM contracts to rights_records...")
        version = build_version()
        stats = sync_rights_from_crm(
            crm_session=crm_db,
            engine_session=db,
            version=version,
            published_by="demo_script",
        )
        print(f"      Version:       {version}")
        print(f"      Contracts:     {stats['contracts_read']}")
        print(f"      Titles matched:{stats['titles_matched']}")
        print(f"      Inserted:      {stats['records_inserted']}")
        print(f"      Updated:       {stats['records_updated']}")

        # ------------------------------------------------------------------
        # STEP 2: Build & publish bitmaps
        # ------------------------------------------------------------------
        print("\n[2/4] Rebuilding rights bitmaps and publishing to Redis...")
        bitmap_result = rebuild_and_publish(db, redis_client, published_by="demo")
        print(f"      Bitmap version:  {bitmap_result['version']}")
        print(f"      Keys published:  {bitmap_result['key_count']}")
        print(f"      Redis published: {bitmap_result['redis_published']}")

        # ------------------------------------------------------------------
        # STEP 3: Get all title IDs
        # ------------------------------------------------------------------
        all_ids = [t.id for t in db.query(Title.id).filter(Title.status == "active").all()]
        print(f"\n[3/4] Evaluating {len(all_ids)} titles in catalog...")

        # ------------------------------------------------------------------
        # STEP 4: Brief A — SVOD in AE
        # ------------------------------------------------------------------
        print("\n" + "=" * 65)
        print("  BRIEF A: SVOD rights in UAE (AE)")
        print("  Query: buyer wants SVOD content for UAE market")
        print("=" * 65)

        brief_ae = StructuredBrief(territory="AE", platform=RightsType.SVOD)
        svc = RightsIntelligenceService(engine_session=db, rights_data_version=version)
        universe_ae = svc.evaluate(brief=brief_ae, all_title_ids=all_ids)

        print(f"\n  Result: {universe_ae.total_eligible}/{universe_ae.total_evaluated} titles ELIGIBLE\n")

        # Show per-title breakdown
        col_w = 38
        print(f"  {'Title':<{col_w}} {'State':<22} Reason")
        print(f"  {'-'*col_w} {'-'*22} {'-'*35}")
        for ev in sorted(universe_ae.evaluations, key=lambda e: (not e.is_eligible, e.title_name)):
            flag = "ELIGIBLE" if ev.is_eligible else "EXCLUDED"
            state = ev.resolution_state.value
            reason_short = ev.resolution_reason[:50] + "..." if len(ev.resolution_reason) > 50 else ev.resolution_reason
            marker = "  " if ev.is_eligible else "X "
            print(f"  {marker}{ev.title_name:<{col_w-2}} {state:<22} {reason_short}")

        print(f"\n  Exclusion breakdown: {universe_ae.exclusion_summary()}")

        # ------------------------------------------------------------------
        # STEP 5: Brief B — SVOD in India
        # ------------------------------------------------------------------
        print("\n" + "=" * 65)
        print("  BRIEF B: SVOD rights in India (IN)")
        print("  Expect: only '3 Idiots' eligible (India-only contract)")
        print("=" * 65)

        brief_in = StructuredBrief(territory="IN", platform=RightsType.SVOD)
        universe_in = svc.evaluate(brief=brief_in, all_title_ids=all_ids)

        print(f"\n  Result: {universe_in.total_eligible}/{universe_in.total_evaluated} titles ELIGIBLE\n")
        print(f"  {'Title':<{col_w}} {'State':<22} Reason")
        print(f"  {'-'*col_w} {'-'*22} {'-'*35}")
        for ev in sorted(universe_in.evaluations, key=lambda e: (not e.is_eligible, e.title_name)):
            flag = "ELIGIBLE" if ev.is_eligible else "EXCLUDED"
            state = ev.resolution_state.value
            reason_short = ev.resolution_reason[:50] + "..." if len(ev.resolution_reason) > 50 else ev.resolution_reason
            marker = "  " if ev.is_eligible else "X "
            print(f"  {marker}{ev.title_name:<{col_w-2}} {state:<22} {reason_short}")

        # ------------------------------------------------------------------
        # KEY INSIGHT
        # ------------------------------------------------------------------
        print("\n" + "=" * 65)
        print("  KEY INSIGHT: Semantic score vs Legal eligibility")
        print("=" * 65)
        print("""
  From Milestone 1 semantic demo:
    'patriotic movies' -> #1 Border (44.8%), #3 Uri (28.6%)
    'epic fantasy'     -> #1 Brahmastra (40.1%)

  After Rights Filter for SVOD in AE:
    - Border:      EXPIRED (rights window ended) -> NOT in eligible universe
    - Uri:         SOLD -> NOT in eligible universe
    - Brahmastra:  RESTRICTED -> NOT in eligible universe

  A buyer asking for 'patriotic movies SVOD in UAE' would get:
    -> ZERO matches from the top semantic results
    -> The engine falls back to Jawan + Hera Pheri (the only eligible titles)
    -> This is CORRECT behavior — showing legally unavailable content is
       worse than showing fewer results.
""")

        print("Milestone 2 end-to-end: COMPLETE")

    finally:
        db.close()
        crm_db.close()


if __name__ == "__main__":
    run_demo()
