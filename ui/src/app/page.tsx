"use client";

import React, { useState } from 'react';
import StructuredBriefEditor from '@/components/StructuredBriefEditor';
import RecommendationCard from '@/components/RecommendationCard';
import BundleSection from '@/components/BundleSection';
import WhyNotSection from '@/components/WhyNotSection';
import BuyerRequestSummary from '@/components/BuyerRequestSummary';
import HitLVerificationForm from '@/components/HitLVerificationForm';


export default function Home() {
  const [activeTab, setActiveTab] = useState<'transcript' | 'brief'>('transcript');
  const [transcript, setTranscript] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [buyerAccountId, setBuyerAccountId] = useState<number | null>(null);
  const [includeBuyerHistory, setIncludeBuyerHistory] = useState(false);

  const BUYER_ACCOUNTS = [
    { id: 190, name: 'MBC Group' },
    { id: 191, name: 'ZEE5' },
    { id: 192, name: 'Prime Africa' },
    { id: 193, name: 'OSN' },
    { id: 194, name: 'New Buyer Corp' },
  ];

  const [extractedBrief, setExtractedBrief] = useState<any>(null);

  const handleExtractBrief = async () => {
    if (!transcript.trim()) {
      setError("Transcript cannot be empty.");
      return;
    }
    setLoading(true);
    setError(null);
    setResult(null);
    setExtractedBrief(null);
    try {
      const response = await fetch('http://localhost:8000/api/v1/buyer-intelligence/extract', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ transcript }),
      });
      if (!response.ok) throw new Error(`API returned ${response.status}: ${await response.text()}`);
      const data = await response.json();
      setExtractedBrief(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleApproveBrief = (approvedBrief: any) => {
    performRecommendation({ 
        brief_text: "HUMAN_OVERRIDE", 
        structured_brief_override: approvedBrief 
    });
    setExtractedBrief(null);
  };

  const performRecommendation = async (payload: any) => {
    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const response = await fetch('http://localhost:8000/api/v1/recommend', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        throw new Error(`API returned ${response.status}: ${await response.text()}`);
      }

      const data = await response.json();
      setResult(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleTranscriptSubmit = () => {
    if (!transcript.trim()) {
      setError("Transcript cannot be empty.");
      return;
    }
    performRecommendation({
      brief_text: transcript,
      ...(buyerAccountId ? { buyer_account_id: buyerAccountId, include_buyer_history: includeBuyerHistory } : {}),
    });
  };

  return (
    <div className="min-h-screen bg-gray-100 p-8 font-sans text-gray-900">
      <header className="mb-8 border-b border-gray-300 pb-4">
        <h1 className="text-3xl font-bold">Content Licensing Workspace</h1>
        <p className="text-gray-500 mt-1">Find the right content for your buyer.</p>
      </header>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-8">
        {/* Left Column: Input */}
        <div className="xl:col-span-1 bg-white p-6 rounded-lg shadow border border-gray-200 self-start sticky top-8">
          <div className="flex border-b border-gray-200 mb-4">
            <button
              className={`pb-2 px-4 font-semibold text-sm ${activeTab === 'transcript' ? 'border-b-2 border-blue-600 text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
              onClick={() => setActiveTab('transcript')}
            >
              Buyer Transcript
            </button>
            <button
              className={`pb-2 px-4 font-semibold text-sm flex items-center gap-2 ${activeTab === 'brief' ? 'border-b-2 border-purple-600 text-purple-600' : 'text-gray-500 hover:text-gray-700'}`}
              onClick={() => setActiveTab('brief')}
            >
              Structured Brief <span className="text-[10px] bg-purple-100 text-purple-800 px-1.5 py-0.5 rounded uppercase tracking-wider font-bold">Dev</span>
            </button>
          </div>

          {activeTab === 'transcript' && (
            <div>
              <p className="text-sm text-gray-600 mb-2">Paste the buyer conversation or request here.</p>
              <textarea
                className="w-full h-64 p-3 border border-gray-300 rounded focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none text-sm font-mono"
                value={transcript}
                onChange={(e) => setTranscript(e.target.value)}
                placeholder="Buyer: We are looking for high-end sci-fi action for SVOD in France..."
              />

              {/* Buyer Account Selector */}
              <div className="mt-4 p-3 bg-gray-50 rounded border border-gray-200">
                <label className="text-xs font-bold text-gray-500 uppercase tracking-wider block mb-2">Buyer Account (Optional)</label>
                <select
                  className="w-full p-2 border border-gray-300 rounded text-sm bg-white"
                  value={buyerAccountId || ''}
                  onChange={(e) => setBuyerAccountId(e.target.value ? Number(e.target.value) : null)}
                >
                  <option value="">No buyer selected (cold start)</option>
                  {BUYER_ACCOUNTS.map(b => (
                    <option key={b.id} value={b.id}>{b.name} (ID: {b.id})</option>
                  ))}
                </select>
                {buyerAccountId && (
                  <label className="flex items-center gap-2 mt-2 text-sm text-gray-700 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={includeBuyerHistory}
                      onChange={(e) => setIncludeBuyerHistory(e.target.checked)}
                      className="rounded border-gray-300"
                    />
                    Include buyer purchase history in scoring
                  </label>
                )}
              </div>

              <button
                onClick={handleExtractBrief}
                disabled={loading}
                className="mt-4 w-full bg-blue-600 hover:bg-blue-700 text-white font-bold py-2.5 px-4 rounded transition-colors disabled:opacity-50"
              >
                {loading ? 'Processing...' : 'Analyze Transcript (HitL)'}
              </button>
              {extractedBrief && (
                <HitLVerificationForm 
                  extractedBrief={extractedBrief} 
                  onApprove={handleApproveBrief} 
                  onCancel={() => setExtractedBrief(null)} 
                />
              )}
            </div>
          )}

          {activeTab === 'brief' && (
            <div>
              <StructuredBriefEditor onSubmit={performRecommendation} loading={loading} />
            </div>
          )}

          {/* Brief Summary (if available) */}
          {result?.metadata?.extracted_brief_json && (
             <BuyerRequestSummary
                brief={result.metadata.extracted_brief_json}
                mode={activeTab}
             />
          )}
        </div>

        {/* Right Column: Results */}
        <div className="xl:col-span-2">
          {loading && (
             <div className="flex flex-col items-center justify-center h-64 bg-white rounded-lg shadow border border-gray-200">
                <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-blue-600 mb-4"></div>
                <p className="text-gray-600 font-medium">Engine is processing request...</p>
                <div className="flex gap-2 mt-4 text-xs text-gray-400">
                   <span className="animate-pulse">Understanding brief</span> →
                   <span className="animate-pulse delay-75">Checking rights</span> →
                   <span className="animate-pulse delay-150">Scoring content</span> →
                   <span className="animate-pulse delay-300">Building slate</span>
                </div>
             </div>
          )}

          {error && (
            <div className="bg-red-50 p-4 rounded-lg border border-red-200 text-red-800 shadow">
               <h3 className="font-bold mb-1">Error processing recommendation</h3>
               <p className="text-sm">{error}</p>
            </div>
          )}

          {!loading && !error && result && (
            <div className="space-y-6">
              {/* Pipeline summary header */}
              <div className="flex flex-wrap gap-4 items-center justify-between bg-white px-5 py-3 rounded-lg shadow-sm border border-gray-200">
                <div className="text-sm text-gray-600 flex items-center gap-2">
                  <span className="font-semibold text-gray-800">Pipeline Latency:</span> {result.metadata?.latency_ms}ms
                </div>
                {result.slate_empty_reason && (
                  <div className="text-sm font-semibold text-red-600 bg-red-50 px-3 py-1 rounded border border-red-100">
                    {result.slate_empty_reason}
                  </div>
                )}
                {result.slate_fallback_warning && (
                  <div className="text-sm font-semibold text-orange-600 bg-orange-50 px-3 py-1 rounded border border-orange-100">
                    {result.slate_fallback_warning}
                  </div>
                )}
                {result.metadata?.semantic_fallback && (
                  <div className="text-xs font-bold bg-orange-100 text-orange-800 px-2 py-1 rounded inline-block uppercase tracking-wider">
                     Global Semantic Fallback
                  </div>
                )}
              </div>

              {/* Bundle or Default Slate View */}
              {result.bundle ? (
                 <BundleSection
                    bundle={result.bundle}
                    requestId={result.request_id}
                    metadata={result.metadata}
                    requestedTalent={result.metadata?.extracted_brief_json?.requested_talent}
                 />
              ) : (
                <div className="space-y-4">
                  <h2 className="text-2xl font-bold text-gray-800 border-b pb-2 mb-4">Recommended Titles</h2>
                  {result.slate?.length > 0 ? (
                    result.slate.map((candidate: any, idx: number) => (
                      <RecommendationCard
                         requestId={result.request_id}
                         key={candidate.title_id || idx}
                         candidate={candidate}
                         metadata={result.metadata}
                         requestedTalent={result.metadata?.extracted_brief_json?.requested_talent}
                         nearestCompetitorScore={result.slate[idx + 1]?.final_score}
                      />
                    ))
                  ) : (
                    <div className="bg-white p-8 text-center rounded-lg shadow border border-gray-200">
                      <p className="text-lg text-gray-600">No content qualified for recommendation.</p>
                      <p className="text-sm text-gray-400 mt-2">See exactly why below.</p>
                    </div>
                  )}
                </div>
              )}

              {/* Why Not Section */}
              <WhyNotSection
                rejections={result.bundle?.rejected_candidates || []}
                exclusions={result.metadata?.rights_exclusions || []}
                contentExclusions={result.metadata?.content_exclusions || []}
                totals={{
                  evaluated: (result.metadata?.titles_after_rights_filter || 0) + (result.metadata?.rights_exclusions?.length || 0),
                  rightsEligible: result.metadata?.titles_after_rights_filter || 0,
                  contentQualified: result.metadata?.titles_after_semantic_search || 0,
                  selected: result.slate?.length || 0
                }}
              />
            </div>
          )}

          {!loading && !error && !result && (
            <div className="flex items-center justify-center h-64 bg-gray-50 rounded-lg border-2 border-dashed border-gray-300">
               <p className="text-gray-500 font-medium">Submit a request to generate a recommendation slate.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
