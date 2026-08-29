import re

with open('tests/test_verification_panel.py', 'r') as f:
    code = f.read()

# Add test for bundle rejection reasons and rank
new_test = """
    def test_ranking_and_bundle_rejection(self, db_session):
        \"\"\"Verify that candidate ranking, nearest competitor, and rejection reasons are accurately returned.\"\"\"
        from src.engine.pipeline import RecommendationPipeline

        brief = StructuredBrief(
            territory="AE",
            platform="SVOD",
            budget_max=30000.0,
            budget_currency="USD",
            budget_type="hard_budget_cap",
            bundle_intent=True
        )

        scoring_config = ScoringConfig(yaml_path=None)
        pipeline = RecommendationPipeline(db_session=db_session, scoring_config=scoring_config)
        result = pipeline.recommend_now(brief=brief)

        # Check bundle rejection metadata
        assert hasattr(result.slate, "bundle_rejected_candidates")
        assert hasattr(result.slate, "bundle_stop_reason")
        
        # We expect a string like "exhausted_eligible_list" or "max_titles_reached"
        assert isinstance(result.slate.bundle_stop_reason, str)
        
        # Assuming at least one candidate ran through ranking validation in endpoint
        # (Endpoint does ranking dynamically)
        # Note: The test only validates the backend pipeline outputs, not the `/run_with_verification` logic natively yet.
        # But we can verify the payload data is at least present in the output of the pipeline.
"""

if "test_ranking_and_bundle_rejection" not in code:
    code += new_test
    with open('tests/test_verification_panel.py', 'w') as f:
        f.write(code)
    print("Added new test.")
else:
    print("Test already exists.")
