with open("seller_panel.html", "r", encoding="utf-8") as f:
    text = f.read()

# For Bundle Pitch
replace_from_bundle = """            if (isBundle && bi.stop_reason) {
                 html += `<div style="font-size:0.875rem; color:var(--text-muted); margin-top:16px;"><strong>Bundle logic:</strong> Uses strategic value function. Stopped because: ${bi.stop_reason}</div>`;
            }

            html += `</div><div class="slate-grid">`;"""

replace_to_bundle = """            if (isBundle && bi.stop_reason) {
                 html += `<div style="font-size:0.875rem; color:var(--text-muted); margin-top:16px;"><strong>Bundle logic:</strong> Uses strategic value function. Stopped because: ${bi.stop_reason}</div>`;
            }

            if (bi && bi.bundle_pitch && bi.bundle_pitch.length > 0) {
                 html += `
                    <div style="margin-top:20px; background:#f0f9ff; border:1px solid #bae6fd; border-radius:6px; padding:16px;">
                        <h4 style="margin:0 0 12px 0; color:#0369a1; font-size:0.875rem; text-transform:uppercase;">Why sell this package?</h4>
                        <ul style="margin:0; padding-left:20px; color:#0c4a6e; font-size:0.875rem;">
                            ${bi.bundle_pitch.map(p => \`<li style="margin-bottom:6px;">${p}</li>\`).join('')}
                        </ul>
                    </div>
                 `;
            }

            html += `</div><div class="slate-grid">`;"""

text = text.replace(replace_from_bundle, replace_to_bundle)


# For Seller Pitch
replace_from_seller = """                                <p class="card-headline">${item.headline}</p>

                                <div class="specs-row">"""

replace_to_seller = """                                <p class="card-headline">${item.headline}</p>

                                ${item.seller_pitch && item.seller_pitch.length > 0 ? `
                                <div style="margin-top:12px; margin-bottom:16px; font-size:0.875rem; color:var(--text-main);">
                                    <strong style="color:var(--text-muted); text-transform:uppercase; font-size:0.75rem; letter-spacing:0.05em;">Talking Points:</strong>
                                    <ul style="margin-top:6px; margin-bottom:0; padding-left:20px; line-height:1.4;">
                                        ${item.seller_pitch.map(p => \`<li style="margin-bottom:4px;">${p}</li>\`).join('')}
                                    </ul>
                                </div>
                                ` : ''}

                                <div class="specs-row">"""
                                
text = text.replace(replace_from_seller, replace_to_seller)

with open("seller_panel.html", "w", encoding="utf-8") as f:
    f.write(text)
