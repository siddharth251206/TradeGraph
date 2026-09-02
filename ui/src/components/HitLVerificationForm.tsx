import React, { useState } from "react";

export default function HitLVerificationForm({ extractedBrief, onApprove, onCancel }: { extractedBrief: any, onApprove: (brief: any) => void, onCancel: () => void }) {
  const rawBrief = extractedBrief?.structured_brief || extractedBrief || {};
  const [brief, setBrief] = useState(rawBrief);
  const provenance = rawBrief?.provenance || {};

  const handleChange = (field: string, value: any) => {
    setBrief((prev: any) => ({ ...prev, [field]: value }));
  };

  const getTag = (field: string) => {
    const p = provenance[field];
    if (p === "EXPLICIT") return <span className="ml-2 text-[10px] bg-blue-100 text-blue-800 px-1.5 py-0.5 rounded uppercase font-bold">Explicit</span>;
    if (p === "INFERRED") return <span className="ml-2 text-[10px] bg-yellow-100 text-yellow-800 px-1.5 py-0.5 rounded uppercase font-bold">Inferred</span>;
    return null;
  };

  return (
    <div className="mt-6 border-t border-gray-200 pt-6">
      <h3 className="font-bold text-lg text-gray-800 mb-2">Verify Extraction (Human-in-the-Loop)</h3>
      <p className="text-sm text-gray-600 mb-4">The LLM extracted the following parameters. Please verify and edit before running the pipeline.</p>
      
      <div className="space-y-4">
        <div>
          <label className="block text-sm font-semibold mb-1">Territory {getTag("territory")}</label>
          <input type="text" value={brief.territory || ""} onChange={e => handleChange("territory", e.target.value)} className="w-full p-2 border rounded" />
        </div>
        <div>
          <label className="block text-sm font-semibold mb-1">Platform {getTag("platform")}</label>
          <select value={brief.platform || ""} onChange={e => handleChange("platform", e.target.value)} className="w-full p-2 border rounded">
            <option value="">Any</option>
            <option value="SVOD">SVOD</option>
            <option value="AVOD">AVOD</option>
            <option value="TVOD">TVOD</option>
            <option value="LINEAR">LINEAR</option>
            <option value="PAY_TV">PAY_TV</option>
            <option value="THEATRICAL">THEATRICAL</option>
            <option value="FAST">FAST</option>
            {brief.platform && !["", "SVOD", "AVOD", "TVOD", "LINEAR", "PAY_TV", "THEATRICAL", "FAST"].includes(brief.platform) && (
              <option value={brief.platform}>{brief.platform} (Invalid)</option>
            )}
          </select>
        </div>
        <div>
          <label className="block text-sm font-semibold mb-1">Genres (comma separated) {getTag("genres")}</label>
          <input type="text" value={(brief.genres || []).join(", ")} onChange={e => handleChange("genres", e.target.value.split(",").map(s => s.trim()).filter(Boolean))} className="w-full p-2 border rounded" />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-semibold mb-1">Budget Max {getTag("budget_max")}</label>
            <input type="number" value={brief.budget_max || ""} onChange={e => handleChange("budget_max", e.target.value ? parseFloat(e.target.value) : null)} className="w-full p-2 border rounded" />
          </div>
          <div>
            <label className="block text-sm font-semibold mb-1">Currency {getTag("budget_currency")}</label>
            <input type="text" value={brief.budget_currency || "USD"} onChange={e => handleChange("budget_currency", e.target.value)} className="w-full p-2 border rounded" />
          </div>
        </div>
        <div>
          <label className="block text-sm font-semibold mb-1">Budget Type {getTag("budget_type")}</label>
          <select value={brief.budget_type || ""} onChange={e => handleChange("budget_type", e.target.value)} className="w-full p-2 border rounded">
            <option value="SOFT_TARGET">SOFT_TARGET</option>
            <option value="HARD_CAP">HARD_CAP</option>
          </select>
        </div>

        <div className="grid grid-cols-2 gap-4 mt-4">
          <div>
            <label className="block text-sm font-semibold mb-1">Language {getTag("language")}</label>
            <input type="text" value={brief.language || ""} onChange={e => handleChange("language", e.target.value)} className="w-full p-2 border rounded" />
          </div>
          <div>
            <label className="block text-sm font-semibold mb-1">Exclusivity {getTag("exclusivity")}</label>
            <select value={brief.exclusivity || ""} onChange={e => handleChange("exclusivity", e.target.value)} className="w-full p-2 border rounded">
              <option value="">Any</option>
              <option value="Exclusive">Exclusive</option>
              <option value="Non-Exclusive">Non-Exclusive</option>
            </select>
          </div>
        </div>
        <div className="mt-4">
          <label className="block text-sm font-semibold mb-1">Negative Preferences (comma separated) {getTag("negative_preferences")}</label>
          <input type="text" value={(brief.negative_preferences || []).join(", ")} onChange={e => handleChange("negative_preferences", e.target.value.split(",").map((s: string) => s.trim()).filter(Boolean))} className="w-full p-2 border rounded" />
        </div>
        <div className="mt-4">
          <label className="block text-sm font-semibold mb-1">Requested Talent (comma separated) {getTag("requested_talent")}</label>
          <input type="text" value={(brief.requested_talent || []).join(", ")} onChange={e => handleChange("requested_talent", e.target.value.split(",").map((s: string) => s.trim()).filter(Boolean))} className="w-full p-2 border rounded" />
        </div>
      </div>
      
      <div className="mt-6 flex gap-3">
        <button onClick={onCancel} className="flex-1 bg-gray-200 hover:bg-gray-300 text-gray-800 font-bold py-2 rounded">Cancel</button>
        <button onClick={() => onApprove(brief)} className="flex-1 bg-green-600 hover:bg-green-700 text-white font-bold py-2 rounded">Approve & Recommend</button>
      </div>
    </div>
  );
}
