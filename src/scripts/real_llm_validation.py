import json
import logging
import sys

from src.engine.buyer_intelligence import BuyerIntelligenceExtractor, ExtractionMode

from src.engine.brief import StructuredBrief

# Configure minimal logging so it doesn't flood our output
logging.getLogger("src.engine").setLevel(logging.CRITICAL)

def format_brief(brief: StructuredBrief) -> str:
    if not brief:
        return "None"
    
    # We dump it and pretty print it
    d = brief.model_dump(mode="json")
    # Truncate provenance for readability in logs
    if "provenance" in d:
        del d["provenance"]
    return json.dumps(d, indent=2)

def run_test(name: str, transcript: str, extractor: BuyerIntelligenceExtractor):
    print("=" * 80)
    print(f"RUNNING: {name}")
    print("=" * 80)
    print("RAW TRANSCRIPT:")
    print(transcript.strip())
    print("-" * 40)
    
    result = extractor.extract(transcript)
    
    print("EXTRACTION DIAGNOSTICS:")
    print(f"  extraction_mode:     {result.extraction_mode.value}")
    print(f"  llm_attempted:       {result.llm_attempted}")
    print(f"  llm_fallback_reason: {result.llm_fallback_reason}")
    print(f"  extraction_provider: {result.extraction_provider}")
    print(f"  extraction_model:    {result.extraction_model}")
    print(f"  confidence:          {result.overall_confidence:.2f}")
    print(f"  validation status:   {'VALID' if result.is_valid else 'INVALID'}")
    
    print("-" * 40)
    print("LLM RAW JSON (parsed):")
    if result.raw_llm_output:
        try:
            parsed = json.loads(result.raw_llm_output)
            print(json.dumps(parsed, indent=2))
        except:
            print(result.raw_llm_output)
    else:
        print("None (Rule-based fallback)")

    print("-" * 40)
    print("VALIDATED STRUCTUREDBRIEF:")
    print(format_brief(result.structured_brief))


    print("\n")


def main():
    extractor = BuyerIntelligenceExtractor(
        provider='ollama',
        base_url='http://localhost:11434',
        model='qwen2.5:14b',
        timeout=60,
        llm_first=True,
    )
    
    test1 = '''Seller:
"We have a few Hindi action titles available."

Buyer:
"We are mainly looking for Shah Rukh Khan movies."

Buyer:
"We need India SVOD rights."'''

    test2 = '''Seller:
"Pathaan is one option."

Buyer:
"Give me movies like Pathaan, but I'd prefer something less violent."'''

    test3 = '''Buyer:
"We want action movies."

Seller:
"Would romantic titles also work?"

Buyer:
"Actually yes. Let's prioritize romance instead."'''

    test4 = '''Seller:
"We have Pathaan, Jawan and Tiger 3."

Buyer:
"I only need Shah Rukh Khan titles."'''

    test5 = '''Buyer:
"We need something for India SVOD immediately. If something isn't available now, show me titles whose rights become available next month as alternatives."'''

    test6 = '''Buyer:
"Give me something similar to what we bought last time."'''

    run_test("TEST 1 - Explicit talent + territory + platform", test1, extractor)
    run_test("TEST 2 - Reference title + qualitative modifier", test2, extractor)
    run_test("TEST 3 - Latest buyer position wins", test3, extractor)
    run_test("TEST 4 - Seller suggestion is NOT buyer requirement", test4, extractor)
    run_test("TEST 5 - Rights timing / urgency", test5, extractor)
    run_test("TEST 6 - Ambiguity must survive", test6, extractor)
    
    # 7. Fallback Test
    print("=" * 80)
    print("TEST 7 - FALLBACK (Bad port)")
    print("=" * 80)
    bad_extractor = BuyerIntelligenceExtractor(
        provider='ollama',
        base_url='http://localhost:9999',
        model='qwen2.5:14b',
        timeout=5,
        llm_first=True,
    )
    run_test("FALLBACK TEST", test1, bad_extractor)

if __name__ == "__main__":
    main()
