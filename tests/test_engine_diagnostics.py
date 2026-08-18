import pytest
from unittest.mock import patch, MagicMock
from uuid import uuid4
from fastapi.testclient import TestClient
from src.api.main import app
from src.config.settings import settings

client = TestClient(app)

@pytest.fixture
def mock_pipeline_run():
    with patch("src.api.routes.recommend.RecommendationPipeline.run") as mock_run:
        from src.engine.pipeline import PipelineResult
        from src.engine.brief import StructuredBrief
        from src.engine.types import Slate
        
        # Create a mock result
        mock_result = MagicMock(spec=PipelineResult)
        mock_result.request_id = uuid4()
        mock_result.total_eligible = 10
        mock_result.total_after_semantic = 5
        mock_result.total_ms = 100
        mock_result.stage1_ms = 10
        mock_result.stage2_ms = 20
        mock_result.stage3_ms = 30
        mock_result.stage4_ms = 40
        mock_result.stage5_ms = 0
        mock_result.rights_data_version = "v1"
        mock_result.scoring_weights_version = "v1"
        mock_result.embedding_model = "test-model"
        mock_result.rights_exclusions = []
        mock_result.semantic_fallback = False
        mock_result.slate = Slate(titles=[], fallback_warning=None, request_id=uuid4(), buyer_account_id=1, profile_mode="cold_start")
        mock_result.buyer_profile = None
        mock_result.profile_mode = "cold_start"
        mock_result.total_catalog = 100
        
        mock_run.return_value = mock_result
        yield mock_run

@pytest.fixture
def mock_extractor():
    with patch("src.engine.buyer_intelligence.BuyerIntelligenceExtractor.extract") as mock_ext:
        from src.engine.buyer_intelligence import BriefExtractionResult, ExtractionMode
        from src.engine.brief import StructuredBrief
        from uuid import uuid4
        from datetime import datetime
        
        mock_result = BriefExtractionResult(
            extraction_id=uuid4(),
            conversation_id=None,
            buyer_account_id=1,
            structured_brief=StructuredBrief(territory="US", genres=["Action"]),
            extraction_mode=ExtractionMode.RULE_BASED,
            extraction_model="test-model",
            raw_transcript="test query",
            raw_llm_output='{"test": "output"}',
            extracted_at=datetime.utcnow(),
            extraction_latency_ms=100,
            overall_confidence=0.9,
            field_confidence={}
        )
        mock_ext.return_value = mock_result
        yield mock_ext


def test_diagnostics_disabled(mock_pipeline_run, mock_extractor):
    settings.enable_engine_diagnostics = False
    
    response = client.post("/api/v1/recommend", json={
        "brief_text": "Action movies in US"
    })
    
    assert response.status_code == 200
    data = response.json()
    metadata = data["metadata"]
    
    assert "extraction_mode" not in metadata or metadata["extraction_mode"] is None
    assert "raw_llm_output" not in metadata or metadata["raw_llm_output"] is None
    assert "extracted_brief_json" not in metadata or metadata["extracted_brief_json"] is None

def test_diagnostics_enabled(mock_pipeline_run, mock_extractor):
    settings.enable_engine_diagnostics = True
    
    response = client.post("/api/v1/recommend", json={
        "brief_text": "Action movies in US"
    })
    
    assert response.status_code == 200
    data = response.json()
    metadata = data["metadata"]
    
    assert metadata["extraction_mode"] == "rule_based"
    assert metadata["extraction_model"] == "test-model"
    assert metadata["raw_llm_output"] == '{"test": "output"}'
    assert metadata["extracted_brief_json"]["territory"] == "US"
