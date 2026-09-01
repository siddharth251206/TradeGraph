import React from 'react';

export default function WhyNotSection({ rejections, exclusions, contentExclusions, totals }: { rejections: any[], exclusions: any[], contentExclusions?: any[], totals: any }) {
  if (rejections.length === 0 && exclusions.length === 0 && (!contentExclusions || contentExclusions.length === 0)) return null;

  const topExclusions = exclusions.slice(0, 8);
  const topRejections = rejections.slice(0, 8);
  const topContentExclusions = (contentExclusions || []).slice(0, 8);

  return (
    <div className="bg-gray-50 rounded-lg p-6 w-full border border-gray-200 mt-8">
      <h3 className="text-xl font-semibold text-gray-900 mb-4">Why Not These?</h3>

      <div className="mb-6 flex gap-4 text-sm">
         <div className="bg-white px-3 py-2 border rounded shadow-sm">
           <div className="font-bold text-gray-800 text-lg">{totals.evaluated}</div>
           <div className="text-gray-500 uppercase tracking-widest text-xs">Evaluated</div>
         </div>
         <div className="bg-white px-3 py-2 border rounded shadow-sm">
           <div className="font-bold text-gray-800 text-lg">{totals.rightsEligible}</div>
           <div className="text-gray-500 uppercase tracking-widest text-xs">Rights Eligible</div>
         </div>
         <div className="bg-white px-3 py-2 border rounded shadow-sm">
           <div className="font-bold text-gray-800 text-lg">{totals.contentQualified}</div>
           <div className="text-gray-500 uppercase tracking-widest text-xs">Content Qualified</div>
         </div>
         <div className="bg-white px-3 py-2 border rounded shadow-sm">
           <div className="font-bold text-gray-800 text-lg">{totals.selected}</div>
           <div className="text-gray-500 uppercase tracking-widest text-xs">Selected</div>
         </div>
      </div>

      <div className={`grid grid-cols-1 ${topContentExclusions.length > 0 ? 'md:grid-cols-3' : 'md:grid-cols-2'} gap-8`}>
        <div>
           <h4 className="font-bold text-gray-600 uppercase tracking-wider text-sm mb-3 border-b pb-2">Rights/Legal Constraints</h4>
           {topExclusions.length > 0 ? (
             <ul className="space-y-3">
               {topExclusions.map((exl, i) => (
                 <li key={i} className="text-sm">
                   <div className="font-semibold text-gray-800">{exl.title || exl.title_name || `Title ID ${exl.title_id}`}</div>
                   <div className="text-red-700 bg-red-50 p-1.5 rounded inline-block mt-1">[X] {exl.reason}</div>
                 </li>
               ))}
             </ul>
           ) : (
             <div className="text-sm text-gray-500 italic">No rights exclusions.</div>
           )}
        </div>

        {topContentExclusions.length > 0 && (
          <div>
            <h4 className="font-bold text-gray-600 uppercase tracking-wider text-sm mb-3 border-b pb-2">Content/Preference Gates</h4>
            <ul className="space-y-3">
              {topContentExclusions.map((exl, i) => (
                <li key={i} className="text-sm">
                  <div className="font-semibold text-gray-800">{exl.title_name || `Title ID ${exl.title_id}`}</div>
                  <div className="text-purple-700 bg-purple-50 p-1.5 rounded inline-block mt-1">[X] {exl.reason}</div>
                </li>
              ))}
            </ul>
          </div>
        )}

        <div>
           <h4 className="font-bold text-gray-600 uppercase tracking-wider text-sm mb-3 border-b pb-2">Business/Bundle Constraints</h4>
           {topRejections.length > 0 ? (
             <ul className="space-y-3">
                {topRejections.map((rej, i) => (
                  <li key={i} className="text-sm">
                    <div className="font-semibold text-gray-800">{rej.title || rej.title_name || `Title ID ${rej.title_id}`}</div>
                    <div className="text-orange-700 bg-orange-50 p-1.5 rounded inline-block mt-1">[X] {rej.reason || 'Not disclosed by engine'}</div>
                    {rej.final_score !== undefined && rej.final_score !== null && rej.final_score > 0 && (
                      <div className="flex items-center gap-2 mt-1.5">
                        <div className="text-xs text-gray-500">Score reached: {rej.final_score.toFixed(3)}</div>
                        <div className="h-1.5 w-24 bg-gray-200 rounded-full overflow-hidden">
                          <div
                            className="h-full bg-amber-500 rounded-full"
                            style={{ width: `${Math.min(rej.final_score * 100, 100)}%` }}
                          />
                        </div>
                      </div>
                    )}
                  </li>
                ))}
             </ul>
           ) : (
             <div className="text-sm text-gray-500 italic">No content or bundle rejections.</div>
           )}
        </div>
      </div>
    </div>
  );
}
