import re

with open("verification_panel.html", "r", encoding="utf-8") as f:
    content = f.read()

# Replace the specific block of stage5Rejected to include all three.
old_block = """  // Stage 5 pre-optimizer rejection tracking (full funnel accountability)
  var stage5Rejected = (funnel.stage5_rejected_candidates || []);
  if (stage5Rejected.length > 0) {
    html += '<div class="rec-card">';
    html += '  <div class="section-title">Stage 5 Pre-Optimizer Rejections (' + stage5Rejected.length + ')</div>';
    html += '  <details>';
    html += '    <summary style="padding: 8px 12px; font-weight: 600; cursor: pointer; background: var(--surface);">View ' + stage5Rejected.length + ' Pre-Optimizer Rejections</summary>';
    html += '    <div style="padding: 8px 12px;">';
    html += '      <table style="width: 100%; border-collapse: collapse; font-size: 13px;">';
    html += '        <tr style="border-bottom: 1px solid var(--border);"><th style="text-align:left;padding:4px 8px;">Title</th><th style="text-align:left;padding:4px 8px;">Reason</th><th style="text-align:right;padding:4px 8px;">Score</th></tr>';
    stage5Rejected.forEach(function(rej) {
      html += '        <tr style="border-bottom: 1px solid var(--border);">';
      html += '          <td style="padding:4px 8px;">' + (rej.title_name || rej.title_id) + '</td>';
      html += '          <td style="padding:4px 8px;"><span class="badge" style="background: #ffebee; color: #c62828;">' + rej.reason + '</span></td>';
      html += '          <td style="padding:4px 8px;text-align:right;">' + (rej.final_score != null ? rej.final_score.toFixed(3) : 'N/A') + '</td>';
      html += '        </tr>';
    });
    html += '      </table>';
    html += '    </div>';
    html += '  </details>';
    html += '</div>';
  }"""

new_block = """  // Full funnel rejection accountability
  var rightsRejected = (funnel.rights_exclusions || []);
  if (rightsRejected.length > 0) {
    html += '<div class="rec-card">';
    html += '  <div class="section-title" style="color: var(--fail);">Stage 2 Rights / Legal Exclusions (' + rightsRejected.length + ')</div>';
    html += '  <details>';
    html += '    <summary style="padding: 8px 12px; font-weight: 600; cursor: pointer; background: var(--surface);">View ' + rightsRejected.length + ' Rights Exclusions</summary>';
    html += '    <div style="padding: 8px 12px; max-height: 300px; overflow-y: auto;">';
    html += '      <table style="width: 100%; border-collapse: collapse; font-size: 13px;">';
    html += '        <tr style="border-bottom: 1px solid var(--border);"><th style="text-align:left;padding:4px 8px;">Title ID</th><th style="text-align:left;padding:4px 8px;">Reason</th></tr>';
    rightsRejected.forEach(function(rej) {
      html += '        <tr style="border-bottom: 1px solid var(--border);">';
      html += '          <td style="padding:4px 8px;">' + (rej.title_id) + '</td>';
      html += '          <td style="padding:4px 8px;"><span class="badge" style="background: #ffebee; color: #c62828;">' + rej.reason + '</span></td>';
      html += '        </tr>';
    });
    html += '      </table>';
    html += '    </div>';
    html += '  </details>';
    html += '</div>';
  }

  var stage5Rejected = (funnel.stage5_rejected_candidates || []);
  if (stage5Rejected.length > 0) {
    html += '<div class="rec-card">';
    html += '  <div class="section-title" style="color: var(--warning);">Stage 5 Content Logic Rejections (' + stage5Rejected.length + ')</div>';
    html += '  <details>';
    html += '    <summary style="padding: 8px 12px; font-weight: 600; cursor: pointer; background: var(--surface);">View ' + stage5Rejected.length + ' Pre-Optimizer Rejections</summary>';
    html += '    <div style="padding: 8px 12px; max-height: 300px; overflow-y: auto;">';
    html += '      <table style="width: 100%; border-collapse: collapse; font-size: 13px;">';
    html += '        <tr style="border-bottom: 1px solid var(--border);"><th style="text-align:left;padding:4px 8px;">Title</th><th style="text-align:left;padding:4px 8px;">Reason</th><th style="text-align:right;padding:4px 8px;">Score</th></tr>';
    stage5Rejected.forEach(function(rej) {
      html += '        <tr style="border-bottom: 1px solid var(--border);">';
      html += '          <td style="padding:4px 8px;">' + (rej.title_name || rej.title_id) + '</td>';
      html += '          <td style="padding:4px 8px;"><span class="badge" style="background: #fff3e0; color: #ef6c00;">' + rej.reason + '</span></td>';
      html += '          <td style="padding:4px 8px;text-align:right;">' + (rej.final_score != null ? rej.final_score.toFixed(3) : 'N/A') + '</td>';
      html += '        </tr>';
    });
    html += '      </table>';
    html += '    </div>';
    html += '  </details>';
    html += '</div>';
  }

  var bundleRejected = (bundle_info && bundle_info.rejected_candidates) ? bundle_info.rejected_candidates : [];
  if (bundleRejected.length > 0) {
    html += '<div class="rec-card">';
    html += '  <div class="section-title" style="color: var(--warning);">Bundle Optimizer Rejections (' + bundleRejected.length + ')</div>';
    html += '  <details>';
    html += '    <summary style="padding: 8px 12px; font-weight: 600; cursor: pointer; background: var(--surface);">View ' + bundleRejected.length + ' Bundle Rejections</summary>';
    html += '    <div style="padding: 8px 12px; max-height: 300px; overflow-y: auto;">';
    html += '      <table style="width: 100%; border-collapse: collapse; font-size: 13px;">';
    html += '        <tr style="border-bottom: 1px solid var(--border);"><th style="text-align:left;padding:4px 8px;">Title</th><th style="text-align:left;padding:4px 8px;">Reason</th><th style="text-align:right;padding:4px 8px;">Score</th></tr>';
    bundleRejected.forEach(function(rej) {
      html += '        <tr style="border-bottom: 1px solid var(--border);">';
      html += '          <td style="padding:4px 8px;">' + (rej.title_name || rej.title_id) + '</td>';
      html += '          <td style="padding:4px 8px;"><span class="badge" style="background: #fff3e0; color: #ef6c00;">' + rej.reason + '</span></td>';
      html += '          <td style="padding:4px 8px;text-align:right;">' + (rej.final_score != null ? rej.final_score.toFixed(3) : 'N/A') + '</td>';
      html += '        </tr>';
    });
    html += '      </table>';
    html += '    </div>';
    html += '  </details>';
    html += '</div>';
  }"""

if old_block in content:
    content = content.replace(old_block, new_block)
    with open("verification_panel.html", "w", encoding="utf-8") as f:
        f.write(content)
    print("Updated verification_panel.html")
else:
    print("Could not find block in verification_panel.html")
