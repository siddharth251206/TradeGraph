
`async function runVerification() {
`  const resultsDiv = document.getElementById('results');
`  const btn = document.getElementById('run-btn');
`
`  resultsDiv.innerHTML = '<div style="text-align:center; padding:40px; color:var(--text-sub);">Running pipeline...</div>';
`  btn.disabled = true;
`
`  try {
`    const briefData = JSON.parse(document.getElementById('brief-input').value);
`    const res = await fetch('http://127.0.0.1:8002/run_with_verification', {
`      method: 'POST',
`      headers: {'Content-Type': 'application/json'},
`      body: JSON.stringify(briefData)
`    });
`
`    if (!res.ok) {
`      const err = await res.json();
`      resultsDiv.innerHTML = `<div class="error">Error: ${err.error || 'Unknown error'}</div>`;
`      return;
`    }
`
`    const data = await res.json();
`    renderVerification(data);
`  } catch (err) {
`    resultsDiv.innerHTML = `<div class="error">Error: ${err.message}</div>`;
`  } finally {
`    btn.disabled = false;
`  }
`}
`
`function renderVerification(data) {
`  const {slate, brief, weights, funnel, bundle_info} = data;
`
`  let html = `
`    <div class="funnel-card">
`      <div class="section-title">Pipeline Funnel</div>
`      <div class="funnel">
`        <div class="funnel-stage">
`          <div class="funnel-count">${funnel.total_catalog}</div>
`          <div class="funnel-label">Catalog</div>
`        </div>
`        <div class="funnel-arrow">→</div>
`        <div class="funnel-stage">
`          <div class="funnel-count">${funnel.titles_after_rights}</div>
`          <div class="funnel-label">Rights OK</div>
`        </div>
`        <div class="funnel-arrow">→</div>
`        <div class="funnel-stage">
`          <div class="funnel-count">${funnel.titles_after_semantic}</div>
`          <div class="funnel-label">Scored</div>
`        </div>
`        <div class="funnel-arrow">→</div>
`        <div class="funnel-stage">
`          <div class="funnel-count">${slate.length}</div>
`          <div class="funnel-label">Final Slate</div>
`        </div>
`      </div>
`      ${bundle_info ? renderBundle(bundle_info) : ''}
`    </div>
`  `;
`
`  slate.forEach((rec, i) => {
`    const warnings = [];
`    if (rec.semantic_fallback) warnings.push('Semantic search unavailable (neutral fallback)');
`    if (rec.demand_is_fallback) warnings.push('No demand data for this territory (neutral fallback)');
`    if (rec.buyer_fit_is_fallback) warnings.push('No buyer history (cold-start)');
`    if (rec.rights_data_type?.includes('Mock')) warnings.push('Rights data is MOCK/DEVELOPMENT (not commercially confirmed)');
`
`    html += `
`      <div class="rec-card">
`        <div class="rec-title">#${i+1} ${rec.title_name}</div>
`
`        <div class="section">
`          <div class="section-title">Data Provenance</div>
`          <div class="data-grid">
`            ${dataRow('Title ID', rec.title_id)}
`            ${dataRow('Rights Data Type', rec.rights_data_type || 'Unknown')}
`            ${dataRow('Territory', rec.territory || brief.territory)}
`            ${dataRow('Platform', rec.platform || brief.platform)}
`            ${dataRow('Language', rec.rights_language || 'N/A')}
`            ${dataRow('Exclusivity', rec.rights_exclusivity ? 'Yes' : 'No')}
`            ${dataRow('Price', rec.price ? \`\${rec.price} \${rec.currency}\` : 'N/A')}
`            ${dataRow('Rights Status', rec.rights_timing_status)}
`            ${rec.demand_is_territory_specific !== undefined ? dataRow('Demand Territory', rec.demand_is_territory_specific ? (brief.territory || 'Territory') : 'GLOBAL') : ''}
`          </div>
`        </div>
`
`        <div class="section">
`          <div class="section-title">Score Breakdown (Final: ${rec.final_score.toFixed(3)})</div>
`          <table class="score-table">
`            <thead>
`              <tr>
`                <th>Component</th>
`                <th style="text-align:right;">Value</th>
`                <th style="text-align:right;">Weight</th>
`                <th style="text-align:right;">Contribution</th>
`              </tr>
`            </thead>
`            <tbody>
`              ${scoreRow('Semantic', rec.semantic_match, weights.semantic_match, rec.semantic_fallback)}
`              ${scoreRow('Genre', rec.genre_match, weights.genre_match)}
`              ${scoreRow('Language', rec.language_match, weights.language_match)}
`              ${scoreRow('Demand', rec.demand_velocity, weights.demand_velocity, rec.demand_is_fallback)}
`              ${scoreRow('Talent', rec.talent_match, weights.talent_match)}
`              ${scoreRow('Star Power', rec.star_power, weights.star_power)}
`              ${scoreRow('Asset Ready', rec.asset_readiness, weights.asset_readiness)}
`              ${scoreRow('Buyer Fit', rec.buyer_fit, weights.buyer_fit, rec.buyer_fit_is_fallback)}
`              ${scoreRow('Budget Fit', rec.budget_fit, weights.budget_fit, rec.budget_fit_is_fallback)}
`              <tr>
`                <td><strong>FINAL</strong></td>
`                <td></td>
`                <td></td>
`                <td style="text-align:right;"><strong>${rec.final_score.toFixed(3)}</strong></td>
`              </tr>
`            </tbody>
`          </table>
`        </div>
`
`        <div class="section">
`          <div class="section-title">Hard-Gate Status</div>
`          <div class="gates">
`            ${gate('Rights Available', rec.rights_passed)}
`            ${gate('Territory Match', rec.territory_passed)}
`            ${gate('Platform Match', rec.platform_passed)}
`            ${brief.exclusivity ? gate('Exclusivity', rec.exclusivity_passed) : ''}
`            ${brief.language ? gate('Language', rec.language_passed) : ''}
`            ${brief.budget_max ? gate('Budget', rec.budget_passed) : ''}
`            ${brief.negative_preferences && brief.negative_preferences.length ? gate('Negative Prefs', rec.negative_prefs_passed) : ''}
`            ${brief.requested_talent && brief.requested_talent.length ? gate('Talent', rec.talent_passed) : ''}
`          </div>
`        </div>
`
`        <div class="section">
`          <div class="section-title">Ranking & Role</div>
`          <div class="data-grid">
`            ${dataRow('Slate Role', rec.slate_role)}
`            ${dataRow('Rank', \`#\${i+1}\`)}
`            ${rec.matched_talent && rec.matched_talent.length ? dataRow('Matched Talent', rec.matched_talent.join(', ')) : ''}
`          </div>
`        </div>
`
`        ${warnings.length ? \`
`          <div class="warning-box">
`            <strong>⚠ Grounding Warnings</strong>
`            <ul>
`              \${warnings.map(w => \`<li>\${w}</li>\`).join('')}
`            </ul>
`          </div>
`        \` : ''}
`
`        <details>
`          <summary>View Raw Engine Evidence</summary>
`          <pre>${JSON.stringify(rec, null, 2)}</pre>
`        </details>
`      </div>
`    `;
`  });
`
`  document.getElementById('results').innerHTML = html;
`}
`
`function dataRow(label, value) {
`  return `<div class="data-row"><div class="data-label">${label}</div><div class="data-value">${value}</div></div>`;
`}
`
`function scoreRow(name, value, weight, isFallback) {
`  const contribution = value * weight;
`  const fallbackMark = isFallback ? '<span class="fallback-mark" title="Fallback value">⚠</span>' : '';
`  return `<tr><td>${name}${fallbackMark}</td><td style="text-align:right;">${value.toFixed(3)}</td><td style="text-align:right;">${weight.toFixed(2)}</td><td style="text-align:right;">${contribution.toFixed(3)}</td></tr>`;
`}
`
`function gate(label, passed) {
`  return `<div class="gate"><span class="${passed ? 'gate-pass' : 'gate-fail'}">${passed ? '✓' : '✗'}</span><span>${label}</span></div>`;
`}
`
`function renderBundle(info) {
`  return `
`    <div class="bundle-box">
`      <div class="bundle-title">Bundle Verification</div>
`      <div class="bundle-row"><span>Selection Mode:</span><span style="font-weight:600;">${info.selection_mode}</span></div>
`      <div class="bundle-row"><span>Bundle Intent:</span><span>${info.bundle_intent ? 'Yes' : 'No'}</span></div>
`      <div class="bundle-row"><span>Titles Selected:</span><span>${info.titles_count}</span></div>
`      <div class="bundle-row bundle-total"><span>Aggregate Price:</span><span>${info.total_price.toFixed(2)} ${info.currency}</span></div>
`      ${info.budget_cap ? `
`        <div class="bundle-row"><span>Budget Cap:</span><span style="color: ${info.total_price <= info.budget_cap ? 'var(--pass)' : 'var(--fail)'}; font-weight:600;">${info.budget_cap} ${info.currency}</span></div>
`        <div class="bundle-row"><span>Within Cap:</span><span style="color: ${info.total_price <= info.budget_cap ? 'var(--pass)' : 'var(--fail)'}; font-weight:600;">${info.total_price <= info.budget_cap ? '✓ YES' : '✗ NO'}</span></div>
`        <div class="bundle-row"><span>Remaining:</span><span>${Math.max(0, info.budget_cap - info.total_price).toFixed(2)} ${info.currency}</span></div>
`      ` : '<div class="bundle-row"><span>Budget Type:</span><span>Soft Target (no aggregate cap)</span></div>'}
`    </div>
`  `;
`}
`