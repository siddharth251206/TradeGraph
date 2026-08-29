import React, { useState } from 'react';

export default function StructuredBriefEditor({ onSubmit, loading }: { onSubmit: (payload: any) => void, loading: boolean }) {
  const [jsonText, setJsonText] = useState(JSON.stringify({
    territory: "FR",
    platform: "SVOD",
    budget_max: 100000,
    budget_currency: "USD",
    budget_type: "hard_budget_cap",
    genres: ["Sci-Fi", "Action"],
    language: "French",
    bundle_intent: true,
    max_titles: 3
  }, null, 2));

  const [error, setError] = useState<string | null>(null);

  const handleSubmit = () => {
    try {
      const parsed = JSON.parse(jsonText);
      setError(null);
      // We wrap it in a RecommendRequest schema shape
      if (!parsed.brief_text) { parsed.brief_text = "DEV-OVERRIDE"; }
      onSubmit(parsed);
    } catch (e: any) {
      setError(`Invalid JSON: ${e.message}`);
    }
  };

  return (
    <div>
      <p className="text-sm text-gray-600 mb-2">Direct JSON input for the StructuredBrief.</p>

      {error && <div className="text-xs text-red-600 mb-2">{error}</div>}

      <textarea
        className="w-full h-64 p-3 border border-gray-300 rounded focus:ring-2 focus:ring-purple-500 focus:border-purple-500 outline-none text-xs font-mono bg-gray-50"
        value={jsonText}
        onChange={(e) => setJsonText(e.target.value)}
        spellCheck={false}
      />
      <button
        onClick={handleSubmit}
        disabled={loading}
        className="mt-4 w-full bg-purple-600 hover:bg-purple-700 text-white font-bold py-2.5 px-4 rounded transition-colors disabled:opacity-50"
      >
        {loading ? 'Processing...' : 'Run Recommendation'}
      </button>

      <div className="mt-4">
        <h4 className="text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">Presets</h4>
        <div className="flex gap-2">
          <button
            onClick={() => setJsonText(JSON.stringify({
              territory: "FR",
              platform: "SVOD",
              budget_max: 100000,
              budget_currency: "USD",
              budget_type: "hard_budget_cap",
              genres: ["Sci-Fi", "Action"],
              language: "French",
              bundle_intent: true,
              max_titles: 3
            }, null, 2))}
            className="text-xs text-purple-600 hover:underline"
          >
            Strategic Bundle
          </button>
          <span className="text-gray-300">|</span>
          <button
             onClick={() => setJsonText(JSON.stringify({
              territory: "DE",
              platform: "PAY_TV",
              genres: ["Drama"],
              language: "German",
              bundle_intent: false,
              max_titles: 1
            }, null, 2))}
            className="text-xs text-purple-600 hover:underline"
          >
            Exact Fit (Single)
          </button>
        </div>
      </div>
    </div>
  );
}
