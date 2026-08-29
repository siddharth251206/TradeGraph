import React from 'react';

export default function BuyerRequestSummary({ brief, mode }: { brief: any, mode: 'transcript' | 'brief' }) {
  if (!brief) return null;

  return (
    <div className="mt-8 pt-6 border-t border-gray-200">
      <h4 className="text-sm font-bold text-gray-500 uppercase tracking-wider mb-3">
        {mode === 'transcript' ? 'Extracted Requirements from Transcript' : 'Supplied Structured Brief'}
      </h4>
      <div className="bg-blue-50 border border-blue-100 p-4 rounded-lg shadow-sm">
        <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
          {brief.territory && (
            <div>
              <dt className="text-gray-500 text-xs font-semibold uppercase">Territory</dt>
              <dd className="font-medium text-gray-900">{brief.territory}</dd>
            </div>
          )}
          {brief.platform && (
            <div>
              <dt className="text-gray-500 text-xs font-semibold uppercase">Platform</dt>
              <dd className="font-medium text-gray-900">{brief.platform}</dd>
            </div>
          )}
          {brief.budget_max && (
            <div>
              <dt className="text-gray-500 text-xs font-semibold uppercase">Budget Cap</dt>
              <dd className="font-medium text-gray-900">{brief.budget_max.toLocaleString()} {brief.budget_currency || 'USD'}</dd>
            </div>
          )}
          {brief.genres && brief.genres.length > 0 && (
            <div className="col-span-2">
              <dt className="text-gray-500 text-xs font-semibold uppercase">Genres</dt>
              <dd className="font-medium text-gray-900">{brief.genres.join(', ')}</dd>
            </div>
          )}
          {brief.requested_talent && brief.requested_talent.length > 0 && (
            <div className="col-span-2">
              <dt className="text-gray-500 text-xs font-semibold uppercase">Requested Talent</dt>
              <dd className="font-medium text-gray-900">{brief.requested_talent.join(', ')}</dd>
            </div>
          )}
          {brief.negative_preferences && brief.negative_preferences.length > 0 && (
            <div className="col-span-2">
              <dt className="text-gray-500 text-xs font-semibold uppercase">Negative Preferences</dt>
              <dd className="font-medium text-red-600">{brief.negative_preferences.join(', ')}</dd>
            </div>
          )}
          {brief.bundle_intent && (
            <div className="col-span-2">
              <dt className="text-gray-500 text-xs font-semibold uppercase">Bundle Intent</dt>
              <dd className="font-medium text-purple-700 bg-purple-100 inline-block px-2 py-0.5 rounded text-xs mt-1">
                Requested Package
              </dd>
            </div>
          )}
        </dl>
      </div>
    </div>
  );
}
