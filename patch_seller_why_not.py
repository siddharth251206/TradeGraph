import re

with open("seller_panel.html", "r", encoding="utf-8") as f:
    content = f.read()

why_not_html = """
            // --- WHY NOT SECTION ---
            const stage5Rejects = data.funnel && data.funnel.stage5_rejected_candidates ? data.funnel.stage5_rejected_candidates : [];
            const bundleRejects = (bi && bi.rejected_candidates) ? bi.rejected_candidates : [];
            const rightsRejects = data.funnel && data.funnel.rights_exclusions ? data.funnel.rights_exclusions : [];

            if (stage5Rejects.length > 0 || bundleRejects.length > 0 || rightsRejects.length > 0) {
                html += \`<div style="margin-top: 40px; margin-bottom: 24px; padding-top: 24px; border-top: 2px solid var(--border);">
                    <h2 style="margin: 0 0 16px 0; font-size: 1.25rem; font-weight: 600; color: var(--text-main); display: flex; align-items: center; gap: 8px;">
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
                        Why Not? (Exclusions & Rejections)
                    </h2>
                    <div style="display: grid; grid-template-columns: 1fr; gap: 16px;">\`;
                
                // Rights Exclusions (Stage 2)
                if (rightsRejects.length > 0) {
                    html += \`<div style="background:var(--danger-bg); border:1px solid #fca5a5; padding:16px; border-radius:8px;">
                        <h3 style="margin: 0 0 12px 0; font-size: 0.9rem; color: #991b1b; text-transform: uppercase; font-weight: 700;">Legal / Rights Exclusions (\${rightsRejects.length})</h3>
                        <div style="max-height: 250px; overflow-y: auto;">
                            <ul style="margin:0; padding-left:20px; color:#991b1b; font-size:0.875rem;">\`;
                    
                    const showRights = rightsRejects; 
                    showRights.forEach(r => {
                        html += \`<li style="margin-bottom: 8px;"><strong>Title ID \${r.title_id}:</strong> \${r.reason}</li>\`;
                    });
                    
                    html += \`</ul></div></div>\`;
                }

                // Stage 5 / Content Logic Rejections
                if (stage5Rejects.length > 0) {
                    html += \`<div style="background:var(--warning-bg); border:1px solid #fcd34d; padding:16px; border-radius:8px;">
                        <h3 style="margin: 0 0 12px 0; font-size: 0.9rem; color: #b45309; text-transform: uppercase; font-weight: 700;">Content Logic Rejections (\${stage5Rejects.length})</h3>
                        <div style="max-height: 250px; overflow-y: auto;">
                            <ul style="margin:0; padding-left:20px; color:#b45309; font-size:0.875rem;">\`;
                    stage5Rejects.forEach(r => {
                        html += \`<li style="margin-bottom: 8px;"><strong>\${r.title_name || 'Title ID ' + r.title_id}:</strong> \${r.reason} (Score reached: \${r.final_score ? r.final_score.toFixed(3) : 'N/A'})</li>\`;
                    });
                    html += \`</ul></div></div>\`;
                }

                // Bundle Rejections
                if (bundleRejects.length > 0) {
                    html += \`<div style="background:var(--warning-bg); border:1px solid #fcd34d; padding:16px; border-radius:8px;">
                        <h3 style="margin: 0 0 12px 0; font-size: 0.9rem; color: #b45309; text-transform: uppercase; font-weight: 700;">Bundle Optimizer Rejections (\${bundleRejects.length})</h3>
                        <div style="max-height: 250px; overflow-y: auto;">
                            <ul style="margin:0; padding-left:20px; color:#b45309; font-size:0.875rem;">\`;
                    bundleRejects.forEach(r => {
                        html += \`<li style="margin-bottom: 8px;"><strong>\${r.title_name || 'Title ID ' + r.title_id}:</strong> \${r.reason} (Score reached: \${r.final_score ? r.final_score.toFixed(3) : 'N/A'})</li>\`;
                    });
                    html += \`</ul></div></div>\`;
                }

                html += \`</div></div>\`;
            }
"""

content = content.replace("container.innerHTML = html;", why_not_html + "\n            container.innerHTML = html;")

with open("seller_panel.html", "w", encoding="utf-8") as f:
    f.write(content)

print("Updated seller_panel.html")
