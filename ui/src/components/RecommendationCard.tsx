import React, { useState } from 'react';

export default function RecommendationCard({ candidate, metadata, requestedTalent, nearestCompetitorScore }: { candidate: any, metadata?: any, requestedTalent?: string[], nearestCompetitorScore?: number }) {
  const [showEvidence, setShowEvidence] = useState(false);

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

      {candidate.headline && (
        <div className="text-lg font-medium text-gray-800 border-l-4 border-blue-500 pl-3 py-1">
          {candidate.headline}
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
    </div>
  );
}


