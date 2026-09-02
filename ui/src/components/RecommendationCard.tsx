import React, { useState } from 'react';

export default function RecommendationCard({ candidate, metadata, requestedTalent, nearestCompetitorScore, requestId }: { candidate: any, metadata?: any, requestedTalent?: string[], nearestCompetitorScore?: number, requestId?: string }) {
  const [feedbackState, setFeedbackState] = useState<string | null>(null);
  const [showEvidence, setShowEvidence] = useState(false);

  const submitFeedback = async (type: string) => {
    if (!requestId) return alert("No request ID available");
    try {
      setFeedbackState("Submitting...");
      const res = await fetch("http://localhost:8000/api/v1/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          request_id: requestId,
          title_id: candidate.title_id,
          feedback_type: type,
          note: "Submitted from Next.js UI"
        })
      });
      if (!res.ok) throw new Error("Failed");
      setFeedbackState(type);
    } catch(e) {
      alert("Feedback failed");
      setFeedbackState(null);
    }
  };


  const isMock = candidate.rights_data_type?.includes('Mock');
  const roleColors: Record<string, string> = {
    anchor: 'bg-blue-100 text-blue-800 border-blue-200',
    direct_match: 'bg-green-100 text-green-800 border-green-200',
    partial_match: 'bg-yellow-100 text-yellow-800 border-yellow-200',
    filler: 'bg-gray-100 text-gray-800 border-gray-200',
    exploration: 'bg-purple-100 text-purple-800 border-purple-200',
  };
  const roleClass = roleColors[candidate.slate_role] || 'bg-gray-100 text-gray-800';

  return (
    <div className="bg-white rounded-lg shadow border border-gray-200 p-5 w-full flex flex-col gap-4">
      {/* Header section */}
      <div className="flex justify-between items-start">
        <div>
          <h3 className="text-xl font-semibold text-gray-900">
            {candidate.title} <span className="text-gray-400 text-sm font-normal">({candidate.release_year || 'Unknown'})</span>
          </h3>
          <div className="flex gap-2 flex-wrap mt-2">
            <span className="px-2 py-0.5 rounded text-xs font-bold bg-black text-white">
              Rank #{candidate.rank}
            </span>
            <span className={`px-2 auto py-0.5 rounded text-xs font-semibold uppercase tracking-wide border ${roleClass}`}>
              Role: {candidate.slate_role?.replace('_', ' ')}
            </span>
            <span className="px-2 py-0.5 rounded text-xs font-semibold bg-gray-100 text-gray-700 border border-gray-200">
              Score: {candidate.final_score.toFixed(3)}
            </span>
            {nearestCompetitorScore !== undefined && (
              <span className="px-2 py-0.5 rounded text-xs font-medium text-gray-500 border border-transparent" title="Score advantage over the next ranked title">
                Advantage: +{(candidate.final_score - nearestCompetitorScore).toFixed(3)}
              </span>
            )}
            {candidate.price !== null && (
              <span className="px-2 py-0.5 rounded text-xs font-semibold bg-yellow-50 text-yellow-800 border border-yellow-200">
                {candidate.price.toLocaleString()} {candidate.currency || 'USD'}
              </span>
            )}
            {candidate.rights_timing_status === 'AVAILABLE_NOW' && (
              <span className="px-2 py-0.5 rounded text-xs font-semibold bg-green-50 text-green-700 border border-green-200">
                ✓ Available now {isMock && <span className="font-bold ml-1">MOCK</span>}
              </span>
            )}
            {candidate.rights_timing_status === 'EXPIRING_SOON' && (
              <span className="px-2 py-0.5 rounded text-xs font-semibold bg-orange-50 text-orange-700 border border-orange-200">
                ⚠ Expiring soon — {candidate.days_until_expiry} days remaining {isMock && <span className="font-bold ml-1">MOCK</span>}
              </span>
            )}
            {candidate.rights_timing_status === 'FUTURE' && (
              <span className="px-2 py-0.5 rounded text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200">
                📅 {candidate.rights_display_status || 'Available in future'} {isMock && <span className="font-bold ml-1">MOCK</span>}
              </span>
            )}
            {candidate.rights_timing_status === 'UNAVAILABLE' && (
              <span className="px-2 py-0.5 rounded text-xs font-semibold bg-red-50 text-red-700 border border-red-200">
                ✕ Not available {isMock && <span className="font-bold ml-1">MOCK</span>}
              </span>
            )}
            {!['AVAILABLE_NOW', 'EXPIRING_SOON', 'FUTURE', 'UNAVAILABLE'].includes(candidate.rights_timing_status) && (
              <span className={`px-2 py-0.5 rounded text-xs font-semibold border ${isMock ? 'bg-orange-50 text-orange-700 border-orange-200' : 'bg-gray-100 text-gray-700'}`}>
                Rights: {candidate.rights_display_status || candidate.rights_timing_status || 'Unknown'} {isMock && <span className="font-bold ml-1">MOCK</span>}
              </span>
            )}
            <span className="px-2 py-0.5 rounded text-xs font-semibold bg-purple-50 text-purple-800 border border-purple-200">
              Demand: {candidate.score_breakdown?.demand_velocity?.toFixed(2)}
            </span>
          </div>
        </div>
      </div>
      {/* Title Metadata */}
      <div className="flex flex-wrap gap-2 text-xs">
        {candidate.language && (
          <span className="bg-gray-100 text-gray-700 px-2 py-0.5 rounded border border-gray-200">🌐 {candidate.language}</span>
        )}
        {candidate.genres?.map((g: string) => (
          <span key={g} className="bg-gray-100 text-gray-700 px-2 py-0.5 rounded border border-gray-200">{g}</span>
        ))}
        {candidate.cast?.length > 0 && (
          <span className="bg-gray-100 text-gray-700 px-2 py-0.5 rounded border border-gray-200">🎬 {candidate.cast.slice(0, 3).join(', ')}</span>
        )}
        {candidate.directors?.length > 0 && (
          <span className="bg-gray-100 text-gray-700 px-2 py-0.5 rounded border border-gray-200">🎥 Dir: {candidate.directors.join(', ')}</span>
        )}
      </div>

      {candidate.headline && (
        <div className="text-lg font-medium text-gray-800 border-l-4 border-blue-500 pl-3 py-1 mt-3">
          {candidate.headline}
        </div>
      )}

      <details className="group border-t border-gray-100 mt-4 pt-4 [&_summary::-webkit-details-marker]:hidden">
        <summary className="cursor-pointer list-none select-none outline-none flex justify-between items-center text-gray-500 hover:text-gray-800 transition-colors">
          <span className="text-xs font-bold uppercase tracking-wider">View Detailed Breakdown (Why Rank, Scoring, Pitch)</span>
          <div className="text-gray-400 group-open:rotate-180 transition-transform">
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" /></svg>
          </div>
        </summary>
        
        <div className="mt-4 space-y-4">
          
          {/* Rank Reason — why this title beats the next one */}
          {candidate.rank_reason && candidate.rank_reason.length > 0 && candidate.rank_reason[0] !== 'Lowest ranked in slate' && (
            <div className="bg-indigo-50 border border-indigo-100 p-3 rounded-md">
              <h4 className="text-xs font-bold text-indigo-800 uppercase tracking-wider mb-1">Why Rank #{candidate.rank} over #{candidate.rank + 1}</h4>
              <div className="flex flex-wrap gap-2">
                {candidate.rank_reason.map((reason: string, idx: number) => (
                  <span key={idx} className="text-xs bg-indigo-100 text-indigo-800 px-2 py-1 rounded font-medium border border-indigo-200">
                    {reason}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Factor-by-Factor Scoring Breakdown */}
          {candidate.factor_explanations && candidate.factor_explanations.length > 0 && (
            <div className="border border-gray-200 rounded-lg overflow-hidden">
              <div className="bg-gray-50 px-4 py-2 border-b border-gray-200">
                <h4 className="text-xs font-bold text-gray-600 uppercase tracking-wider">Scoring Breakdown — Why This Score?</h4>
                <div className="flex gap-4 mt-1 text-xs text-gray-500">
                  <span>Relevance: <strong className="text-blue-700">{candidate.score_breakdown?.relevance_score?.toFixed(4)}</strong></span>
                  <span>Commercial: <strong className="text-green-700">{candidate.score_breakdown?.commercial_score?.toFixed(4)}</strong></span>
                  <span>Final: <strong className="text-gray-900">{candidate.final_score?.toFixed(4)}</strong></span>
                </div>
              </div>
              <div className="divide-y divide-gray-100 bg-white">
            {candidate.factor_explanations.map((fe: any, idx: number) => {
              const labelColors: Record<string, string> = {
                'Perfect Match': 'bg-green-100 text-green-800 border-green-200',
                'Strong Fit': 'bg-green-100 text-green-800 border-green-200',
                'Match Found': 'bg-green-100 text-green-800 border-green-200',
                'Exact Match': 'bg-green-100 text-green-800 border-green-200',
                'High Demand': 'bg-green-100 text-green-800 border-green-200',
                'A-List': 'bg-green-100 text-green-800 border-green-200',
                'Fully Ready': 'bg-green-100 text-green-800 border-green-200',
                'Strong Fit ': 'bg-green-100 text-green-800 border-green-200',
                'Comfortable': 'bg-green-100 text-green-800 border-green-200',
                'Good Fit': 'bg-blue-100 text-blue-800 border-blue-200',
                'Partial Match': 'bg-yellow-100 text-yellow-800 border-yellow-200',
                'Moderate Demand': 'bg-yellow-100 text-yellow-800 border-yellow-200',
                'Known Talent': 'bg-yellow-100 text-yellow-800 border-yellow-200',
                'Subtitles Only': 'bg-yellow-100 text-yellow-800 border-yellow-200',
                'Dubbing Ready': 'bg-yellow-100 text-yellow-800 border-yellow-200',
                'Dubbing Available': 'bg-yellow-100 text-yellow-800 border-yellow-200',
                'Moderate Fit': 'bg-yellow-100 text-yellow-800 border-yellow-200',
                'Tight': 'bg-yellow-100 text-yellow-800 border-yellow-200',
                'No Match': 'bg-red-100 text-red-800 border-red-200',
                'Poor Fit': 'bg-red-100 text-red-800 border-red-200',
                'Low Demand': 'bg-red-100 text-red-800 border-red-200',
                'Low Fit': 'bg-red-100 text-red-800 border-red-200',
                'Over Budget': 'bg-red-100 text-red-800 border-red-200',
                'Language Mismatch': 'bg-red-100 text-red-800 border-red-200',
                'Not Localized': 'bg-red-100 text-red-800 border-red-200',
                'Cold Start': 'bg-gray-100 text-gray-600 border-gray-200',
                'No Data': 'bg-gray-100 text-gray-600 border-gray-200',
                'No Preference': 'bg-gray-100 text-gray-600 border-gray-200',
                'Not Requested': 'bg-gray-100 text-gray-600 border-gray-200',
                'Unknown Price': 'bg-gray-100 text-gray-600 border-gray-200',
                'No Budget Set': 'bg-gray-100 text-gray-600 border-gray-200',
                'Fallback': 'bg-orange-100 text-orange-800 border-orange-200',
                'Emerging': 'bg-gray-100 text-gray-600 border-gray-200',
                'Weak Match': 'bg-orange-100 text-orange-800 border-orange-200',
                'Marginal': 'bg-orange-100 text-orange-800 border-orange-200',
                'Subtitles Available': 'bg-yellow-100 text-yellow-800 border-yellow-200',
              };
              const colorClass = labelColors[fe.label] || 'bg-gray-100 text-gray-700 border-gray-200';
              const barWidth = Math.min(Math.max(fe.score * 100, 2), 100);
              const barColor = fe.score >= 0.7 ? 'bg-green-500' : fe.score >= 0.4 ? 'bg-yellow-500' : 'bg-red-400';

              // Determine if this is a relevance or commercial factor
              const relevanceFactors = ['Genre Match', 'Semantic Match', 'Talent Match', 'Language Match'];
              const isRelevance = relevanceFactors.includes(fe.factor);

              return (
                <div key={idx} className="px-4 py-2.5 flex items-start gap-3 hover:bg-gray-50 transition-colors">
                  {/* Factor name + tier badge */}
                  <div className="w-32 flex-shrink-0">
                    <div className="text-xs font-semibold text-gray-800">{fe.factor}</div>
                    <span className={`text-[10px] px-1 py-0.5 rounded mt-0.5 inline-block ${isRelevance ? 'bg-blue-50 text-blue-600' : 'bg-green-50 text-green-600'}`}>
                      {isRelevance ? 'Relevance' : 'Commercial'}
                    </span>
                  </div>

                  {/* Score bar */}
                  <div className="w-20 flex-shrink-0 pt-1">
                    <div className="flex items-center gap-1.5">
                      <div className="w-full bg-gray-200 rounded-full h-1.5">
                        <div className={`h-1.5 rounded-full ${barColor}`} style={{ width: `${barWidth}%` }} />
                      </div>
                      <span className="text-xs font-mono font-bold text-gray-700 w-8 text-right">{fe.score.toFixed(2)}</span>
                    </div>
                  </div>

                  {/* Label badge */}
                  <div className="w-28 flex-shrink-0">
                    <span className={`text-[11px] px-2 py-0.5 rounded font-semibold border ${colorClass}`}>
                      {fe.label}
                    </span>
                  </div>

                  {/* Reason */}
                  <div className="flex-1 text-xs text-gray-600 leading-relaxed">
                    {fe.reason}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Talent Match (if applicable) */}
      {requestedTalent && requestedTalent.length > 0 && (
        <div className="bg-blue-50 border border-blue-100 p-3 rounded-md mt-2">
          <h4 className="text-xs font-bold text-blue-800 uppercase tracking-wider mb-2">Talent Match</h4>
          <div className="grid grid-cols-3 gap-2 text-sm text-blue-900">
            <div>
              <span className="font-semibold block text-xs text-blue-700 uppercase">Requested</span>
              {requestedTalent.join(', ')}
            </div>
            <div>
              <span className="font-semibold block text-xs text-blue-700 uppercase">Matched</span>
              {candidate.matched_talent && candidate.matched_talent.length > 0
                ? candidate.matched_talent.join(', ')
                : 'None'}
            </div>
            <div>
              <span className="font-semibold block text-xs text-blue-700 uppercase">Result</span>
              {candidate.talent_match > 0.0 ? (
                <span className="bg-green-100 text-green-800 px-2 py-0.5 rounded font-bold border border-green-200">MATCH</span>
              ) : (
                <span className="bg-red-100 text-red-800 px-2 py-0.5 rounded font-bold border border-red-200">NO MATCH</span>
              )}
            </div>
          </div>
          {metadata?.talent_match_type && (
             <div className="text-xs text-blue-700 mt-2">
               Match Type: <span className="font-semibold">{metadata.talent_match_type}</span>
             </div>
          )}
        </div>
      )}

      {/* Main explanation / Selling Points section */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mt-4">
        {/* Fallback to legacy explanations if no structured pitch */}
        {(!candidate.seller_pitch || Array.isArray(candidate.seller_pitch)) && (
          <div>
            <h4 className="text-sm font-bold text-gray-500 uppercase tracking-wider mb-2">Why this title?</h4>
            <ul className="space-y-1">
              {candidate.explanations?.map((exp: string, idx: number) => {
                const isWarning = exp.toLowerCase().includes('fallback') || exp.toLowerCase().includes('unavailable');
                return (
                  <li key={idx} className={`text-sm flex items-start ${isWarning ? 'text-red-700' : 'text-gray-700'}`}>
                    <span className="mr-2 mt-0.5">•</span>
                    <span>{exp}</span>
                  </li>
                );
              })}
            </ul>
          </div>
        )}

        {/* Structured Seller Pitch (New API) */}
        {candidate.seller_pitch && !Array.isArray(candidate.seller_pitch) && (
          <>
            <div>
              <h4 className="text-sm font-bold text-gray-500 uppercase tracking-wider mb-2">Why This / How To Pitch</h4>
              {candidate.seller_pitch.why_this_title && (
                <div className="mb-3 text-sm text-gray-800 font-medium bg-blue-50 p-2 rounded border border-blue-100">
                  {candidate.seller_pitch.why_this_title}
                </div>
              )}
              {candidate.seller_pitch.selling_points && candidate.seller_pitch.selling_points.length > 0 && (
                <ul className="space-y-1 mt-2">
                  {candidate.seller_pitch.selling_points.map((pitch: string, idx: number) => (
                    <li key={idx} className="text-sm text-gray-700 flex items-start">
                      <span className="mr-2 mt-0.5 text-blue-500 font-bold">+</span>
                      <span>{pitch}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
            
            {/* Structured Caveats */}
            {candidate.seller_pitch.caveats && candidate.seller_pitch.caveats.length > 0 && (
              <div>
                <h4 className="text-sm font-bold text-gray-500 uppercase tracking-wider mb-2">What To Disclose</h4>
                <div className="bg-red-50 p-3 rounded-md border border-red-100">
                  <ul className="space-y-2 text-sm text-red-800">
                    {candidate.seller_pitch.caveats.map((caveat: string, idx: number) => (
                      <li key={idx} className="flex items-start">
                        <span className="mr-2 mt-0.5 font-bold text-red-600">!</span>
                        <span>{caveat}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            )}
          </>
        )}

        {/* Backward Compatibility for Array seller_pitch */}
        {candidate.seller_pitch && Array.isArray(candidate.seller_pitch) && candidate.seller_pitch.length > 0 && (
          <div>
             <h4 className="text-sm font-bold text-gray-500 uppercase tracking-wider mb-2">How I&apos;d Pitch This</h4>
             <ul className="space-y-1">
                {candidate.seller_pitch.map((pitch: string, idx: number) => (
                  <li key={idx} className="text-sm text-gray-700 flex items-start">
                    <span className="mr-2 mt-0.5 text-blue-500 font-bold">+</span>
                    <span>{pitch}</span>
                  </li>
                ))}
             </ul>
          </div>
        )}
      </div>

      {/* Legacy Caveats (Fallback / Forensic) */}
      {(!candidate.seller_pitch || Array.isArray(candidate.seller_pitch) || !candidate.seller_pitch.caveats?.length) && (candidate.semantic_fallback || candidate.demand_is_fallback || candidate.buyer_fit_is_fallback || isMock) && (
        <div className="bg-red-50 p-3 rounded-md border border-red-100 mt-2">
           <h4 className="text-xs font-bold text-red-800 uppercase tracking-wider mb-1">Caveats to Disclose (Telemetry)</h4>
           <div className="flex flex-col gap-1 text-xs text-red-700">
              {candidate.semantic_fallback && <p>• Semantic matching is currently using fallback data, not genuine similarity.</p>}
              {candidate.demand_is_fallback && <p>• Demand signal is global; territory-specific demand is unavailable.</p>}
              {candidate.buyer_fit_is_fallback && <p>• Buyer fit is using default fallback.</p>}
              {isMock && <p>• Rights are MOCK/DEVELOPMENT DATA and require commercial confirmation.</p>}
           </div>
        </div>
      )}

      {/* Expandable Forensic Evidence */}
      <div className="mt-2 text-sm">
        <button
          onClick={() => setShowEvidence(!showEvidence)}
          className="text-gray-500 hover:text-gray-800 underline underline-offset-2 decoration-dotted font-medium text-xs transition-colors"
        >
          {showEvidence ? 'Hide forensic evidence' : 'Why did the engine choose this? (View rights evidence & scores)'}
        </button>

        {showEvidence && (
          <div className="mt-3 p-4 bg-gray-50 rounded-md border border-gray-200 text-xs font-mono overflow-auto max-h-64">
            <h5 className="font-bold text-gray-700 mb-2">SCORE BREAKDOWN</h5>
            <pre className="text-gray-600 mb-4">{JSON.stringify(candidate.score_breakdown, null, 2)}</pre>

            <h5 className="font-bold text-gray-700 mb-2">TALENT MATCH TELEMENTRY</h5>
            <p>Score Match: {candidate.talent_match}</p>
            <p>Matched: {candidate.matched_talent?.join(', ') || 'None'}</p>
            <p>Unmatched: {candidate.unmatched_talent?.join(', ') || 'None'}</p>

            <h5 className="font-bold text-gray-700 mb-2 mt-4">RIGHTS LINEAGE</h5>
            <p>Title: {candidate.title}</p>
            <p>Title ID: {candidate.title_id}</p>
            <p>RightsUnit ID: {candidate.rights_unit_id}</p>
            <p>RightsAvailability ID: {candidate.rights_availability_id}</p>
            <p>Rights data type: {candidate.rights_data_type}</p>
            <p>Territory: {candidate.rights_territory || 'Unverified'}</p>
            <p>Platform: {metadata?.extracted_brief_json?.platform || 'Unverified'}</p>
            <p>Exclusivity: {candidate.rights_exclusivity || 'Unknown'}</p>
            <p>Language: {candidate.rights_language || 'Any'}</p>
            <p>Availability start: {candidate.avail_window_start || 'Unknown'}</p>
            <p>Availability end: {candidate.avail_window_end || 'Unknown'}</p>
            <p>Rights timing status: {candidate.rights_timing_status}</p>

            <h5 className="font-bold text-gray-700 mb-2 mt-4">FLAGS</h5>
            <p>semantic_fallback: {candidate.semantic_fallback ? 'true' : 'false'}</p>
            <p>demand_is_fallback: {candidate.demand_is_fallback ? 'true' : 'false'}</p>
            <p>buyer_fit_is_fallback: {candidate.buyer_fit_is_fallback ? 'true' : 'false'}</p>
          </div>
        )}
      </div>
      
        </div> {/* End of inner space-y-4 div */}
      </details>

      {/* Feedback Actions */}
      <div className="mt-4 pt-4 border-t border-gray-200">
        {feedbackState ? (
          <div className="text-sm text-green-700 font-bold bg-green-50 p-2 rounded border border-green-200 inline-block">
            Feedback recorded: {feedbackState}
          </div>
        ) : (
          <div className="flex gap-2">
            <button onClick={() => submitFeedback('thumbs_up')} className="px-3 py-1.5 text-sm bg-gray-100 hover:bg-gray-200 border rounded flex items-center gap-1">👍 Good Fit</button>
            <button onClick={() => submitFeedback('thumbs_down')} className="px-3 py-1.5 text-sm bg-gray-100 hover:bg-gray-200 border rounded flex items-center gap-1">👎 Bad Fit</button>
            <button onClick={() => submitFeedback('accepted')} className="px-3 py-1.5 text-sm bg-green-100 hover:bg-green-200 text-green-800 border border-green-200 rounded font-semibold ml-auto">Accept Title</button>
            <button onClick={() => submitFeedback('rejected')} className="px-3 py-1.5 text-sm bg-red-100 hover:bg-red-200 text-red-800 border border-red-200 rounded font-semibold">Reject Title</button>
          </div>
        )}
      </div>

    </div>
  );
}


