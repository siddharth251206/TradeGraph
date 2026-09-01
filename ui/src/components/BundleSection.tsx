import React from 'react';
import RecommendationCard from './RecommendationCard';

export default function BundleSection({ bundle, metadata, requestedTalent, requestId }: { bundle: any, metadata?: any, requestedTalent?: string[], requestId?: string }) {
  if (!bundle) return null;

  return (
    <div className="space-y-6">
       <div className="bg-gradient-to-r from-blue-900 to-indigo-900 rounded-lg p-6 text-white shadow-lg">
          <div className="flex justify-between items-start mb-4">
             <div>
                <h2 className="text-2xl font-bold mb-1">Recommended Package</h2>
                <span className="text-blue-200 text-sm font-medium uppercase tracking-widest block mb-2">{bundle.selection_mode || 'Strategic Bundle'} Mode</span>
             </div>
             <div className="text-right">
                <div className="bg-white/10 px-4 py-2 rounded-lg backdrop-blur">
                   <div className="text-xs text-blue-200 uppercase tracking-wider mb-1">Total Package Price</div>
                   <div className="text-2xl font-bold">
                     ${bundle.total_price?.toLocaleString()} {bundle.currency}
                   </div>
                   {bundle.budget_cap && (
                     <div className="text-xs text-blue-200 mt-1">
                        Cap: ${bundle.budget_cap.toLocaleString()} | Unused: ${(bundle.budget_cap - bundle.total_price).toLocaleString()}
                     </div>
                   )}
                </div>
             </div>
          </div>

          <div className="bg-white/10 p-4 rounded-lg mt-4 border border-white/20">
             <h3 className="text-sm font-bold uppercase tracking-wider text-blue-200 mb-2">Package Investment Rationale</h3>
             <p className="text-sm leading-relaxed">{bundle.rationale || 'Engine rationale not provided.'}</p>

             {bundle.bundle_pitch && bundle.bundle_pitch.length > 0 && (
               <div className="mt-3">
                  <h4 className="text-xs font-bold text-blue-300 uppercase tracking-wider mb-1">How I&apos;d Pitch This Package</h4>
                  <ul className="space-y-1">
                    {bundle.bundle_pitch.map((pitch: string, idx: number) => (
                      <li key={idx} className="text-sm text-white flex items-start">
                        <span className="mr-2 text-blue-400 font-bold">→</span>
                        <span>{pitch}</span>
                      </li>
                    ))}
                  </ul>
               </div>
             )}
          </div>
       </div>

       <div className="space-y-4">
          <h3 className="text-xl font-bold text-gray-800 border-b pb-2">Package Titles</h3>
          {bundle.titles?.map((candidate: any, idx: number) => (
             <RecommendationCard
                key={candidate.title_id || idx}
                requestId={requestId}
                candidate={candidate}
                metadata={metadata}
                requestedTalent={requestedTalent}
             />
          ))}
       </div>
    </div>
  );
}
